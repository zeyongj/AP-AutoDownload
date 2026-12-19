// Run on Node 24. Exercise the production migration and SQL in a disposable database.
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {DatabaseSync} from 'node:sqlite';
import {createHash,randomBytes} from 'node:crypto';
import worker from '../worker.js';
import {selectTotals,fields} from '../../pilot/live.js';
import {stats} from '../../pilot/ledger.js';

const hash = x=>createHash('sha256').update(x).digest('hex');
function setup(t){
  const db=new DatabaseSync(':memory:');
  t.after(()=>db.close());
  db.exec(readFileSync(new URL('../drizzle/0000_snapshot.sql',import.meta.url),'utf8'));
  const DB={prepare(sql){
    const st=db.prepare(sql);
    return {all:async()=>({results:st.all()}),bind(...values){return {
      first:async()=>st.get(...values)??null,
      run:async()=>({meta:st.run(...values)})
    }}};
  }};
  const read=randomBytes(32).toString('hex'), write=randomBytes(32).toString('hex');
  const env={DB,AP_ORIGIN:'https://finance.invalid',AP_WRITE_HASH:hash(write),AP_READ_HASH:hash(read)};
  function call(method,token,data,headers={},suffix=''){
    const init={method,headers:{Origin:env.AP_ORIGIN,Authorization:'Bearer '+token,'Content-Type':'application/json',...headers}};
    if(data!==undefined)init.body=typeof data==='string'?data:JSON.stringify(data);
    return worker.fetch(new Request('https://counts.invalid/api/totals'+suffix,init),env);
  }
  return {env,read,write,call,db};
}
const empty=selectTotals(stats([]));
const first={...empty,unique_emails:2,classified_only:1,emails_with_pdf:1,pdfs_created:2,pages:7};

test('origin, credential, roles and preflight fail closed', async t=>{
  const {call,read,write,env}=setup(t);
  assert.equal((await call('GET',write)).status,401);
  assert.equal((await call('POST',read,first)).status,401);
  assert.equal((await call('GET','')).status,401);
  assert.equal((await call('GET',read,undefined,{Origin:'null'})).status,403);
  assert.equal((await call('GET',read,undefined,{},'?q=1')).status,400);
  const pre=await call('OPTIONS','');
  assert.equal(pre.headers.get('Access-Control-Allow-Origin'),env.AP_ORIGIN);
  assert.equal(pre.headers.get('Access-Control-Allow-Credentials'),null);
  env.AP_READ_HASH=env.AP_WRITE_HASH;
  assert.equal((await call('GET',write)).status,503);
});

test('count allowlist strips payroll, rejects extra keys, names and inconsistent numbers',async t=>{
  const {call,write,read}=setup(t);
  assert.equal(fields.length,12);
  assert(!fields.includes('payroll_holds'));
  const privateStats={...first,payroll_holds:4,subject:'fictional',body:'never transmit',names:['sample']};
  assert.deepEqual(selectTotals(privateStats),first);
  assert.throws(()=>selectTotals({...first,pages:'7'}));
  for (const bad of [privateStats,{},[],null,{...first,unique_emails:3},{...first,classified_only:null},
        {...first,pages:1},{...first,express_unverified:3},{...first,downloads_requested:-1},
        {...first,pages:3.14},{...first,pages:2147483648},{...first,pages:'12'},
        JSON.stringify(first).replace('{','{"pages":9,'),' '.repeat(1025)]){
    const r=await call('POST',write,bad);
    assert.equal(r.status,400);assert(!/fictional|never transmit/.test(await r.text()));
  }
  assert.equal((await call('POST',write,first,{'Content-Type':'text/plain'})).status,415);
  assert.deepEqual(await (await call('GET',read)).json(),{counts:null,updatedAt:null});
});

test('latest only, idempotency, conflict protection, read isolation and no-cache',async t=>{
  const {db,read,write,call}=setup(t);
  assert.deepEqual(await (await call('POST',write,empty)).json(),{updatedAt:null});
  const initial=await (await call('POST',write,first)).json();
  assert(Number.isSafeInteger(initial.updatedAt));
  const copy=await (await call('POST',write,first)).json();
  assert.deepEqual(initial,copy);
  const updated={...first,downloads_requested:2};
  const v=await (await call('POST',write,updated)).json();
  assert(v.updatedAt>copy.updatedAt);
  assert.equal((await call('POST',write,first)).status,409);
  assert.equal((await call('POST',write,empty)).status,409);
  const r=await call('GET',read);
  assert.match(r.headers.get('Cache-Control'),/no-store/);
  assert.deepEqual(await r.json(),{counts:updated,...v});
  assert.equal(db.prepare('select count(*) n from snapshot').get().n,1);
});

test('lost compare-and-swap and database outage never report success',async t=>{
  const {call,env,write,read}=setup(t);
  const prepare=env.DB.prepare;
  env.DB.prepare=sql=>sql.startsWith('SELECT')?prepare(sql):{bind(){return {run:async()=>({meta:{changes:0}})}}};
  assert.equal((await call('POST',write,first)).status,409);
  env.DB=null;
  assert.equal((await call('GET',read)).status,503);
  assert.equal((await call('POST',write,first)).status,503);
});

