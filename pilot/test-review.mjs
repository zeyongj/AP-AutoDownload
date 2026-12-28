import test from 'node:test';
import assert from 'node:assert/strict';
import {csv,ingest,revisit,stats} from './ledger.js';
import {makeEngine} from './engine.js';

// Preserve row identity until the simulated commit, just like the browser vault.
function vault(){
  const rows=[],pdfs=[];
  const db={rows,pdfs,async save(row,outputs=[]){
    if(db.full)throw new Error('No space');
    const i=rows.findIndex(v=>v.id===row.id);
    if(i<0)rows.unshift(row);else rows[i]=row;
    pdfs.push(...outputs);
  }};
  return db;
}
const mail=(n,name='sample.eml')=>new File(['Fictional mail ',n],name);
const invoice={mode:'invoice',label:'INVOICE',ids:[2,1],number:'INV-577',identity:'buyer-a',evidence:'set-a'};
const other={identity:'buyer-b',evidence:'set-b',number:'inv-577'};

// Simulate the engine boundary. The review callback must approve before any
// PDF can be built. Normal imports use the separate evidence check.
function processMail({reason='invoice',plan={},pages=[1,2]}={}){
  return async(bytes,express,prepare,onProgress,review)=>{
    const candidate=plan&&{...invoice,...plan};
    const record={subject:'Synthetic invoice',labels:['INVOICE'],reason,
      status:reason?'review':'ready',plans:reason?[]:[candidate]};
    if(reason==='invoice')record.missing=['buyer'];
    if(review){
      assert.equal(express,false);
      const proposal=candidate&&{candidate,missing:record.missing,number:candidate.number};
      const context={record,proposal,pages:pages.map(id=>({id})),mail:{body:'Only for preview'}};
      if(!await review(context))return null;
    }else await prepare(record);
    const outputs=record.plans.map(p=>({...p,pages:3,bytes:Uint8Array.of(1,2,3)}));
    delete record.plans;
    return {...record,outputs};
  };
}
const auto=plan=>processMail({reason:'',plan});
const confirm=({offer})=>{assert.ok(offer);return true};
async function pending(db,n=1,reason='invoice'){
  const file=mail(n);
  assert.equal(await ingest(file,false,db,processMail({reason})),'review');
  return [file,db.rows[0],db];
}

test('onReview receives the committed row ID and current File, including an identical reimport',async()=>{
  const db=vault(),events=[];
  const run=file=>ingest(file,false,db,processMail(),false,undefined,(id,eml)=>{
    const saved=db.rows.find(r=>r.id===id);
    events.push({id,file:eml,skips:saved.skips});
  });
  const first=mail(1),second=mail(1,'renamed.eml');
  db.full=true;
  await assert.rejects(run(first),/No space/);
  assert.equal(events.length,0);
  db.full=false;
  assert.equal(await run(first),'review');
  assert.equal(await run(second),'duplicate');
  const {id}=db.rows[0];
  assert.deepEqual(events.map(e=>[e.id,e.skips]),[[id,0],[id,1]]);
  assert.equal(events[0].file,first);
  assert.equal(events[1].file,second);
  assert.equal(db.rows.length,1);
});

test('onReview keeps an earlier exception accessible after Express and on duplicate imports',async()=>{
  const db=vault(),[file,row]=await pending(db,1,'claim'),ids=[];
  const run=()=>ingest(file,true,db,auto({mode:'express'}),false,undefined,id=>ids.push(id));
  assert.equal(await run(),'ready');
  assert.equal(await run(),'duplicate');
  assert.deepEqual(ids,[row.id,row.id]);
  assert.equal(stats(db.rows).prior_review_open,1);
  assert.equal(db.pdfs.length,1);
});

