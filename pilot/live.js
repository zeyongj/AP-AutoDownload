// The relay URL is pinned at build time, never taken from a file or URL parameter.
const endpoint = typeof __TOTALS_ENDPOINT__ === 'string' ? __TOTALS_ENDPOINT__ : '';
export const sharingAvailable = () => Boolean(endpoint && location.protocol === 'https:');
const encode = value => new TextEncoder().encode(value);
export const fields = Object.freeze([
  'unique_emails', 'emails_with_pdf', 'classified_only', 'needs_review',
  'prior_review_open', 'processing_errors', 'linked_resends', 'duplicates_skipped',
  'pdfs_created', 'pages', 'express_unverified', 'downloads_requested'
]);

// Do not spread a ledger, a row, a CSV or even the full local stats object.
// Select primitives twice: here and independently in the Worker.
export function selectTotals(stats) {
  const counts = {};
  for (const name of fields) {
    const n = stats[name];
    if (!Number.isSafeInteger(n) || n < 0 || n > 2147483647) throw Error('Invalid counter');
    counts[name] = n;
  }
  return counts;
}

async function derive(key,role) {
  const bits = await crypto.subtle.deriveBits({name:'HKDF', hash:'SHA-256',
    salt:encode('Auto Download pilot 1'),info:encode('totals-'+role+'-v1')},key,256);
  return Array.from(new Uint8Array(bits), n=>n.toString(16).padStart(2,'0')).join('');
}

async function request(token,signal,body) {
  const headers = {Authorization:'Bearer '+token};
  if (body) headers['Content-Type']='application/json';
  const result=await fetch(endpoint, {method:body?'POST':'GET',body,headers,signal,
    mode:'cors',credentials:'omit',cache:'no-store',referrerPolicy:'no-referrer',redirect:'error'});
  if (result.status!==200 || !result.headers.get('content-type')?.includes('application/json'))
    throw Object.assign(Error('Sync failed'),{status:result.status});
  const data=await result.json();
  if(data.updatedAt!==null && (!Number.isSafeInteger(data.updatedAt)||data.updatedAt<=0)) throw Error('Invalid timestamp');
  return data;
}

export async function openSupervisor(file,onState) {
  if (!sharingAvailable() || file.size>512) throw Error('Unavailable');
  const bytes=await file.arrayBuffer();
  const access=JSON.parse(new TextDecoder().decode(bytes));
  if (access.format!=='Auto Download Supervisor 1' || !/^[0-9a-f]{64}$/.test(access.secret)) throw Error('Invalid file');
  const source=await crypto.subtle.importKey('raw',bytes,'HKDF',false,['deriveBits']);
  let token=await derive(source,'read'), active, closed=false, interval;
  function close(){
    closed=true;
    clearInterval(interval);
    active?.abort();
    token='';
    window.removeEventListener('online',wake);
    document.removeEventListener('visibilitychange',wake);
  }
  function wake(){ if(!document.hidden) refresh(); }
  async function refresh(initial=false) {
    if(closed||active)return;
    active=new AbortController();
    const timeout=setTimeout(()=>active?.abort(),8500);
    if(!initial) onState({status:'refreshing'});
    try{
      const data=await request(token,active.signal);
      if(closed)return;
      const counts=data.counts===null?null:selectTotals(data.counts);
      if(Boolean(counts)!==Boolean(data.updatedAt)) throw Error('Inconsistent relay state');
      onState({status:counts?'current':'waiting',counts,checkedAt:Date.now(),updatedAt:data.updatedAt});
    }catch(error){
      if(closed)return;
      if(initial){ close(); throw error; }
      if([401,403].includes(error.status)){close();onState({status:'denied'})}
      else onState({status:'offline'});
    }finally{clearTimeout(timeout);active=null}
  }
  await refresh(true);
  interval=setInterval(wake,10000);
  window.addEventListener('online',wake);
  document.addEventListener('visibilitychange',wake);
  return {refresh:()=>refresh(),close};
}

// At most one request in flight. Reconnects replace queued snapshots with the
// newest counters. The ledger itself is the durable retry source on re-open.
export function createPublisher(key,onStatus) {
  let active, timer, enabled=false, generation=0, retry=0, pending='', sent='', blocked=false;
  function schedule(ms) {
    if(!enabled || blocked || !pending || active || timer)return;
    timer=setTimeout(()=>{timer=null;send()},ms);
  }
  function retryNow(){
    if(!enabled||!pending)return;
    clearTimeout(timer);timer=null;retry=0;blocked=false;schedule(0);
  }
  async function send(){
    const seq=generation, value=pending;
    if(!enabled||!value||active)return;
    const abort=new AbortController();
    active=abort;
    const timeout=setTimeout(()=>abort.abort(),9000);
    onStatus('sending');
    try {
      const token=await derive(key,'write');
      if(seq!==generation)return;
      const result=await request(token,abort.signal,value);
      if(seq!==generation)return;
      sent=value;retry=0;
      if(pending===value) pending='';
      onStatus(pending?'pending':result.updatedAt?'shared':'waiting',result.updatedAt);
    } catch(error) {
      if(seq!==generation)return;
      if([400,401,403,409,413,415].includes(error.status)){
        blocked=true;
        onStatus(error.status===409?'conflict':'denied');
      }else{retry=Math.min(retry+1,5);onStatus('offline')}
    } finally {
      clearTimeout(timeout);
      if(active===abort)active=null;
      if(seq===generation)schedule(retry?Math.min(30000,1000*2**retry):1200);
    }
  }
  function update(stats) {
    if(!enabled)return;
    const value=JSON.stringify(selectTotals(stats));
    if(value===pending||(!pending&&sent===value))return;
    pending=value;
    if(!retry && !blocked && !active)onStatus('pending');
    schedule(350);
  }
  function stop() {
    enabled=false;generation++;clearTimeout(timer);timer=null;
    active?.abort();active=null;pending=sent='';blocked=false;retry=0;
    window.removeEventListener('online',retryNow);
    onStatus('off');
  }
  function start(stats) {
    if(enabled)return;
    enabled=true;
    window.addEventListener('online',retryNow);
    update(stats);
  }
  return {start,stop,update,retryNow};
}