const migration = readFileSync(new URL('../drizzle/0001_seats.sql', import.meta.url), 'utf8');
const blank = {counts:null, updatedAt:null};
const revoke = {id:2, enabled:false, version:0};

function managed(t) {
  const base = setup(t);
  base.db.exec(migration);
  base.db.exec(readFileSync(new URL('../drizzle/0002_added_scanners.sql',import.meta.url),'utf8'));
  const token = () => randomBytes(32).toString('hex');
  const owner = token(), writers = [token(), token(), token(), token()];
  const seats = writers.map((key,i) => ({
    id:i+1, hash:hash(key), grant:randomBytes(156).toString('base64')
  }));
  base.env.AP_OWNER_HASH = hash(owner);
  // Array position is not authoritative. Only the bound ID may select a seat.
  base.env.AP_SEATS = JSON.stringify(seats.toReversed());
  async function view() {
    const response = await base.call('GET',owner);
    assert.equal(response.status,200);
    assert.match(response.headers.get('Cache-Control'),/no-store/);
    return response.json();
  }
  return {...base, owner, writers, seats, view};
}

test('managed slots begin empty, isolate four workloads and preserve legacy reporting',async t=>{
  const {db,call,read,write,writers,seats,view}=managed(t);
  const legacy=await (await call('POST',write,first)).json();
  const expected = {legacy:{counts:first,...legacy},seats:seats.map(({id})=>({id,enabled:true,version:0,...blank}))};
  assert.deepEqual(await view(),expected);
  for(const [i,token] of writers.entries()){
    const gate=await call('GET',token);
    assert.equal(gate.status,200);
    assert.match(gate.headers.get('Cache-Control'),/no-store/);
    assert.deepEqual(await gate.json(),{id:i+1,grant:seats[i].grant});
    const counts={...first,downloads_requested:i+1};
    const res=await call('POST',token,counts);
    assert.equal(res.status,200);
    const {updatedAt}=await res.json();
    assert(Number.isSafeInteger(updatedAt));
    assert.deepEqual(await (await call('POST',token,counts)).json(),{updatedAt});
    assert.equal((await call('POST',token,first)).status,409);
    Object.assign(expected.seats[i],{counts,updatedAt});
  }
  assert.deepEqual(await view(),expected);
  assert.deepEqual(await (await call('GET',read)).json(),expected.legacy);
  assert.deepEqual(db.prepare('SELECT * FROM scanner_seats ORDER BY id').all().map(row=>({...row})),
    expected.seats.map(s=>({id:s.id,enabled:1,version:0,counts:JSON.stringify(s.counts),updated_at:s.updatedAt})));
});

test('only the owner can revoke or restore. Revocation retains counts and does not affect peers',async t=>{
  const {db,call,read,write,owner,writers,view}=managed(t);
  const key=writers[1];
  assert.equal((await call('POST',key,first)).status,200);
  assert.equal((await call('POST',read,revoke)).status,401);
  assert.equal((await call('POST',write,revoke)).status,400);
  assert.equal((await call('POST',owner,first)).status,400);
  for(const token of writers){
    assert.equal((await call('POST',token,revoke)).status,400);
    assert.equal((await call('POST',token,{...first,id:2})).status,400);
    assert.equal((await call('POST',token,{...first,subject:'fictional'})).status,400);
  }
  const before=await view();
  assert.deepEqual(await (await call('POST',owner,revoke)).json(),{...revoke,version:1});
  assert.equal((await call('POST',owner,revoke)).status,409);
  assert.equal((await call('POST',owner,{...revoke,enabled:true})).status,409);
  db.exec(migration);
  for(const response of [await call('GET',key),await call('POST',key,first)]){
    assert.equal(response.status,403);
    assert.deepEqual(await response.json(),{error:'denied'});
  }
  Object.assign(before.seats[1],{enabled:false,version:1});
  assert.deepEqual(await view(),before);
  for(const token of [writers[0],writers[2],writers[3]]){
    assert.equal((await call('GET',token)).status,200);
    assert.equal((await call('POST',token,first)).status,200);
  }
  const restore={...revoke,enabled:true,version:1};
  assert.deepEqual(await (await call('POST',owner,restore)).json(),{...restore,version:2});
  assert.equal((await call('GET',key)).status,200);
  assert.equal((await call('POST',key,empty)).status,409);
  const increased={...first,downloads_requested:1};
  assert.equal((await call('POST',key,increased)).status,200);
  assert.deepEqual((await view()).seats[1].counts,increased);
});

