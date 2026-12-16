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
    return {bind(...values){return {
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
