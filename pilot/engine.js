function failure(code){return Object.assign(new Error('Processing failed'),{code})}
const decode=s=>Uint8Array.fromBase64?Uint8Array.fromBase64(s):Uint8Array.from(atob(s),c=>c.charCodeAt(0));

// A single worker handles bounded requests sequentially. No message text enters a URL.
export async function makeEngine(runtime, resources, sources, screen){
  let worker;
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
    worker=new Worker(runtime);
    await request('init',{resources,sources,screen});
  }
  await boot();
  return async function process(inspect,recognize,bytes,express,prepare,onProgress,review,globalCopy=false){
    if(!worker)await boot();
    const mail=await request(globalCopy?'copy-parse':'parse',bytes);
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
    const packet=await inspect(parts,false,readScan,Boolean(mail.thread && (express||mail.reviewPacket)),photos,globalCopy);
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
