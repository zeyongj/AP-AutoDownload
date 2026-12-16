// Keep encrypted rows and their PDFs together. Plain subjects, personal data and raw
// mail never become record keys. Optional reporting selects numeric counts only.
const enc = new TextEncoder(), dec = new TextDecoder();
const uid = () => crypto.randomUUID();
const isExpress = f => f.mode==='express';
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
  const result=['Auto Download v0.11.0,Single browser pilot','Export UTC,'+new Date().toISOString(),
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

function checkEvidence(rows,record){
  if(!record.plans.length)return;
  const files=rows.flatMap(m=>m.files),fresh=[];
  for(const item of record.plans){
    const same=[...files,...fresh].find(f=>f.identity===item.identity);
    if(same&&same.evidence!==item.evidence){
      record.status='review';record.reason='revision';record.plans=[];return;
    }
    if(same||[...files,...fresh].some(f=>f.evidence===item.evidence))continue;
    fresh.push(item);
  }
  if(!fresh.length){record.status='linked';record.reason='linked'}
  record.plans=fresh;
}

export async function ingest(file,express,vault,process,useOCR=false,onProgress){
  const {rows,save}=vault;
  const bytes=new Uint8Array(await file.arrayBuffer());
  const hash=await digest(bytes);
  const old=rows.find(m=>m.hash===hash);
  const retry=old && !old.files.length && (old.status==='error' ||
    (useOCR && !express && !old.ocrAttempt && ['scan','claim'].includes(old.reason)) ||
    (express && !old.expressAttempt && ['claim','scan','missing','ambiguous'].includes(old.reason)));
  if(old&&!retry){
    await save({...old,skips:old.skips+1});
    return 'duplicate';
  }
  const meta={id:old?.id||uid(),hash,at:old?.at||Date.now(),skips:old?.skips||0,
              expressAttempt:express||!!old?.expressAttempt,ocrAttempt:(useOCR&&!express)||!!old?.ocrAttempt,labels:[],files:[],subject:'',checks:null};
  let record,outputs;
  try{
    const data=await process(bytes,express,r=>checkEvidence(rows,r),onProgress);
    outputs=data.outputs;
    delete data.outputs;
    const files=outputs.map(({mode,number,identity,evidence,pages,label},i)=>{
      const num=String(number||'').replace(/[^a-zA-Z0-9-]+/g,'-').slice(0,40);
      const name=[isExpress({mode})?'EXPRESS_UNVERIFIED':'AP',label,num,hash.slice(0,10),i+1].filter(Boolean).join('_')+'.pdf';
      return {id:uid(),name,mode,identity,evidence,pages,downloads:0};
    });
    record={...meta,...data,files};
    if(old?.ocrPages?.length&&!record.ocrPages?.length){
      record.ocrPages=old.ocrPages;
      record.ocrSkipped=old.ocrSkipped;
    }
    // Producing a copy never resolves the earlier control exception.
    if(old?.status==='review' && files.some(isExpress)){
      record.priorReview=true;
      record.checks=old.checks;
      record.reason=old.reason;
    }
  }catch(e){
    if(old?.status==='review')return 'error';
    record={...meta,status:'error',reason:typeof e.code==='string'?e.code:'invalid'};
    outputs=[];
  }
  await save(record,outputs);
  return record.status;
}
