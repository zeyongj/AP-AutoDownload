import {test} from 'node:test';
import assert from 'node:assert/strict';
import {hkdfSync, randomBytes} from 'node:crypto';
import {fields} from '../pilot/live.js';

const endpoint = 'https://service.invalid/api/totals';
globalThis.__TOTALS_ENDPOINT__ = endpoint;
const {teamSnapshot, teamCsv, openOwner} = await import('./managed.js');
delete globalThis.__TOTALS_ENDPOINT__;

function sample() {
  const report = n => ({
    counts:{...Object.fromEntries(fields.map(f => [f,0])), unique_emails:n, classified_only:n},
    updatedAt:n * 1000
  });
  return {
    seats:[1,2,3,4].map(id => ({id,enabled:id !== 2,version:0,
      ...(id === 3 ? {counts:null,updatedAt:null} : report(id))})),
    legacy:report(20)
  };
}

test('Owner counts include revoked seats and General, but exclude the legacy ledger', () => {
  const data = sample();
  data.seats.reverse();
  data.seats[0].counts.subject = 'private value';
  const snapshot = teamSnapshot(data);
  assert.deepEqual(snapshot.seats.map(s => s.id), [1,2,3,4]);
  assert.equal(snapshot.counts.unique_emails, 7);
  assert.equal(snapshot.updatedAt, 4000);
  const csv = teamCsv({...snapshot, checkedAt:21000}).join('\n');
  assert.match(csv,/Scanner 2,Revoked,[^,]+,2,/);
  assert.match(csv,/Scanner 3,Enabled,,,+\n/);
  assert.match(csv,/General,Enabled,[^,]+,4,/);
  assert.match(csv,/Team total,,[^,]+,7,/);
  assert.match(csv,/Legacy \(excluded\),,[^,]+,20,/);
  assert.doesNotMatch(csv + JSON.stringify(snapshot),/private value|subject/);
});

test('Reject missing or overlapping seats, malformed counts and invalid access metadata', () => {
  for (const patch of [{id:3},{id:0},{enabled:'yes'},{version:-1},{version:null},
      {counts:{}},{counts:null},{updatedAt:0},{updatedAt:NaN}]) {
    const data = sample();
    Object.assign(data.seats[0],patch);
    assert.throws(() => teamSnapshot(data));
  }
  assert.throws(() => teamSnapshot({seats:[],legacy:sample().legacy}));
});

async function setup(t) {
  const states = [], calls = [], data = sample();
  const source = Buffer.from(JSON.stringify({
    format:'Auto Download Owner 1', secret:randomBytes(32).toString('hex')
  }));
  const token = Buffer.from(hkdfSync('sha256',source,'Auto Download pilot 1','totals-owner-v1',32)).toString('hex');
  let session;
  t.after(() => session?.close());
  const env = {window:new EventTarget(), document:new EventTarget(), location:{protocol:'https:'}};
  for (const [key,value] of Object.entries(env)) {
    const old = globalThis[key];
    globalThis[key] = value;
    t.after(() => { globalThis[key] = old; });
  }
  const config = {status:200};
  t.mock.method(globalThis,'fetch',async (url,options) => {
    assert.equal(url,endpoint);
    assert.equal(options.headers.Authorization,'Bearer ' + token);
    assert.equal(options.credentials,'omit');
    assert.equal(options.redirect,'error');
    assert.equal(options.cache,'no-store');
    assert.equal(options.referrerPolicy,'no-referrer');
    calls.push(options.method);
    if (config.status !== 200) return Response.json({}, {status:config.status});
    if (options.method === 'GET') {
      assert.equal(options.body, undefined);
      return Response.json(data);
    }
    const change = JSON.parse(options.body);
    assert.deepEqual(Object.keys(change).sort(),['enabled','id','version']);
    const target = data.seats[change.id - 1];
    if (change.version !== target.version) return Response.json({}, {status:409});
    target.enabled = change.enabled;
    target.version++;
    return Response.json({id:target.id,enabled:target.enabled,version:target.version});
  });
  session = await openOwner(source, state => states.push(state));
  return {states,calls,session,config};
}

test('Owner changes only the selected seat and never repeats stale decisions',async t => {
  const {states,calls,session} = await setup(t);
  const change = {id:1,enabled:false,version:0,extra:'ignore'};
  assert.equal(await session.changeSeat(change),'saved');
  assert.deepEqual(states.at(-1).seats.map(s => s.enabled),[false,false,true,true]);
  assert.equal(await session.changeSeat(change),'conflict');
  assert.equal(await session.changeSeat({id:1,enabled:true,version:1}),'saved');
  assert.deepEqual(states.at(-1).seats.map(s => s.enabled),[true,false,true,true]);
  assert.deepEqual(calls,['GET','POST','GET','POST','GET','POST','GET']);
  await assert.rejects(session.changeSeat({id:5,enabled:false,version:1}));
});

