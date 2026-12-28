// Keep encrypted rows and their PDFs together. Plain subjects, personal data and raw
// mail never become record keys. Optional reporting selects numeric counts only.
const enc = new TextEncoder(), dec = new TextDecoder();
const uid = () => crypto.randomUUID();
const isExpress = f => f.mode==='express';
const isExpressInvoice = f => isExpress(f)&&f.label==='INVOICE';
const isInvoice = f => f.mode==='invoice'||isExpressInvoice(f);
const uncertainParties = f => f.manual||(isExpressInvoice(f)&&!f.partiesKnown);
const total = (rows, fn) => rows.reduce((sum,row)=>sum+fn(row),0);
export const digest = async bytes=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),v=>v.toString(16).padStart(2,'0')).join('');

export function stats(rows){
  const files=rows.flatMap(m=>m.files);
  return {
    unique_emails:rows.length,
    emails_with_pdf:rows.filter(m=>m.files.length).length,
    classified_only:rows.filter(m=>m.status==='classified').length,
    needs_review:rows.filter(m=>m.status==='review').length,
    prior_review_open:rows.filter(m=>m.priorReview).length,
    payroll_holds:rows.filter(m=>m.reason==='payroll').length,
    processing_errors:rows.filter(m=>m.status==='error').length,
    linked_resends:rows.filter(m=>m.status==='linked').length,
    duplicates_skipped:total(rows,m=>m.skips),
    pdfs_created:files.length,
    pages:total(files,f=>f.pages),
    express_unverified:files.filter(isExpress).length,
    downloads_requested:total(files,f=>f.downloads)
  };
}

export function csv(rows){
  const snapshot=stats(rows);
  const result=['Auto Download v0.19.1,Single browser pilot','Export UTC,'+new Date().toISOString(),
                'Metric,Count',...Object.entries(snapshot).map(([k,v])=>k+','+v)];
  // Fixed labels only. Never include any value copied from a message.
  for(const k of ['PETTY_CASH','EMPLOYEE_REIMBURSEMENT','CHEQUE_REQUEST','INVOICE','STATEMENT','INQUIRY']){
    result.push(k+','+rows.filter(m=>m.labels.includes(k)).length);
  }
  return '\ufeff'+result.join('\r\n')+'\r\n';
}

function dbRequest(req){
  return new Promise((resolve,reject)=>{
    req.onsuccess=()=>resolve(req.result);
    req.onerror=()=>reject(req.error);
  });
}

export async function openVault(key,id){
  const req=indexedDB.open('auto-download-scanner-'+id,1);
  req.onupgradeneeded=()=>{for(const name of ['mail','pdf'])req.result.createObjectStore(name)};
  const db=await dbRequest(req);
  db.onversionchange=()=>location.reload();
  async function seal(data,aad){
    const iv=crypto.getRandomValues(new Uint8Array(12));
    const bytes=await crypto.subtle.encrypt({name:'AES-GCM',iv,additionalData:enc.encode(aad)},key,data);
    return {id:aad,iv,bytes};
  }
  async function unseal(value,aad){
    return crypto.subtle.decrypt({name:'AES-GCM',iv:value.iv,additionalData:enc.encode(aad)},key,value.bytes);
  }
  const encrypted=await dbRequest(db.transaction('mail').objectStore('mail').getAll());
  const rows=await Promise.all(encrypted.map(async v=>JSON.parse(dec.decode(await unseal(v,v.id)))));
  rows.sort((a,b)=>b.at-a.at);
  async function save(record,outputs=[]){
    const mail=await seal(enc.encode(JSON.stringify(record)),record.id);
    const pdfs=[];
    for(const [i,item] of outputs.entries())pdfs.push(await seal(item.bytes,record.files[i].id));
    await new Promise((resolve,reject)=>{
      const tx=db.transaction(['mail','pdf'],'readwrite');
      tx.oncomplete=resolve;
      tx.onabort=()=>reject(tx.error);
      try{
        tx.objectStore('mail').put(mail,mail.id);
        for(const pdf of pdfs)tx.objectStore('pdf').add(pdf,pdf.id);
      }catch(error){tx.abort();reject(error)}
    });
    const pos=rows.findIndex(m=>m.id===record.id);
    if(pos>=0)rows[pos]=record;else rows.unshift(record);
  }
  async function readFile(file){
    const value=await dbRequest(db.transaction('pdf').objectStore('pdf').get(file.id));
    return new Uint8Array(await unseal(value,file.id));
  }
  async function noteDownload(m,f){
    await save({...m, files:m.files.map(v=>v.id===f.id?{...v,downloads:v.downloads+1}:v)});
  }
  function clear(){
    return new Promise((resolve,reject)=>{
      const tx=db.transaction(['mail','pdf'],'readwrite');
      tx.oncomplete=resolve;tx.onabort=()=>reject(tx.error);
      for(const name of ['mail','pdf'])tx.objectStore(name).clear();
    });
  }
  return {rows,save,readFile,noteDownload,clear};
}