test('Wrong bytes never open a preview. Cancelling a correct preview keeps all counters and evidence',async()=>{
  const db=vault(),args=await pending(db),before=structuredClone(db.rows);
  assert.equal(await revisit(mail(99),args[1],db,assert.fail,assert.fail),'mismatch');
  let shown=0;
  assert.equal(await revisit(...args,processMail(),async({offer,mail})=>{
    shown++;
    assert.equal(offer.number,invoice.number);
    assert.equal(mail.body,'Only for preview');
    return false;
  }),'cancel');
  assert.equal(shown,1);
  assert.deepEqual(db.rows,before);
  assert.equal(db.pdfs.length,0);
});

test('Manual confirmation saves exactly one PDF on the original row and cannot be replayed',async()=>{
  const db=vault(),[file,row]=await pending(db);
  assert.equal(await revisit(mail(1,'renamed.eml'),row,db,processMail(),confirm),'ready');
  const [saved]=db.rows,[pdf]=saved.files;
  for(const key of ['id','at','hash','skips'])assert.equal(saved[key],row[key]);
  assert.equal(saved.status,'ready');
  assert.equal(saved.reason,'');
  assert.ok(saved.reviewedAt>=row.at);
  assert.ok(!('missing' in saved));
  assert.equal(pdf.manual,true);
  assert.equal(pdf.number,invoice.number);
  assert.deepEqual(db.pdfs[0].ids,[2,1]);
  assert.doesNotMatch(JSON.stringify(saved),/Only for preview|candidate|bytes/);
  assert.doesNotMatch(csv(db.rows),/Synthetic|INV-577|preview/);
  const s=stats(db.rows);
  assert.deepEqual([s.unique_emails,s.pdfs_created,s.pages,s.needs_review,s.duplicates_skipped],[1,1,3,0,0]);
  assert.equal(await revisit(file,row,db,assert.fail,assert.fail),'stale');
  assert.equal(await ingest(file,false,db,assert.fail,false,undefined,assert.fail),'duplicate');
  assert.equal(db.pdfs.length,1);
});

test('A failed save preserves the pending review and can be retried without a second import',async()=>{
  const db=vault(),args=await pending(db),before=structuredClone(db.rows);
  db.full=true;
  await assert.rejects(revisit(...args,processMail(),confirm),/No space/);
  assert.deepEqual(db.rows,before);
  assert.equal(db.pdfs.length,0);
  db.full=false;
  assert.equal(await revisit(...args,processMail(),confirm),'ready');
  assert.equal(db.rows.length,1);
  assert.equal(db.pdfs.length,1);
});

test('Only one explicitly manual output can be committed after confirmation',async()=>{
  const db=vault(),args=await pending(db);
  for(const change of [r=>r.outputs[0].manual=false,r=>r.outputs.push(r.outputs[0]),r=>r.status='review']){
    const invalid=async(...params)=>{
      const result=await processMail()(...params);
      change(result);
      return result;
    };
    assert.equal(await revisit(...args,invalid,confirm),'stale');
  }
  assert.equal(db.rows[0],args[1]);
  assert.equal(db.pdfs.length,0);
});

test('Both historical and newly detected holds block generation even if the UI returns true',async()=>{
  for(const reason of ['payroll','bank','scan','revision','claim','missing','invalid','unsupported','ambiguous']){
    for(const [old,current] of [[reason,'invoice'],['invoice',reason]]){
      const db=vault(),args=await pending(db,1,old);
      assert.equal(await revisit(...args,processMail({reason:current}),context=>{
        assert.equal(context.offer,null);
        assert.equal(context.reason,reason);
        return true;
      }),'cancel');
      assert.equal(db.rows[0],args[1]);
      assert.equal(db.pdfs.length,0);
    }
  }
});

test('Missing numbers and partial, repeated or foreign pages never yield an offer',async()=>{
  const db=vault(),args=await pending(db);
  for(const plan of [null,{mode:'express'},{number:''},{ids:[1]},{ids:[1,1]},{ids:[1,3]}]){
    assert.equal(await revisit(...args,processMail({plan}),({offer})=>{
      assert.equal(offer,null);
      return true;
    }),'cancel');
  }
  assert.equal(db.pdfs.length,0);
});