test('Offline access changes are unconfirmed and denial locks the session',async t => {
  const {states,calls,session,config} = await setup(t);
  config.status = 503;
  assert.equal(await session.changeSeat({id:4,enabled:false,version:0}),'unknown');
  assert.equal(states.at(-1).status,'offline');
  config.status = 401;
  assert.equal(await session.refresh(),false);
  assert.equal(states.at(-1).status,'denied');
  await session.refresh();
  assert.deepEqual(calls,['GET','POST','GET']);
});

test('Owner provisions a working credential from local General, retries a lost receipt and keeps screening offline', async t=>{
  const {createHash,createCipheriv}=await import('node:crypto');
  const {openSeat}=await import('../pilot/managed.js');
  const key=()=>randomBytes(32).toString('hex');
  const encode=obj=>Buffer.from(JSON.stringify(obj));
  const owner=encode({format:'Auto Download Owner 1',secret:key()});
  const general=encode({format:'Auto Download Scanner 2',secret:key(),id:4,screen:{keys:[key()],sizes:[2]}});
  const derive=(raw,name)=>Buffer.from(hkdfSync('sha256',raw,'Auto Download pilot 1',name,32));
  const auth=(raw,role='write')=>'Bearer '+derive(raw,'totals-'+role+'-v1').toString('hex');
  const iv=randomBytes(12);
  const wrap=createCipheriv('aes-256-gcm',derive(general,'grant-v2-4'),iv);
  const keys=randomBytes(128);
  const grant=Buffer.concat([iv,wrap.update(keys),wrap.final(),wrap.getAuthTag()]).toString('base64');
  const data=sample(), posts=[];
  let session;
  t.after(()=>session?.close());
  for(const [name,value] of Object.entries({window:new EventTarget(),document:new EventTarget(),location:{protocol:'https:'}})){
    const old=globalThis[name];globalThis[name]=value;
    t.after(()=>{globalThis[name]=old;});
  }
  t.mock.method(globalThis,'fetch',async (url,options)=>{
    assert.equal(url,endpoint);
    const token=options.headers.Authorization;
    if(token===auth(general)){
      assert.equal(options.body,undefined);
      return Response.json({id:4,grant});
    }
    if(token!==auth(owner,'owner')){
      assert.equal(createHash('sha256').update(token.slice(7)).digest('hex'),posts[0].hash);
      return Response.json({id:5,grant:posts[0].grant});
    }
    if(options.method==='GET')return Response.json(data);
    const body=JSON.parse(options.body);
    assert.deepEqual(Object.keys(body).sort(),['grant','hash','id']);
    assert.equal(body.id,5);
    posts.push(body);
    if(posts.length===1){
      data.seats.push({id:5,version:0,enabled:true,counts:null,updatedAt:null});
      throw Error('lost acknowledgement');
    }
    assert.deepEqual(body,posts[0]);
    return Response.json({id:5,version:0,enabled:true});
  });
  const updates=[];
  session=await openOwner(owner,next=>updates.push(next));
  assert.equal((await session.addSeat(5,owner)).status,'invalid');
  assert.equal((await session.addSeat(6,general)).status,'conflict');
  assert.equal(posts.length,0);
  const result=await session.addSeat(5,general);
  assert.equal(result.status,'saved');
  assert.equal(posts.length,2);
  assert.equal(updates.at(-1).seats.length,5);
  const profile=JSON.parse(new TextDecoder().decode(result.file));
  assert.notEqual(profile.secret,JSON.parse(general).secret);
  assert.deepEqual(profile.screen,JSON.parse(general).screen);
  for (const secret of [profile.secret,profile.screen.keys[0],JSON.parse(general).secret])
    assert.equal(JSON.stringify(posts).includes(secret),false);
  assert.equal((await session.addSeat(5,general)).status,'conflict');
  const source=await crypto.subtle.importKey('raw',result.file,'HKDF',false,['deriveKey','deriveBits']);
  const fresh=await openSeat(source,profile.id,endpoint);
  assert.equal(fresh.id,5);
  const challenge=randomBytes(128), nonce=randomBytes(12);
  const cipher=createCipheriv('aes-256-gcm',keys.subarray(0,32),nonce);
  const encrypted=Buffer.concat([cipher.update(challenge),cipher.final(),cipher.getAuthTag()]);
  const decoded=await crypto.subtle.decrypt({name:'AES-GCM',iv:nonce},fresh.keys.get('app'),encrypted);
  assert.deepEqual(Buffer.from(decoded),challenge);
});