const safeNumber=n=>String(n||'').replace(/[^a-zA-Z0-9-]+/g,'-').slice(0,40);
function sameNumber(file,number){
  if(file.number)return file.number.toLowerCase()===number.toLowerCase();
  // Older releases saved only the sanitized reference in the download name.
  const legacy=/^AP_INVOICE_(.+)_[a-f0-9]{10}_\d+\.pdf$/i.exec(file.name||'');
  return !!legacy&&legacy[1].toLowerCase()===safeNumber(number).toLowerCase();
}

function checkEvidence(rows,record){
  if(!record.plans.length)return;
  const files=rows.flatMap(m=>m.files),fresh=[];
  for(const item of record.plans){
    const archived=[...files,...fresh];
    // Manual and Express invoices can lack one or both party fields.
    // If either side is uncertain, check the number across filing modes.
    if(isInvoice(item)&&item.number&&archived.some(f=>isInvoice(f)&&
        (uncertainParties(item)||uncertainParties(f))&&sameNumber(f,item.number)&&f.evidence!==item.evidence)){
      record.status='review';record.reason='revision';record.plans=[];return;
    }
    const same=archived.find(f=>f.identity===item.identity);
    if(same&&same.evidence!==item.evidence){
      record.status='review';record.reason='revision';record.plans=[];return;
    }
    if(same||archived.some(f=>f.evidence===item.evidence))continue;
    fresh.push(item);
  }
  if(!fresh.length){record.status='linked';record.reason='linked'}
  record.plans=fresh;
}

function fileEntries(outputs,hash){
  return outputs.map(({mode,number,identity,evidence,pages,label,manual,partiesKnown},i)=>{
    const num=safeNumber(number);
    const name=[isExpress({mode})?'EXPRESS_MODE':'AP',label,num,hash.slice(0,10),i+1].filter(Boolean).join('_')+'.pdf';
    return {id:uid(),name,mode,label,number,identity,evidence,pages,compact:true,downloads:0,manual:!!manual,partiesKnown:!!partiesKnown};
  });
}

// Reprint an earlier Express download using the current renderer. Do not
// replace evidence, reduce cumulative pages or create a second ledger row.
export async function compactCopy(file,row,archived,vault,process){
  const current=()=>vault.rows.includes(row)&&row.files.includes(archived);
  if(!current()||row.status!=='ready'||row.priorReview||!isExpress(archived)||archived.compact)return null;
  const bytes=new Uint8Array(await file.arrayBuffer());
  if(await digest(bytes)!==row.hash||!current())return null;
  const match=p=>isExpress(p)&&p.identity===archived.identity&&p.evidence===archived.evidence;
  const result=await process(bytes,true,record=>{
    const plans=record.status==='ready'?record.plans.filter(match):[];
    record.plans=plans.length===1?plans:[];
  });
  if(!current()||result?.status!=='ready'||result.outputs.length!==1||!match(result.outputs[0]))return null;
  return {bytes:result.outputs[0].bytes,name:archived.name.replace(/^EXPRESS_UNVERIFIED_/,'EXPRESS_MODE_')};
}