test('Manual review blocks linked evidence and revisions under changed party metadata',async()=>{
  const db=vault();
  assert.equal(await ingest(mail(1),false,db,auto(),false,undefined,assert.fail),'ready');
  const args=await pending(db,2);
  for(const [plan,reason] of [[{identity:'buyer-b'},'linked'],[other,'revision']]){
    assert.equal(await revisit(...args,processMail({plan}),context=>{
      assert.equal(context.offer,null);
      assert.equal(context.reason,reason);
      return true;
    }),'cancel');
  }
  assert.equal(db.pdfs.length,1);
  assert.equal(db.rows[0],args[1]);
});

test('Automatic imports respect a manual archive across party changes and only flag changed evidence',async()=>{
  const db=vault(),args=await pending(db),events=[];
  assert.equal(await revisit(...args,processMail(),confirm),'ready');
  const run=(n,plan)=>ingest(mail(n),false,db,auto(plan),false,undefined,id=>events.push(id));
  assert.equal(await run(2,{identity:'buyer-b'}),'linked');
  assert.equal(await run(3,other),'review');
  assert.equal(db.rows[0].reason,'revision');
  assert.deepEqual(events,[db.rows[0].id]);
  assert.equal(db.pdfs.length,1);
});

test('An older archive can still block a changed invoice with the same number and different parties',async()=>{
  const db=vault();
  assert.equal(await ingest(mail(1),false,db,auto({number:'INV/577'})),'ready');
  // v0.11.0 kept only the sanitized number in the generated filename.
  const archived=db.rows[0].files[0];
  delete archived.number;
  delete archived.manual;
  assert.match(archived.name,/^AP_INVOICE_INV-577_[a-f0-9]{10}_1\.pdf$/);
  const args=await pending(db,2);
  const plan={...other,number:'inv/577'};
  assert.equal(await revisit(...args,processMail({plan}),({offer,reason})=>{
    assert.equal(offer,null);
    assert.equal(reason,'revision');
    return true;
  }),'cancel');
  assert.equal(db.pdfs.length,1);
});

test('An empty set of pages cannot become an invoice',async()=>{
  const db=vault(),args=await pending(db);
  assert.equal(await revisit(...args,processMail({pages:[],plan:{ids:[]}}),({offer})=>{
    assert.equal(offer,null);
    return true;
  }),'cancel');
  assert.equal(db.pdfs.length,0);
});

test('A truthy dialog result is insufficient without an explicit boolean confirmation',async()=>{
  const db=vault(),args=await pending(db);
  for(const result of ['cancel',{},1]){
    assert.equal(await revisit(...args,processMail(),()=>result),'cancel');
  }
  assert.equal(db.pdfs.length,0);
});

test('A row replaced while its preview is open cannot be overwritten',async()=>{
  const db=vault(),args=await pending(db);
  const newer={...args[1],reason:'payroll'};
  const result=await revisit(...args,processMail(),async()=>{
    await db.save(newer);
    return true;
  });
  assert.equal(result,'stale');
  assert.equal(db.rows[0],newer);
  assert.equal(db.pdfs.length,0);
});

test('Outlook MSG originals can reopen review by exact bytes and a new export cannot replace them',async()=>{
  const db=vault(),file=mail(21,'invoice.msg');
  assert.equal(await ingest(file,false,db,processMail()),'review');
  const [row]=db.rows;
  assert.equal(await revisit(mail(22,'invoice.msg'),row,db,assert.fail,assert.fail),'mismatch');
  assert.equal(await revisit(mail(21,'renamed.MSG'),row,db,processMail(),confirm),'ready');
  assert.equal(stats(db.rows).unique_emails,1);
  assert.equal(db.pdfs.length,1);
});

