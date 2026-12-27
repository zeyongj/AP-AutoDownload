import {test} from 'node:test';
import assert from 'node:assert/strict';
import {copies,zipCopies} from './copies.js';
import {compactCopy,stats,csv,ingest,canExpressInvoice,digest,needsCopy} from './ledger.js';
import {selectTotals} from './live.js';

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
const fake=(identity,evidence,fields={})=>async(bytes,express,decide)=>{
  const item={identity,evidence,mode:express?'express':'invoice',label:'INVOICE',number:'SAMPLE-100',...fields};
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

test('OCR revisits a scan in place. The excerpt stays local and OCR holds block Express',async()=>{
  const db=setup();db.save=db.save.bind(db);
  const review=reason=>async()=>({status:'review',labels:['PETTY_CASH'],reason,outputs:[]});
  const read=reason=>async()=>({...await review(reason)(),ocrPages:[{page:1,text:'Sensitive excerpt'}]});
  for(const n of [1,2,3])await ingest(mail(n),false,db,review('scan'));
  const id=db.rows[0].id;
  assert.equal(await ingest(mail(1),false,db,read('scan'),true),'review');
  assert(db.rows.some(r=>r.id===id&&r.ocrAttempt));
  assert.equal(await ingest(mail(1),false,db,read('scan'),true),'duplicate');
  assert.equal(await ingest(mail(1),true,db,fake('R1','p')),'ready');
  assert.equal(db.rows.find(r=>r.id===id).ocrPages[0].text,'Sensitive excerpt');
  for(const [n,reason] of [[2,'payroll'],[3,'bank']]){
    assert.equal(await ingest(mail(n),false,db,read(reason),true),'review');
    assert.equal(await ingest(mail(n),true,db,fake('R2','q')),'duplicate');
    assert.equal(await ingest(mail(n),false,db,read('scan'),true),'duplicate');
  }
  assert.equal(stats(db.rows).unique_emails,3);
  assert.equal(stats(db.rows).pdfs_created,1);
  assert.equal(stats(db.rows).prior_review_open,1);
  assert.doesNotMatch(csv(db.rows)+JSON.stringify(stats(db.rows)),/Sensitive|excerpt/);
});

const pending=reason=>async()=>({
  subject:'Synthetic invoice',status:'review',labels:['INVOICE'],reason,missing:['currency'],outputs:[]
});
const retry=(db,row,file,run)=>ingest(file,true,db,run,false,undefined,assert.fail,row);

test('Express retries an older invoice in place, even after a request-only Express attempt',async()=>{
  for(const reason of ['invoice','ambiguous','scan']){
    const db=setup();db.save=db.save.bind(db);
    await ingest(mail(10),false,db,pending(reason));
    await ingest(mail(10),false,db,assert.fail);
    const [row]=db.rows;
    delete row.invoiceExpressVersion;
    row.expressAttempt=true;
    assert.equal(canExpressInvoice(row),true);
    const run=fake('A','set-a',{number:'SAMPLE/17'});
    assert.equal(await retry(db,row,mail(10),run),'ready');
    const [saved]=db.rows,[f]=saved.files;
    for(const key of ['id','at','hash','skips'])assert.equal(saved[key],row[key]);
    assert.equal(canExpressInvoice(saved),false);
    assert.equal(f.mode,'express');
    assert.match(f.name,/^EXPRESS_MODE_INVOICE_SAMPLE-17_[0-9a-f]{10}_1\.pdf$/);
    assert.ok(!saved.priorReview&&!saved.reason&&!saved.missing&&!saved.reviewedAt);
    f.downloads=2;
    assert.equal(await ingest(mail(10),true,db,assert.fail),'duplicate');
    assert.equal(await ingest(mail(10),false,db,assert.fail),'duplicate');
    assert.equal(db.rows[0].files[0].id,f.id);
    assert.deepEqual(selectTotals(stats(db.rows)),{
      unique_emails:1,emails_with_pdf:1,classified_only:0,needs_review:0,prior_review_open:0,
      processing_errors:0,linked_resends:0,duplicates_skipped:3,pdfs_created:1,pages:3,
      express_unverified:1,downloads_requested:2
    });
    assert.doesNotMatch(csv(db.rows),/SAMPLE|Synthetic|set-a|\.pdf/);
  }
});

test('A targeted retry rejects a different, unknown or replaced EML without changing counts',async()=>{
  const db=setup();db.save=db.save.bind(db);
  for(const id of [1,2])await ingest(mail(id),false,db,pending('invoice'));
  const [first,second]=db.rows,before=structuredClone(db.rows);
  for(const wrong of [mail(2),mail(3)]){
    assert.equal(await retry(db,first,wrong,assert.fail),'mismatch');
    assert.deepEqual(db.rows,before);
  }
  const changed=async(...args)=>{
    await db.save({...second,reason:'bank'});
    return fake('A','set-a')(...args);
  };
  assert.equal(await retry(db,second,mail(2),changed),'mismatch');
  assert.equal(await retry(db,second,mail(2),assert.fail),'mismatch');
  assert.equal(db.rows[1].reason,'bank');
  assert.deepEqual(stats(db.rows),stats(before));
});

test('An unresolved invoice gets one Express attempt per planner version. Hard blocks stay blocked',async()=>{
  const db=setup();db.save=db.save.bind(db);
  await ingest(mail(1),false,db,pending('invoice'));
  assert.equal(await ingest(mail(1),true,db,pending('invoice')),'review');
  assert.equal(canExpressInvoice(db.rows[0]),false);
  assert.equal(await ingest(mail(1),true,db,assert.fail),'duplicate');
  for(const reason of ['revision','payroll','bank','unsupported','invalid']){
    await ingest(mail(reason),false,db,pending(reason));
    const row=db.rows.at(-1);
    assert.equal(canExpressInvoice(row),false);
    assert.equal(await retry(db,row,mail(reason),assert.fail),'mismatch');
    assert.equal(await ingest(mail(reason),true,db,assert.fail),'duplicate');
  }
  assert.equal(stats(db.rows).pdfs_created,0);
  assert.equal(stats(db.rows).needs_review,6);
});

test('A failed build or a newly detected hold never publishes an Express retry',async()=>{
  for(const reason of ['bank','payroll']){
    const db=setup();db.save=db.save.bind(db);
    await ingest(mail(1),false,db,pending('invoice'));
    const [row]=db.rows;
    assert.equal(await retry(db,row,mail(1),async()=>{throw Error('Failed')}),'error');
    assert.equal(db.rows[0],row);
    assert.equal(await ingest(mail(1),true,db,pending(reason)),'review');
    assert.equal(db.rows[0].reason,reason);
    assert.equal(canExpressInvoice(db.rows[0]),false);
    assert.equal(stats(db.rows).pdfs_created,0);
  }
});

test('Invoice evidence is shared across modes. Changes with uncertain parties cannot evade revision checks',async()=>{
  for(const firstExpress of [true,false]){
    const db=setup();db.save=db.save.bind(db);
    assert.equal(await ingest(mail(1),firstExpress,db,fake('A','a')),'ready');
    if(!firstExpress){
      // A v0.11.0 standard entry retained the reference only in its download name.
      const f=db.rows[0].files[0];
      delete f.number;delete f.label;
    }
    assert.equal(await ingest(mail(2),!firstExpress,db,fake('A','a')),'linked');
    assert.equal(await ingest(mail(3),!firstExpress,db,fake('B','b')),'review');
    assert.equal(db.rows.at(-1).reason,'revision');
    assert.equal(stats(db.rows).pdfs_created,1);
  }
  const db=setup();db.save=db.save.bind(db);
  for(const id of [1,2]){
    assert.equal(await ingest(mail(id),true,db,fake('buyer'+id,'set'+id,{partiesKnown:true})),'ready');
  }
  assert.equal(stats(db.rows).pdfs_created,2);
});

test('An Express scan without a reference uses only the hash and ordinal for the filename',async()=>{
  const db=setup();db.save=db.save.bind(db);
  assert.equal(await ingest(mail(4),true,db,fake('A','a',{number:''})),'ready');
  assert.match(db.rows[0].files[0].name,/^EXPRESS_MODE_INVOICE_[0-9a-f]{10}_1\.pdf$/);
});

test('A legacy unclassified scan gets one explicit file reimport, without suggesting it is an invoice',async()=>{
  const db=setup();db.save=db.save.bind(db);
  await ingest(mail(1),false,db,pending('scan'));
  const [old]=db.rows;
  delete old.invoiceExpressVersion;
  old.expressAttempt=true;
  old.labels=['UNKNOWN'];
  assert.equal(canExpressInvoice(old),false);
  assert.equal(await retry(db,old,mail(1),assert.fail),'mismatch');
  assert.equal(await ingest(mail(1),true,db,fake('A','a'),false,undefined,assert.fail),'ready');
  assert.equal(db.rows[0].id,old.id);
  assert.equal(stats(db.rows).prior_review_open,0);
});

test('An attached conversation can be reimported once from a legacy unsupported row',async()=>{
  for(const oldExpress of [true,false]){
    const db=setup();db.save=db.save.bind(db);
    const previous=async()=>({...await pending('unsupported')(),labels:['UNKNOWN']});
    await ingest(mail(1),oldExpress,db,previous);
    const [before]=db.rows;
    assert.equal(canExpressInvoice(before),false);
    assert.equal(await ingest(mail(1),false,db,assert.fail),'duplicate');
    assert.equal(await ingest(mail(1),true,db,fake('invoice','same')),'ready');
    assert.equal(db.rows[0].id,before.id);
    assert.equal(await ingest(mail(1),true,db,assert.fail),'duplicate');
    const s=stats(db.rows);
    assert.deepEqual([s.unique_emails,s.needs_review,s.express_unverified],[1,0,1]);
    assert.equal(s.prior_review_open,0);
  }
});

test('A thread can use the one-row shortcut, and unresolved files remain held',async()=>{
  const db=setup();db.save=db.save.bind(db);
  await ingest(mail(1),false,db,pending('thread'));
  assert.equal(canExpressInvoice(db.rows[0]),true);
  assert.equal(await retry(db,db.rows[0],mail(1),fake('invoice','same')),'ready');
  const previous=async()=>({...await pending('unsupported')(),labels:['UNKNOWN']});
  await ingest(mail(2),false,db,previous);
  assert.equal(await ingest(mail(2),true,db,previous),'review');
  assert.equal(await ingest(mail(2),true,db,assert.fail),'duplicate');
  assert.equal(stats(db.rows).needs_review,1);
});

test('Compact downloads only reprint the selected verified original and leave the archive alone',async()=>{
  const db=setup();db.save=db.save.bind(db);
  await ingest(mail(1),true,db,fake('invoice','same'));
  const row=db.rows[0],f=row.files[0];
  assert.equal(await compactCopy(mail(1),row,f,db,assert.fail),null);
  delete f.compact;
  f.name=f.name.replace('EXPRESS_MODE_', 'EXPRESS_UNVERIFIED_');
  const before=structuredClone(db.rows);
  assert.equal(await compactCopy(mail(2),row,f,db,assert.fail),null);
  assert.equal(await compactCopy(mail(1),row,f,db,pending('payroll')),null);
  assert.equal(await compactCopy(mail(1),row,f,db,fake('invoice','different')),null);
  const copy=await compactCopy(mail(1),row,f,db,fake('invoice','same',{bytes:'updated'}));
  assert.equal(copy.bytes,'updated');
  assert.match(copy.name,/^EXPRESS_MODE_/);
  assert.deepEqual(db.rows,before);
  const changed=async(...args)=>{
    await db.save({...row,priorReview:true});
    return fake('invoice','same')(...args);
  };
  assert.equal(await compactCopy(mail(1),row,f,db,changed),null);
});

test('A legacy Express scan may retry once in place without reopening unrelated holds',async()=>{
  for(const reason of ['scan','payroll','bank','invoice','ambiguous','revision','missing']){
    const db=setup();db.save=db.save.bind(db);
    await ingest(mail(8),true,db,pending(reason));
    const [row]=db.rows;
    Object.assign(row,{invoiceExpressVersion:1,labels:['INVOICE','UNKNOWN']});
    assert.equal(canExpressInvoice(row),reason==='scan');
    if(reason==='scan'){
      assert.equal(await retry(db,row,mail(7),assert.fail),'mismatch');
      assert.equal(await retry(db,row,mail(8),fake('A','packet')),'ready');
      assert.equal(db.rows[0].id,row.id);
      assert.equal(stats(db.rows).pdfs_created,1);
      assert.equal(stats(db.rows).needs_review,0);
    }
    assert.equal(await ingest(mail(8),true,db,assert.fail),'duplicate');
    assert.equal(stats(db.rows).unique_emails,1);
  }
  const db=setup();db.save=db.save.bind(db);
  await ingest(mail(9),true,db,pending('scan'));
  db.rows[0].invoiceExpressVersion=1;
  assert.equal(await ingest(mail(9),true,db,pending('scan')),'review');
  assert.equal(canExpressInvoice(db.rows[0]),false);
  assert.equal(await ingest(mail(9),true,db,assert.fail),'duplicate');
});

test('Reimporting previously unsupported Office originals reuses one unfiled row once',async()=>{
  for(const express of [false,true]){
    const db=setup();db.save=db.save.bind(db);
    const file=mail(' filename="Invoice.docx"');
    await ingest(file,false,db,pending('unsupported'));
    const old=db.rows[0];
    delete old.officeAttempt;
    assert.equal(await ingest(file,express,db,fake('invoice','same')),'ready');
    assert.equal(db.rows[0].id,old.id);
    assert.equal(await ingest(file,express,db,assert.fail),'duplicate');
    const s=stats(db.rows);
    assert.deepEqual([s.unique_emails,s.pdfs_created,s.needs_review],[1,1,0]);
  }
  const db=setup();db.save=db.save.bind(db);
  const file=mail(' filename="Costs.xlsx"');
  await ingest(file,false,db,pending('unsupported'));
  delete db.rows[0].officeAttempt;
  assert.equal(await ingest(file,false,db,pending('payroll')),'review');
  assert.equal(await ingest(file,false,db,assert.fail),'duplicate');
  assert.equal(db.rows[0].reason,'payroll');
});


test('legacy Office retries a previously unsupported exact original once, including pre-0.19 rows',async()=>{
  for(const name of ['Bill.doc','Labour.xls']){
    const db=setup();db.save=db.save.bind(db);
    const file=mail(' filename="'+name+'"');
    await ingest(file,false,db,pending('unsupported'));
    const old=db.rows[0];
    delete old.legacyOfficeAttempt;
    assert.ok(old.officeAttempt);
    assert.equal(await ingest(file,false,db,pending('unsupported')),'review');
    assert.equal(db.rows[0].id,old.id);
    assert.equal(await ingest(file,false,db,assert.fail),'duplicate');
    assert.equal(db.rows.length,1);
  }
});

function original(data,name='original.eml'){
  return Object.assign(new Blob([data]),{name});
}
async function copyRow(file,change={}){
  return {id:'old',hash:await digest(await file.arrayBuffer()),status:'review',files:[],skips:0,
    reason:'revision',labels:['INVOICE'],...change};
}
test('Global Express matches exact originals without a ledger write or retry on re-drop',async()=>{
  const file=original('sample'),other=original('different');
  const row=await copyRow(file),before=structuredClone(row);
  const vault={rows:[row],save:()=>assert.fail('no save')};
  const bag=copies(vault);
  const remembered=[];
  const remember=(id,source)=>remembered.push([id,source]);
  assert.equal(await ingest(file,true,vault,()=>assert.fail('no rerun'),false,null,remember,undefined,true),'reconnected');
  assert.deepEqual(remembered,[['old',file]]);
  const matches=await bag.match([other,file,file],vault.rows,remember);
  assert.equal(matches.size,1);
  assert.equal(matches.get(row),file);
  await assert.rejects(bag.make(row,other,()=>assert.fail('wrong bytes')),{code:'mismatch'});
  const pdf=await bag.make(row,file,async(bytes,...flags)=>{
    assert.deepEqual(flags,[true,null,null,null,true]);
    return {bytes:new Uint8Array([1,2]),pages:1};
  });
  assert.equal(bag.get(row),pdf);
  assert.equal(await bag.make(row,file,()=>assert.fail('cached')),pdf);
  assert.deepEqual(vault.rows,[before]);
  assert.equal(stats(vault.rows).downloads_requested,0);
  vault.rows[0]={...row,status:'ready'};
  assert.equal(bag.get(row),undefined);
  assert.equal(needsCopy(vault.rows[0]),false);
});
test('Global Express rejects sensitive or stale rows and failed copies leave no artifacts',async()=>{
  const file=original('source');
  for(const reason of ['bank','payroll']){
    const row=await copyRow(file,{reason}),bag=copies({rows:[row]});
    await assert.rejects(bag.make(row,file,()=>assert.fail('blocked')),{code:reason});
    assert.equal((await bag.match([file],[row],()=>assert.fail('held'))).size,0);
  }
  const row=await copyRow(file,{status:'error',reason:'PDF'});
  const vault={rows:[row]},bag=copies(vault);
  assert(needsCopy(row)&&needsCopy({...row,status:'ready',priorReview:true}));
  await assert.rejects(bag.make(row,file,async()=>({bytes:new Uint8Array(),pages:0})),{code:'INCOMPLETE'});
  await assert.rejects(bag.make(row,file,async()=>{throw Object.assign(Error(),{code:'payroll'})}),{code:'payroll'});
  await assert.rejects(bag.make(row,file,async()=>{
    vault.rows.length=0;return {bytes:new Uint8Array([2]),pages:1};
  }),{code:'mismatch'});
  assert(!bag.get(row));
});
test('Stored ZIP uses safe unique filenames, CRC32 and a bounded number of copies',async()=>{
  const entry={name:'EXPRESS_REVIEW_0000000000000001.pdf',bytes:new TextEncoder().encode('123456789')};
  assert.throws(()=>zipCopies([{...entry,name:'../source.eml'}]));
  assert.throws(()=>zipCopies([entry,entry]));
  assert.throws(()=>zipCopies(Array(51).fill(entry)),{code:'LIMIT'});
  const data=new DataView(await zipCopies([entry,{...entry,name:entry.name.replace('1','2')}]).arrayBuffer());
  assert.equal(data.getUint32(14,true),0xcbf43926);
  const end=data.byteLength-22;
  assert.equal(data.getUint32(end,true),0x06054b50);
  assert.equal(data.getUint16(end+10,true),2);
  const central=data.getUint32(end+16,true);
  assert.equal(data.getUint32(central,true),0x02014b50);
  assert.equal(data.getUint32(central+16,true),0xcbf43926);
  assert.equal(central+data.getUint32(end+12,true),end);
});
