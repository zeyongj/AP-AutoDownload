import {inspect} from './render.js';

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
  return async function process(bytes,express,prepare){
    if(!worker)await boot();
    const mail=await request('parse',bytes);
    const parts=mail.attachments.map(a=>{
      const data=decode(a.base64);
      delete a.base64;
      return {...a,bytes:data};
    });
    const packet=await inspect(parts,false);
    try{
      const plan=await request('plan',JSON.stringify([mail,packet.pages,express]));
      const record={subject:mail.headers.Subject, ...plan};
      await prepare(record);
      const outputs=[];
      for(const item of record.plans){
        const built=await packet.build(item.ids,mail,item.mode);
        outputs.push({...built,...item});
      }
      delete record.plans;
      return {...record,outputs};
    }finally{await packet.close()}
  }
}
