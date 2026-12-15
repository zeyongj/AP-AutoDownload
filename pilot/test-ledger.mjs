import {test} from 'node:test';
import assert from 'node:assert/strict';
import {stats,csv,ingest} from './ledger.js';

function setup(){
  return {
    rows:[],
    async save(row){
      this.rows=this.rows.filter(r=>r.id!==row.id);
      this.rows.push(row);
    }
  };
}
const mail=n=>new Blob(['message',n]);
const fake=(identity,evidence)=>async(bytes,express,decide)=>{
  const item={identity,evidence,mode:express?'express':'invoice',label:'INVOICE',number:'SAMPLE-100'};
  const record={subject:'=secret()',labels:['INVOICE'],status:'ready',plans:[item]};
  await decide(record);
  return {...record,outputs:record.plans.map(p=>({...p,pages:3}))};
};
test('reimports, resends and revisions never inflate PDF counts or export private data',async()=>{
  const db=setup();db.save=db.save.bind(db);
  const process=fake('A','1');
  assert.equal(await ingest(mail(1),false,db,process),'ready');
  assert.equal(await ingest(mail(1),true,db,process),'duplicate');
  assert.equal(await ingest(mail(2),false,db,process),'linked');
  assert.equal(await ingest(mail(3),false,db,fake('A','2')),'review');
  const s=stats(db.rows);
  assert.equal(s.unique_emails,3);
  assert.equal(s.duplicates_skipped,1);
  assert.equal(s.linked_resends,1);
  assert.equal(s.needs_review,1);
  assert.equal(s.pdfs_created,1);
  assert.equal(s.pages,3);
  assert.doesNotMatch(csv(db.rows),/secret|SAMPLE|\.pdf|@/);
});
test('Express copies preserve the earlier exception and never release a payroll hold',async()=>{
  const db=setup();db.save=db.save.bind(db);
  const question=reason=>async()=>({status:'review',labels:['PETTY_CASH'],reason,outputs:[],checks:{included:'fail'}});
  await ingest(mail(1),false,db,question('claim'));
  await ingest(mail(2),false,db,question('payroll'));
  assert.equal(await ingest(mail(1),true,db,fake('R1','p')),'ready');
  assert.equal(await ingest(mail(2),true,db,fake('R2','q')),'duplicate');
  const s=stats(db.rows);
  assert.equal(s.prior_review_open,1);
  assert.equal(s.unique_emails,2);
  assert.equal(s.express_unverified,1);
  assert.equal(s.payroll_holds,1);
});