// A packet copy lives only while reviewing a freshly screened original. Its
// renderer never participates in the normal archive / manual approval flow.
function packetProcess({reason='referenceConflict',ids=[3,1,2],buildCopy=assert.fail}={}){
  return async(bytes,express,prepare,onProgress,review)=>{
    assert.equal(express,false);
    const context={
      mail:{reviewPacket:true,thread:{body:'Attached correspondence'}},
      record:{status:'review',reason,plans:[]},pages:[1,2,3].map(id=>({id})),
      proposal:{copyIds:ids,subjectNumber:'TEST-100',invoiceNumber:'TEST-200'},
      buildCopy
    };
    assert.equal(await review(context),false);
    return null;
  };
}

test('A local review copy leaves history and totals unchanged, including older unsupported originals',async()=>{
  for(const reason of ['unsupported','referenceConflict','packet']){
    const db=vault(),args=await pending(db,1,reason),rows=structuredClone(db.rows);
    const bytes=Uint8Array.of(42);
    const process=packetProcess({buildCopy:async()=>({bytes,pages:5})});
    assert.equal(await revisit(...args,process,async context=>{
      assert.equal(context.offer,null);
      assert.equal(context.reason,'referenceConflict');
      assert.deepEqual(context.copy.ids,[3,1,2]);
      assert.equal(context.copy.invoiceNumber,'TEST-200');
      assert.equal(context.copy.subjectNumber,'TEST-100');
      assert.deepEqual(await context.copy.render(),{bytes,pages:5});
      return true; // Even a buggy dialog cannot file the packet.
    }),'cancel');
    assert.deepEqual(db.rows,rows);
    assert.equal(db.pdfs.length,0);
    assert.deepEqual(stats(db.rows),stats(rows));
    assert.doesNotMatch(csv(db.rows),/TEST-200|TEST-100|Attached correspondence/);
  }
});

test('Packet copy refuses changed originals, hard holds, prior filings and incomplete page sets',async()=>{
  const reject=context=>{
    assert.equal(context.offer,null);
    assert.equal(context.copy,null);
    assert.equal(context.buildCopy,undefined);
    return true;
  };
  for(const reason of ['payroll','bank','revision','missing','invalid','conflict','claim','invoice']){
    const args=await pending(vault(),1,reason);
    assert.equal(await revisit(...args,packetProcess(),reject),'cancel');
    const legacy=await pending(vault(),1,'unsupported');
    assert.equal(await revisit(...legacy,packetProcess({reason}),reject),'cancel');
  }
  const args=await pending(vault(),1,'packet');
  const [,row,db]=args;
  assert.equal(await revisit(mail(2),row,db,assert.fail,assert.fail),'mismatch');
  for(const ids of [[],[1,2],[2,1,2],[1,2,4],null]){
    assert.equal(await revisit(...args,packetProcess({ids}),reject),'cancel');
  }
  row.priorReview=true;
  assert.equal(await revisit(...args,packetProcess(),reject),'cancel');
  row.priorReview=false;
  row.files=[{id:'existing'}];
  assert.equal(await revisit(...args,packetProcess(),reject),'cancel');
});

test('A stale packet download is discarded even if the row changes during rendering',async()=>{
  const db=vault(),args=await pending(db,1,'unsupported');
  const buildCopy=async()=>{
    await db.save({...args[1],reason:'payroll'});
    return {bytes:Uint8Array.of(42)};
  };
  assert.equal(await revisit(...args,packetProcess({reason:'packet',buildCopy}),async({copy})=>{
    assert.equal(await copy.render(),null);
    return false;
  }),'stale');
  assert.equal(db.rows[0].reason,'payroll');
  assert.equal(db.pdfs.length,0);
});