test('revoke before any counts, reject invalid access changes and competing versions',async t=>{
  const {call,writers,owner,view}=managed(t);
  assert.equal((await call('GET',owner,undefined,{Origin:'https://other.invalid'})).status,403);
  for(const invalid of [{...revoke,id:0},{...revoke,id:'1'},{...revoke,id:5},{...revoke,enabled:0},
    {...revoke,version:-1},{...revoke,version:0.2},{...revoke,unrelated:1},{},null,
    '{"id":1,"id":2,"enabled":false,"version":0}',' '.repeat(1025)]){
    assert.equal((await call('POST',owner,invalid)).status,400);
  }
  assert.equal((await call('POST',owner,{...revoke,enabled:true})).status,409);
  const outcomes=await Promise.all([call('POST',owner,revoke),call('POST',owner,revoke)]);
  assert.deepEqual(outcomes.map(r=>r.status).sort(),[200,409]);
  assert.equal((await call('GET',writers[1])).status,403);
  assert.equal((await call('POST',writers[1],first)).status,403);
  assert.deepEqual((await view()).seats[1],{...revoke,version:1,...blank});
});

test('a delayed write cannot cross a revocation, restoration or concurrent update',async t=>{
  for(const scenario of ['disable','restore','updated']){
    const {env,call,owner,writers,view}=managed(t);
    const prepare=env.DB.prepare;
    let simulate=true;
    env.DB.prepare=sql=>{
      const stmt=prepare(sql);
      if(!sql.startsWith('UPDATE scanner_seats SET counts'))return stmt;
      return {bind(...args){return {async run(){
        if(simulate){
          simulate=false;
          if(scenario==='updated') await call('POST',writers[1],{...first,downloads_requested:3});
          else{
            await call('POST',owner,revoke);
            if(scenario==='restore')await call('POST',owner,{...revoke,enabled:true,version:1});
          }
        }
        return stmt.bind(...args).run();
      }}}};
    };
    const res=await call('POST',writers[1],first);
    assert.equal(res.status,scenario==='disable'?403:409);
    const seat=(await view()).seats[1];
    assert.equal(seat.enabled,scenario!=='disable');
    assert.deepEqual(seat.counts,scenario==='updated'?{...first,downloads_requested:3}:null);
  }
});

test('ambiguous identities, invalid configuration and unavailable managed state fail closed',async t=>{
  const {env,owner,call,read,seats,writers}=managed(t);
  for(const patch of [
    {AP_OWNER_HASH:env.AP_READ_HASH},{AP_OWNER_HASH:undefined},{AP_SEATS:undefined},
    {AP_SEATS:'invalid'},{AP_SEATS:'[]'},
    ...[{id:2},{grant:''},{hash:seats[2].hash},{hash:env.AP_WRITE_HASH},{hash:env.AP_OWNER_HASH}]
      .map(change=>({AP_SEATS:JSON.stringify([{...seats[0],...change},...seats.slice(1)])}))
  ]){
    const original={...env};
    Object.assign(env,patch);
    assert.equal((await call('GET',owner)).status,503);
    assert.equal((await call('GET',writers[0])).status,503);
    Object.assign(env,original);
  }
  env.DB=null;
  for(const token of [owner,writers[0],read]){
    assert.equal((await call('GET',token)).status,503);
  }
});

test('Owner can enrol, count, revoke and restore an independent fifth seat', async t=>{
  const {call,view,owner,writers,seats,env}=managed(t);
  const writer=randomBytes(32).toString('hex');
  const add={id:5,hash:hash(writer),grant:randomBytes(156).toString('base64')};
  assert.equal((await call('GET',writer)).status,401);
  for (const bad of [{...add,id:4},{...add,id:101},{...add,hash:seats[2].hash},
                     {...add,hash:env.AP_READ_HASH},{...add,hash:env.AP_OWNER_HASH},
                     {...add,subject:'no'}, {...add,grant:'bad'}, {...add,id:'5'}])
    assert.equal((await call('POST',owner,bad)).status,400);
  assert.equal((await call('POST',writers[3],add)).status,400);
  assert.equal((await call('POST',owner,{...add,id:6})).status,409);
  assert.equal((await call('POST',owner,{...revoke,id:4})).status,200);
  assert.equal((await call('POST',owner,add)).status,409);
  assert.equal((await call('POST',owner,{id:4,enabled:true,version:1})).status,200);
  assert.equal((await call('POST',owner,add)).status,200);
  assert.equal((await call('POST',owner,add)).status,200);
  assert.equal((await call('POST',owner,{...add,hash:hash('different')})).status,409);
  assert.deepEqual(await (await call('GET',writer)).json(),{id:5,grant:add.grant});
  assert.equal((await call('POST',writer,first)).status,200);
  const report=await view();
  assert.equal(report.seats.length,5);
  assert.deepEqual(report.seats[4].counts,first);
  assert.ok(report.seats.slice(0,4).every(s=>s.counts===null));
  for (const x of [writer,add.hash,add.grant]) assert.ok(!JSON.stringify(report).includes(x));
  assert.equal((await call('POST',owner,{...revoke,id:5})).status,200);
  assert.equal((await call('POST',owner,add)).status,409);
  assert.equal((await call('POST',owner,{...add,id:6})).status,409);
  assert.equal((await call('GET',writer)).status,403);
  assert.equal((await call('POST',writer,first)).status,403);
  assert.equal((await call('GET',writers[1])).status,200);
  assert.equal((await call('POST',owner,{id:5,version:1,enabled:true})).status,200);
  assert.equal((await call('GET',writer)).status,200);
  assert.deepEqual((await view()).seats[4].counts,first);
});