// The same browser lock used for imports must be held throughout this call.
// An explicit review is not an import. Never add a row or increment skip counts.
export async function revisit(file,original,vault,process,show){
  const current=()=>vault.rows.find(row=>row.id===original.id);
  const bytes=new Uint8Array(await file.arrayBuffer());
  if(await digest(bytes)!==original.hash)return 'mismatch';
  if(current()!==original)return 'stale';
  let accepted=false;
  const result=await process(bytes,false,()=>{},undefined,async context=>{
    const {record,proposal,buildCopy,...source}=context;
    // An older Scanner could only record "unsupported" for this structure.
    // Recheck every page and both hold states before exposing any local copy.
    const packetReason=r=>r==='packet'||r==='referenceConflict';
    const ids=proposal?.copyIds;
    const canCopy=()=>current()===original&&original.status==='review'&&!original.priorReview&&
      !original.files.length&&(original.reason==='unsupported'||packetReason(original.reason))&&
      record.status==='review'&&packetReason(record.reason)&&record.plans.length===0&&
      source.mail.reviewPacket===true&&source.mail.thread&&typeof buildCopy==='function'&&
      Array.isArray(ids)&&ids.length>0&&ids.length===source.pages.length&&
      new Set(ids).size===ids.length&&source.pages.every((p,i)=>p.id===i+1&&ids.includes(p.id));
    const copy=canCopy()?{
      ids:[...ids],invoiceNumber:proposal.invoiceNumber,subjectNumber:proposal.subjectNumber,
      async render(){
        if(!canCopy())return null;
        const result=await buildCopy();
        return canCopy()?result:null;
      }
    }:null;
    const plan=proposal?.candidate;
    const eligible=original.status==='review'&&original.reason==='invoice'&&!original.files.length&&
      !original.priorReview&&record.status==='review'&&record.reason==='invoice'&&
      plan?.mode==='invoice'&&plan.number&&context.pages.length>0&&plan.ids.length===context.pages.length&&
      new Set(plan.ids).size===context.pages.length&&context.pages.every(p=>plan.ids.includes(p.id));
    let decision=null;
    if(eligible){
      decision={status:'ready',reason:'',plans:[{...plan,manual:true}]};
      checkEvidence(vault.rows,decision);
    }
    const freshReason=original.reason==='invoice'||copy||packetReason(original.reason)||
      (original.reason==='unsupported'&&['bank','payroll','missing','invalid'].includes(record.reason));
    const confirmed=await show({...source,copy,offer:decision?.status==='ready'?proposal:null,
      reason:decision?.reason||(freshReason?record.reason:original.reason)||original.reason});
    if(confirmed!==true||decision?.status!=='ready'||current()!==original)return false;
    accepted=true;
    Object.assign(record,decision);
    return true;
  });
  if(current()!==original)return 'stale';
  if(!accepted||!result)return 'cancel';
  if(current()!==original||result.status!=='ready'||result.outputs?.length!==1||
     !result.outputs[0].manual)return 'stale';
  const files=fileEntries(result.outputs,original.hash);
  const updated={...original,status:'ready',reason:'',files,reviewedAt:Date.now()};
  delete updated.missing;
  await vault.save(updated,result.outputs);
  return 'ready';
}

// v0.12 could mark Express as attempted even though it only supported
// requests. Track invoice support independently, once per planner generation.
// Version 2 changes scan handling only. Other completed attempts stay final.
const invoiceExpressVersion=2;
function invoiceRetry(row,allowUnknownScan){
  if(row?.status!=='review'||row.files.length||row.priorReview||
     (row.invoiceExpressVersion??0)>=(row.reason==='scan'?invoiceExpressVersion:1))return false;
  if(row.reason==='invoice'||row.reason==='thread')return true;
  if(row.reason!=='scan'&&row.reason!=='ambiguous')return false;
  // Old scan rows may lack a label because the filename was not inspected.
  // Only a deliberate reimport can supply that missing original evidence.
  return row.labels.includes('INVOICE')||(allowUnknownScan&&row.reason==='scan'&&
    row.labels.length===1&&row.labels[0]==='UNKNOWN');
}

export function canExpressInvoice(row){
  return invoiceRetry(row,false);
}