test('Engine builds a review packet only inside the open preview and never persists its proposal',async t=>{
  const original=globalThis.Worker;
  t.after(()=>{
    if(original===undefined)delete globalThis.Worker;
    else globalThis.Worker=original;
  });
  globalThis.Worker=class {
    postMessage({op}){
      let answer;
      if(op==='parse')answer={
        reviewPacket:true,thread:{body:'Private correspondence'},headers:{Subject:'Synthetic packet'},
        attachments:[1,2,3].map(part=>({type:'pdf',part,base64:'QQ=='}))
      };
      if(op==='plan')answer={
        labels:['INVOICE'],status:'review',reason:'packet',plans:[],
        review:{copyIds:[2,3,1],invoiceNumber:'SYN-500',subjectNumber:''}
      };
      this.onmessage({data:{ok:true,answer}});
    }
  };
  let copies=0,closed=0;
  const inspect=async(parts,express,readScan,thread)=>{
    assert.equal(thread,true);
    return {
      pages:parts.map(p=>({id:p.part})),
      async build(ids,mail,mode,label){
        assert.deepEqual(ids,[2,3,1]);
        assert.equal(mail.thread.body,'Private correspondence');
        assert.equal(mail.attachments.length,3);
        assert.equal(mode,'review-copy');
        assert.equal(label,'INVOICE');
        copies++;
        return {bytes:Uint8Array.of(1,2,3),pages:5};
      },
      async close(){closed++}
    };
  };
  const engine=await makeEngine('synthetic',{},[],{});
  const run=(...args)=>engine(inspect,null,...args);
  const db=vault(),file=mail(1);
  assert.equal(await ingest(file,true,db,run),'review');
  assert.equal(copies,0);
  assert.equal(closed,1);
  assert.equal(await revisit(file,db.rows[0],db,run,async({copy})=>{
    assert.equal((await copy.render()).pages,5);
    return false;
  }),'cancel');
  assert.equal(copies,1);
  assert.equal(closed,2);
  assert.doesNotMatch(JSON.stringify(db.rows),/SYN-500|copyIds|Private correspondence|buildCopy|bytes/);
  assert.equal(db.pdfs.length,0);
});

test('Global Express returns only a transient copy and honours worker holds and source failures',async t=>{
  const original=globalThis.Worker;
  t.after(()=>{
    if(original===undefined)delete globalThis.Worker;
    else globalThis.Worker=original;
  });
  let reason='globalCopy',closed=0,built=0,ids=[];
  globalThis.Worker=class {
    postMessage({op}){
      assert.ok(['init','copy-parse','copy-plan'].includes(op));
      const answer=op==='copy-parse'?{copyOnly:true,headers:{Subject:'Fictional'},attachments:[]}:
        {reason,status:'review',plans:[],review:{copyIds:ids}};
      this.onmessage({data:{ok:true,answer}});
    }
  };
  const inspect=async(parts,express,readScan,thread,photos,copy)=>{
    assert.equal(copy,true);
    assert.equal(express,false); // native text is still extracted
    assert.equal(readScan,undefined);
    return {pages:[],async close(){closed++},async build(order,mail,mode,label){
      assert.deepEqual(order,[]);
      assert.equal(mode,'global-copy');
      assert.equal(label,'COPY');
      if(++built>1)throw Object.assign(new Error(),{code:'PDF'});
      return {bytes:Uint8Array.of(4,5),pages:1};
    }};
  };
  const engine=await makeEngine('synthetic',{},[],{});
  const never=()=>assert.fail('No OCR, filing or manual decision in copy mode');
  const run=()=>engine(inspect,never,Uint8Array.of(1),true,never,never,never,true);
  assert.deepEqual(await run(),{bytes:Uint8Array.of(4,5),pages:1});
  for(reason of ['payroll','bank','invalid','unsupported','office','layout','missing']){
    await assert.rejects(run(),{code:reason});
  }
  reason='globalCopy';ids=null;
  await assert.rejects(run(),{code:'INCOMPLETE'});
  ids=[];
  await assert.rejects(run(),{code:'PDF'});
  assert.equal(closed,10);
  assert.equal(built,2);
});

import {passwordSession} from './passwords.js';

