function failure(code){return Object.assign(new Error('Processing failed'),{code})}
const decode=s=>Uint8Array.fromBase64?Uint8Array.fromBase64(s):Uint8Array.from(atob(s),c=>c.charCodeAt(0));

// A single worker handles bounded requests sequentially. No message text enters a URL.
export async function makeEngine(runtime, resources, sources, screen, loadOffice){
  let worker,officeReady;
  function request(op,arg){
    return new Promise((resolve,reject)=>{
      const timer=setTimeout(()=>fail('TIMEOUT'),45000);
      function fail(code){
        clearTimeout(timer);
        worker.terminate();worker=null;
        reject(failure(code));
      }
      worker.onerror=()=>fail('engine');
      worker.onmessage=({data})=>{
        clearTimeout(timer);
        if(data.ok)resolve(data.answer);
        else fail(data.reason);
      };
      worker.postMessage({op,arg});
    })
  }
  async function boot(){
    officeReady=false;
    worker=new Worker(runtime);
    await request('init',{resources,sources,screen});
  }
  async function parseCopy(bytes,ask){
    const passwords=Object.create(null);
    let mail=await request('copy-parse',bytes);
    try{
      while(mail.passwordRequired){
        const {sha,name,wrong}=mail.passwordRequired;
        if(!ask)throw failure('password');
        if(!/^[a-f0-9]{64}$/.test(sha)||Object.keys(passwords).length>=60)throw failure('INCOMPLETE');
        // Never try a rejected password again, including a remembered one.
        const failed=wrong||Object.hasOwn(passwords,sha);
        const password=await ask({sha,name,wrong:failed,office:true});
        if(failed)throw failure('passwordIncorrect');
        if(!password)throw failure('passwordSkipped');
        // Only the Python reader emits these Office challenges. PDF.js
        // prompts stay on the PDF path. No mail or credential goes to the
        // component loader, and network time is outside the worker timeout.
        if(!officeReady){
          try{
            const packages=await loadOffice();
            await request('office-init',packages);
            officeReady=true;
          }catch{throw failure('officeTools')}
        }
        passwords[sha]=password;
        mail=await request('copy-parse',{bytes,passwords});
      }
      return mail;
    }finally{
      for(const sha of Object.keys(passwords))delete passwords[sha];
    }
  }
  await boot();
  return async function process(inspect,recognize,bytes,express,prepare,onProgress,review,globalCopy=false,ask){
    if(!worker)await boot();
    const mail=globalCopy?await parseCopy(bytes,ask):await request('parse',bytes);
    if(globalCopy && mail.copyOnly!==true)throw failure('INCOMPLETE');
    const parts=mail.attachments.map(a=>{
      const data=decode(a.base64);
      delete a.base64;
      const office=a.office;
      delete a.office;
      return {...a,bytes:data,office};
    });
    let page=0;
    const readScan=recognize&&!express&&!globalCopy?canvas=>{
      onProgress?.(++page);
      return recognize(canvas);
    }:undefined;
    // Express still reads native text for bank and payroll warnings.
    const photos=express && !mail.thread && !mail.kind &&
      parts.some(a=>a.type==='image'&&!a.inline) && parts.filter(a=>a.type==='pdf').length===1;
    // Inline art already used by rich HTML stays there. Let the copy renderer
    // keep every other image, even a small unreferenced picture.
    if(globalCopy)for(const part of parts){
      if(part.embedded && (part.embedded==='thread'?mail.thread:mail)?.rich && !part.inLetter){
        delete part.embedded;
      }
    }
    let packet;
    if(globalCopy&&mail.flags?.includes('bank'))throw failure('bank');
    try{
      packet=await inspect(parts,false,readScan,Boolean(mail.thread && (express||mail.reviewPacket)),photos,globalCopy,globalCopy?ask:undefined);
    }catch(error){
      if(globalCopy||review||!['password','restrictedPDF','interactivePDF'].includes(error?.code))throw error;
      // Retain the original subject and hold without storing password material.
      // Only an explicit Global Express copy can ask for a file password.
      const screened=await request('plan',JSON.stringify([mail,[],false]));
      const reason=['bank','payroll'].includes(screened.reason)?screened.reason:
        mail.flags?.includes('bank')?'bank':error.code;
      return {subject:mail.headers.Subject,labels:screened.labels||[],status:'review',reason,outputs:[]};
    }
    try{
      // Drawing commands and inline graphics stay in this renderer. Only
      // the screening text needs to make the round trip to the AP planner.
      const forRules=({rich,...letter})=>rich?
        {...letter,richText:rich.pages.map(p=>p.text).join('\n')}:letter;
      const input=forRules(mail);
      if(mail.thread)input.thread=forRules(mail.thread);
      const plan=await request(globalCopy?'copy-plan':'plan',JSON.stringify([input,packet.pages,express]));
      if(globalCopy){
        // A separate, one-shot result. There is no route from this branch to
        // filing, a review decision, or a persistent invoice plan.
        if(plan.reason!=='globalCopy')throw failure(plan.reason||'INCOMPLETE');
        if(plan.status!=='review'||plan.plans?.length!==0||!Array.isArray(plan.review?.copyIds))
          throw failure('INCOMPLETE');
        return await packet.build(plan.review.copyIds,mail,'global-copy','COPY');
      }
      const record={subject:mail.headers.Subject, ...plan};
      if(readScan){
        // A bounded excerpt lives only in the encrypted local row. Never
        // attach recognition text to a PDF, an asset URL or a shared report.
        record.ocrPages=packet.pages.filter(p=>p.ocrUsed).map(p=>({
          page:p.id,confidence:p.ocrConfidence,uncertain:!!p.ocrUncertain,
          text:p.text.slice(0,2400).replace(/[\u0000-\u0008\u000b-\u001f\u202a-\u202e\u2066-\u2069]/g,'')
        }));
        record.ocrSkipped=packet.pages.filter(p=>p.ocrSkipped).length;
      }
      // A proposal is valid only for this exact parse and the current screening
      // result. Never persist a plan, email body or preview in the history row.
      const proposal=record.review;
      delete record.review;
      if(proposal?.missing)record.missing=proposal.missing;
      if(review){
        // A review copy is transient. Its builder expires with this preview,
        // and is never put on an archive plan or a saved history record.
        const buildCopy=mail.reviewPacket===true && mail.thread && Array.isArray(proposal?.copyIds)
          ? ()=>packet.build(proposal.copyIds,mail,'review-copy','INVOICE') : null;
        const accepted=await review({record,proposal,mail,pages:packet.pages,preview:packet.preview,buildCopy});
        if(!accepted)return null;
      }else await prepare(record);
      const outputs=[];
      for(const item of record.plans){
        const built=await packet.build(item.ids,mail,item.mode,item.label);
        outputs.push({...built,...item});
      }
      delete record.plans;
      return {...record,outputs};
    }finally{await packet.close()}
  }
}
