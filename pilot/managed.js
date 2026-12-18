// The server gives an enabled Scanner only its own wrapped component keys.
// Never use a component key to open the archive or submit a workload report.
const encode = value=>new TextEncoder().encode(value);
const salt = encode('Auto Download pilot 1');
const labels = ['app','engine','pdf','ocr'];
const unauthorized = ()=>Object.assign(Error('Access unavailable'),{code:'access'});

export async function openSeat(source, id, endpoint) {
  if (!Number.isInteger(id)||id<1||id>4||!endpoint) throw unauthorized();
  const bits = await crypto.subtle.deriveBits({
    name:'HKDF',hash:'SHA-256',salt,info:encode('totals-write-v1')
  },source,256);
  const token = Array.from(new Uint8Array(bits),n=>n.toString(16).padStart(2,'0')).join('');
  const wrapping = await crypto.subtle.deriveKey({
    name:'HKDF',hash:'SHA-256',salt,info:encode('grant-v2-'+id)
  },source,{name:'AES-GCM',length:256},false,['decrypt']);

  async function grant() {
    const controller = new AbortController();
    const timer = setTimeout(()=>controller.abort(),8000);
    try {
      const res = await fetch(endpoint,{headers:{Authorization:'Bearer '+token},mode:'cors',
        signal:controller.signal,credentials:'omit',redirect:'error',cache:'no-store',referrerPolicy:'no-referrer'});
      if ([401,403].includes(res.status)) throw unauthorized();
      if (res.status!==200||!res.headers.get('content-type')?.includes('application/json')) throw Error();
      const obj = await res.json();
      if (obj.id!==id || typeof obj.grant!=='string' || obj.grant.length!==208) throw unauthorized();
      return obj.grant;
    } catch(error) {
      if(error.code==='access')throw error;
      throw Object.assign(Error('Connection required'),{code:'connection'});
    } finally {clearTimeout(timer)}
  }

  let first = await grant();
  const bytes = Uint8Array.from(atob(first),ch=>ch.charCodeAt(0));
  const plain = new Uint8Array(await crypto.subtle.decrypt({name:'AES-GCM',iv:bytes.subarray(0,12)},
    wrapping,bytes.subarray(12)));
  if(plain.length!==128)throw unauthorized();
  const fingerprint=await crypto.subtle.digest('SHA-256',plain);
  const keys = new Map();
  try {
    for(const [i,name] of labels.entries()) {
      keys.set(name,await crypto.subtle.importKey('raw',plain.subarray(32*i,32*i+32),'AES-GCM',false,['decrypt']));
    }
  } finally {plain.fill(0)}
  let stopped=false;
  // An earlier response must not let a later action proceed after denial.
  async function verify(){
    if(stopped)throw unauthorized();
    try {
      const current=await grant();
      // Regenerating the server configuration changes wrapping nonces. Do
      // not interrupt unaffected seats if the component keys are unchanged.
      if(current!==first){
        const payload=Uint8Array.from(atob(current),ch=>ch.charCodeAt(0));
        const material=new Uint8Array(await crypto.subtle.decrypt({name:'AES-GCM',iv:payload.subarray(0,12)},
          wrapping,payload.subarray(12)));
        const fresh=new Uint8Array(await crypto.subtle.digest('SHA-256',material));
        material.fill(0);
        const initial=new Uint8Array(fingerprint);
        if(fresh.some((v,i)=>v!==initial[i]))throw unauthorized();
        first=current;
      }
      if(stopped)throw unauthorized();
    } catch(error) {
      stopped=true;
      throw error;
    }
  }
  return {id,keys,verify};
}

export function monitorSeat(seat, lock) {
  let locked=false;
  function end(reason){
    if(locked)return;
    locked=true;
    clearInterval(interval);
    window.removeEventListener('offline',offline);
    document.removeEventListener('visibilitychange',wake);
    seat.keys.clear();
    lock(reason);
  }
  async function check(){
    if(locked)return false;
    try{await seat.verify();return !locked}
    catch(error){end(error.code);return false}
  }
  function offline(){end('connection')}
  function wake(){if(!document.hidden)check()}
  const interval=setInterval(check,30000);
  document.addEventListener('visibilitychange',wake);
  window.addEventListener('offline',offline);
  return {id:seat.id,check,deny:()=>end('access')};
}