export const needsCopy=row=>row.status==='review'||row.status==='error'||!!row.priorReview;
export async function ingest(file,express,vault,process,useOCR=false,onProgress,onReview,expectedRow,reconnect=false){
  const bytes=new Uint8Array(await file.arrayBuffer());
  const hash=await digest(bytes);
  const {rows,save}=vault;
  const old=rows.find(m=>m.hash===hash);
  // A one-row action must never import a different email or affect its counts.
  if(expectedRow!==undefined&&(old!==expectedRow||!express||!canExpressInvoice(old)))return 'mismatch';
  // Reattaching pending originals through Global Express is not a retry,
  // a duplicate import, or permission to convert a review into an archive.
  if(reconnect&&expectedRow===undefined&&old&&needsCopy(old)){
    onReview?.(old.id,file);
    return 'reconnected';
  }
  // Before attached correspondence was supported, the parser stopped before
  // classifying the invoice. Retry those exact originals only on a deliberate
  // drop, and only once. The full parser and all holds still run.
  const retryThread=express&&expectedRow===undefined&&old?.status==='review'&&
    old.reason==='unsupported'&&!old.files.length&&!old.priorReview&&
    old.labels.length===1&&old.labels[0]==='UNKNOWN'&&!old.threadAttempt;
  // An explicit drop of exactly the same, still-unfiled original can
  // retry formats added after its first import. Never reopen a filed row.
  let retryOffice=false;
  if(expectedRow===undefined&&old?.status==='review'&&old.reason==='unsupported'&&
     !old.files.length&&!old.priorReview&&(!old.legacyOfficeAttempt||!old.officeAttempt)){
    const source=new TextDecoder('latin1').decode(bytes).replaceAll('\0','');
    retryOffice=(!old.legacyOfficeAttempt&&/\.(?:doc|xls)\b|application\/(?:msword|vnd\.ms-excel)\b/i.test(source))||
      (!old.officeAttempt&&/\.(?:docx|xlsx)\b|officedocument\.(?:wordprocessingml|spreadsheetml)\./i.test(source));
  }
  const retryInvoice=express&&(retryThread||retryOffice||invoiceRetry(old,true));
  const retry=old && !old.files.length && (old.status==='error' ||
    (useOCR && !express && !old.ocrAttempt && ['scan','claim'].includes(old.reason)) ||
    retryInvoice || retryOffice ||
    (express && !old.expressAttempt && ['claim','scan','missing','ambiguous'].includes(old.reason)));
  if(old&&!retry){
    await save({...old,skips:old.skips+1});
    if(old.status==='review'||old.priorReview)onReview?.(old.id,file);
    return 'duplicate';
  }
  const meta={id:old?.id||uid(),hash,officeAttempt:true,legacyOfficeAttempt:true,at:old?.at||Date.now(),skips:old?.skips||0,
              invoiceExpressVersion:express?invoiceExpressVersion:old?.invoiceExpressVersion??0,
              expressAttempt:express||!!old?.expressAttempt,ocrAttempt:(useOCR&&!express)||!!old?.ocrAttempt,labels:[],files:[],subject:'',checks:null};
  if(retryThread||old?.threadAttempt)meta.threadAttempt=true;
  let record,outputs;
  try{
    const data=await process(bytes,express,r=>checkEvidence(rows,r),onProgress);
    outputs=data.outputs;
    delete data.outputs;
    const files=fileEntries(outputs,hash);
    record={...meta,...data,files};
    if(old?.ocrPages?.length&&!record.ocrPages?.length){
      record.ocrPages=old.ocrPages;
      record.ocrSkipped=old.ocrSkipped;
    }
    // Invoice filing skips the missing metadata review by design. Express
    // request copies must still carry their earlier reconciliation exception.
    if(old?.status==='review' && files.some(isExpress)&&!(retryInvoice&&files.every(isExpressInvoice))){
      record.priorReview=true;
      record.checks=old.checks;
      record.reason=old.reason;
    }
  }catch(e){
    if(old?.status==='review')return 'error';
    record={...meta,status:'error',reason:typeof e.code==='string'?e.code:'invalid'};
    outputs=[];
  }
  if(expectedRow!==undefined&&vault.rows.find(m=>m.hash===hash)!==expectedRow)return 'mismatch';
  await save(record,outputs);
  if(needsCopy(record))onReview?.(record.id,file);
  return record.status;
}
