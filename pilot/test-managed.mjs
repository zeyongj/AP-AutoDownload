import {test} from 'node:test';
import assert from 'node:assert/strict';
import {mkdtempSync, readFileSync, writeFileSync, rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {fileURLToPath} from 'node:url';
import {execFileSync} from 'node:child_process';
import {createHash, hkdfSync, randomBytes} from 'node:crypto';
import {openSeat, monitorSeat} from './managed.js';

async function setup(t){
  const dir=mkdtempSync(join(tmpdir(),'ad-test-'));
  t.after(()=>rmSync(dir,{recursive:true,force:true}));
  const base=join(dir,'fixture.scanner'), dest=join(dir,'managed');
  writeFileSync(base,JSON.stringify({format:'Auto Download Scanner 1',secret:randomBytes(32).toString('hex'),
    screen:{keys:[],sizes:[]}}));
  const script=fileURLToPath(new URL('../tools/create_team.mjs',import.meta.url));
  const cli=(...args)=>execFileSync(process.execPath,[script,base,dest,...args],{stdio:'pipe'});
  cli();
  const env=JSON.parse(cli('--config'));
  const seats=JSON.parse(env.AP_SEATS);
  const contents=['Scanner-1.scanner','Scanner-2.scanner','Scanner-3.scanner','General.scanner','Owner.supervisor']
    .map(name=>readFileSync(join(dest,name)));
  assert.throws(()=>cli());
  assert.equal(new Set(contents.map(bytes=>JSON.parse(bytes).secret)).size,5);
  for(const [i,bytes] of contents.entries()){
    const role=i===4?'owner':'write';
    const bearer=Buffer.from(hkdfSync('sha256',bytes,'Auto Download pilot 1','totals-'+role+'-v1',32)).toString('hex');
    assert.equal(createHash('sha256').update(bearer).digest('hex'),i===4?env.AP_OWNER_HASH:seats[i].hash);
    for(const value of [bearer,JSON.parse(bytes).secret])
      assert.equal(JSON.stringify(env).includes(value),false);
  }
  const keys=await Promise.all(contents.map(raw=>crypto.subtle.importKey('raw',raw,'HKDF',false,['deriveKey','deriveBits'])));
  const state={status:200};
  const url='https://service.invalid/api/totals';
  t.mock.method(globalThis,'fetch',async(endpoint,options)=>{
    assert.equal(endpoint,url);
    assert.equal(options.redirect,'error');
    assert.equal(options.body,undefined);
    const hash=createHash('sha256').update(options.headers.Authorization.slice(7)).digest('hex');
    const row=seats.find(x=>x.hash===hash);
    if(!row||state.status!==200)return Response.json({}, {status:row?state.status:401});
    return Response.json({id:row.id,grant:row.grant});
  });
  return {url,keys,seats,state,refresh:()=>JSON.parse(JSON.parse(cli('--config')).AP_SEATS)};
}

test('Managed grants isolate each seat, preserve independent secrets and reject role confusion',async t=>{
  const {url,keys,seats,refresh}=await setup(t);
  for(const [i,source] of keys.slice(0,4).entries()){
    const seat=await openSeat(source,i+1,url);
    assert.deepEqual([...seat.keys.keys()],['app','engine','pdf','ocr']);
    for(const key of seat.keys.values()){
      assert.equal(key.extractable,false);
      assert.deepEqual(key.usages,['decrypt']);
    }
    await seat.verify();
  }
  const active=await openSeat(keys[0],1,url);
  const renewed=refresh();
  assert.notEqual(renewed[0].grant,seats[0].grant);
  seats[0]=renewed[0];
  await active.verify();
  await assert.rejects(openSeat(keys[0],2,url));
  await assert.rejects(openSeat(keys[4],1,url));
  await assert.rejects(openSeat(keys[0],1,''));
  seats[0].grant=seats[1].grant;
  await assert.rejects(openSeat(keys[0],1,url));
});

test('Revocation and offline failure close the session, even after the service recovers',async t=>{
  const {url,keys,state}=await setup(t);
  for(const code of [401,403,503]){
    const seat=await openSeat(keys[1],2,url);
    state.status=code;
    const error={code:code===503?'connection':'access'};
    await assert.rejects(seat.verify(),error);
    await assert.rejects(openSeat(keys[1],2,url),error);
    state.status=200;
    await assert.rejects(seat.verify());
  }
});

test('A revoked session discards keys, locks only once and stops checking',async t=>{
  const {url,keys,state}=await setup(t);
  const seat=await openSeat(keys[0],1,url);
  const before=globalThis.window, doc=globalThis.document;
  globalThis.window=new EventTarget();
  globalThis.document=new EventTarget();
  t.after(()=>{globalThis.window=before;globalThis.document=doc});
  const notices=[];
  const m=monitorSeat(seat,reason=>notices.push(reason));
  assert.equal(await m.check(),true);
  state.status=403;
  assert.equal(await m.check(),false);
  globalThis.window.dispatchEvent(new Event('offline'));
  m.deny();
  assert.equal(seat.keys.size,0);
  assert.deepEqual(notices,['access']);
  assert.equal(await m.check(),false);
});