test('credentials are optional, bound to the attachment and remembered only after export', async()=>{
  const first={sha:'1'.repeat(64)},second={sha:'2'.repeat(64)};
  let calls=0;
  const session=passwordSession(async()=>({password:'sample '+ ++calls,remember:true}));
  await session.use(async ask=>{
    assert.equal(await ask(first),'sample 1');
    assert.equal(await ask(first),'sample 1');
    assert.equal(await ask(second),'sample 2');
  });
  assert.equal(session.size,0);
  await session.use(async ask=>{
    assert.equal(await ask(first),'sample 3');
    return {bytes:Uint8Array.of(1)};
  });
  assert.equal(session.size,1);
  await assert.rejects(session.use(async ask=>{
    assert.equal(await ask(first),'sample 3');
    await ask({...first,wrong:true});
  }),{code:'passwordIncorrect'});
  assert.equal(session.size,0);
  await assert.rejects(session.use(async ask=>{
    await ask(first);
    session.clear();
    return {bytes:Uint8Array.of(1)};
  }),{code:'passwordSkipped'});
  assert.equal(session.size,0);
});

test('skipped, unbound and one-use passwords cannot create stored credentials',async()=>{
  const item={sha:'a'.repeat(64)};
  const session=passwordSession(async()=>null);
  await assert.rejects(session.use(ask=>ask(item)),{code:'passwordSkipped'});
  await assert.rejects(session.use(ask=>ask({sha:'bad'})),{code:'INCOMPLETE'});
  const once=passwordSession(async()=>({password:'one use'}));
  await once.use(async ask=>{
    assert.equal(await ask(item),'one use');
    return {bytes:Uint8Array.of(1)};
  });
  assert.equal(once.size,0);
});

test('only an accepted Office prompt loads the optional reader, once per worker',async t=>{
  const original=globalThis.Worker;
  t.after(()=>{
    if(original===undefined)delete globalThis.Worker;
    else globalThis.Worker=original;
  });
  const sha='e'.repeat(64);
  const packages={reader:'test'};
  let locked=false,approved=false,loads=0,installed=0,failWorker=false;
  globalThis.Worker=class {
    terminate(){}
    postMessage({op,arg}){
      let answer;
      if(op==='init')assert.equal(arg.resources.reader,undefined);
      if(op==='office-init'){
        assert.deepEqual(arg,packages);
        assert.ok(approved);
        installed++;
      }
      if(op==='copy-parse'){
        if(failWorker){
          failWorker=false;
          this.onmessage({data:{ok:false,reason:'invalid'}});
          return;
        }
        if(locked&&!arg.passwords)answer={passwordRequired:{sha,name:'invoice.xlsx'}};
        else{
          if(locked)assert.equal(arg.passwords[sha],'fixture');
          answer={copyOnly:true,headers:{Subject:'Test'},attachments:[]};
        }
      }
      if(op==='copy-plan')answer={reason:'globalCopy',status:'review',plans:[],review:{copyIds:[]}};
      this.onmessage({data:{ok:true,answer}});
    }
  };
  const engine=await makeEngine('fixture',{},[],{},async(...args)=>{
    assert.deepEqual(args,[],'no mail or passwords may reach the loader');
    if(++loads===1)throw Error('network');
    return packages;
  });
  const render=async()=>({pages:[],build:()=>42,close:()=>{}});
  const run=()=>engine(render,null,Uint8Array.of(1),false,null,null,null,true,async question=>{
    assert.equal(question.office,true);
    return approved?'fixture':null;
  });
  assert.equal(await run(),42);
  locked=true;
  await assert.rejects(run(),{code:'passwordSkipped'});
  assert.equal(loads,0);
  approved=true;
  await assert.rejects(run(),{code:'officeTools'});
  assert.equal(installed,0);
  assert.equal(await run(),42);
  assert.equal(await run(),42);
  assert.equal(loads,2);
  assert.equal(installed,1);
  failWorker=true;
  await assert.rejects(run(),{code:'invalid'});
  assert.equal(await run(),42);
  assert.equal(installed,2,'a restarted worker needs its own reader');
});
