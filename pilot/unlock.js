import {openSeat,monitorSeat} from './managed.js';
import {loadAsset,onceReady} from './assets.js';

const el=id=>document.getElementById(id);
const assets=__ASSETS__;
let zh=false, refresh=()=>{};
const text=(en,cn)=>zh?cn:en;
const panel=el('loading');
let component='engine', stage='loading', percent=0, retry;
function paintProgress(){
  const label=component==='engine'?text('Email engine','邮件引擎'):
    component==='office'?text('Office password tools','Office 密码组件'):
    component==='pdf'?text('PDF tools','PDF 工具'):text('On-device OCR','本机 OCR');
  const loading=stage==='loading';
  const failed=stage==='error';
  panel.dataset.state=stage;
  el('engineLabel').textContent=failed?label+text(' unavailable. Check your connection.','加载失败，请检查网络。'):
    stage==='ready'?label+text(' ready','已就绪'):
    loading&&component==='engine'&&el('gate').contains(panel)?
      text('Loading email engine · Unlock now','邮件引擎加载中，可立即解锁'):
    loading?text('Loading ','正在加载')+label:text('Starting ','正在启动')+label;
  // A cache lookup or a wait for the first packet is not measured progress.
  el('enginePercent').textContent=loading&&percent>0?percent+'%':'';
  el('engineProgress').hidden=!loading;
  if(loading&&!percent)el('engineProgress').removeAttribute('value');
  else el('engineProgress').value=percent;
  el('engineRetry').hidden=!failed;
}
function report(name,state,value=0){
  if(component===name&&stage===state&&value===percent)return;
  component=name;stage=state;percent=value;
  paintProgress();
}
function lang(){
  document.documentElement.lang=zh?'zh-CN':'en';
  for(const n of document.querySelectorAll('[data-en]'))n.textContent=text(n.dataset.en,n.dataset.zh);
  el('lang').textContent=text('中文','English');
  el('lang').setAttribute('aria-label',text('Switch to Chinese','切换至英文'));
  refresh();
  paintProgress();
}
lang();
el('lang').onclick=()=>{zh=!zh;lang()};
el('lock').onclick=()=>location.reload();
for(const type of ['dragover','drop'])window.addEventListener(type,event=>event.preventDefault());
el('unlock').onclick=()=>el('credential').click();
el('engineRetry').onclick=()=>retry();
const url=script=>URL.createObjectURL(new Blob([script],{type:'text/javascript'}));
const bytes=b64=>Uint8Array.fromBase64?Uint8Array.fromBase64(b64):Uint8Array.from(atob(b64),v=>v.charCodeAt(0));
// Keep the complete third-party notices available before sign-in, including offline.
const notices=el('notices');
if(globalThis.DecompressionStream)new Response(new Blob([bytes(notices.dataset.gzip)]).stream().pipeThrough(new DecompressionStream('gzip')))
  .text().then(value=>{notices.textContent=value;delete notices.dataset.gzip});
async function moduleFrom(code){
  const source=url(code);
  try{return await import(source)}finally{URL.revokeObjectURL(source)}
}
const enc=s=>new TextEncoder().encode(s);
const derive=(key,info)=>crypto.subtle.deriveKey({name:'HKDF',hash:'SHA-256',salt:enc('Auto Download pilot 1'),info:enc(info)},key,{name:'AES-GCM',length:256},false,['encrypt','decrypt']);
async function unseal(key,name,payload){
  const options={name:'AES-GCM',iv:payload.subarray(0,12)};
  if(name==='office'){
    options.additionalData=enc('office-tools-v1');
    name='engine';
  }
  const raw=await crypto.subtle.decrypt(options,
    key instanceof Map?key.get(name):await derive(key,'component-v1-'+name),payload.subarray(12));
  return new Response(new Blob([raw]).stream().pipeThrough(new DecompressionStream('gzip'))).json();
}
function componentBytes(name) {
  return onceReady(async()=>{
    if(!assets)return bytes(el(name+'Data').textContent);
    report(name,'loading');
    return loadAsset(location.href,name,assets[name],n=>report(name,'loading',n));
  });
}
const engineBytes=componentBytes('engine'),pdfBytes=componentBytes('pdf'),ocrBytes=componentBytes('ocr'),officeBytes=componentBytes('office');
function background(task){
  retry=()=>background(task);
  task().catch(()=>report(component,'error'));
}
const prefetch=async()=>{
  await engineBytes();
  report('engine','ready');
};
if(assets)background(prefetch);
else report('engine','ready');

function tools(sourceKey,makeEngine,screen){
  const office=onceReady(async()=>{
    const data=await officeBytes();
    report('office','starting');
    const wheels=await unseal(sourceKey,'office',data);
    report('office','ready');
    return wheels;
  });
  async function loadOffice(){
    try{return await office()}
    catch(error){
      // Retry downloads the static component only. Never replay a password
      // or an import, or capture either of them in a retry closure.
      report('office','error');
      retry=()=>background(office);
      throw error;
    }
  }
  const start=onceReady(async()=>{
    const data=await engineBytes();
    report('engine','starting');
    const {worker,resources,sources}=await unseal(sourceKey,'engine',data);
    const runtime=url(worker);
    try{
      const process=await makeEngine(runtime,resources,sources,screen,loadOffice);
      report('engine','ready');
      return process;
    }catch(error){URL.revokeObjectURL(runtime);throw error}
  });
  const ocr=onceReady(async()=>{
    const data=await ocrBytes();
    report('ocr','starting');
    const model=await unseal(sourceKey,'ocr',data);
    const {createOCR}=await moduleFrom(model.client);
    const recognize=await createOCR(model);
    report('ocr','ready');
    return recognize;
  });
  const pdf=onceReady(async()=>{
    const process=await start();
    const data=await pdfBytes();
    report('pdf','starting');
    const {render,worker}=await unseal(sourceKey,'pdf',data);
    const {inspect}=await moduleFrom(render);
    window.pdfWorkerURL=url(worker);
    report('pdf','ready');
    return {process,inspect};
  });
  // PDF and OCR follow explicit settings. Office password support is
  // requested separately only after an operator confirms a file prompt.
  async function prepare(useOCR){
    const {process,inspect}=await pdf();
    const recognize=useOCR?await ocr():null;
    return (...args)=>process(inspect,recognize,...args);
  }
  return {
    panel,
    warm:()=>background(start),
    async prepare(useOCR){
      try{return await prepare(useOCR)}
      catch(error){
        // Retain only the component task, never the selected EML files.
        report(component,'error');
        retry=()=>background(()=>prepare(useOCR));
        throw error;
      }
    }
  };
}

function accessMessage(reason){
  return reason==='connection'?text('Team seats need an online connection. Reconnect and unlock again.',
    '团队席位需要联网。请恢复网络后重新解锁。'):text('Access denied. Contact your supervisor.',
    '访问被拒绝，请联系主管。');
}
function lockSeat(reason){
  // Do not keep an active dialog or archive on screen during a slow reload.
  document.querySelectorAll('dialog[open]').forEach(dialog=>dialog.close());
  el('workspace').hidden=true;
  document.body.hidden=true;
  try{sessionStorage.setItem('ad-lock',reason)}catch{}
  location.reload();
}
try{
  const reason=sessionStorage.getItem('ad-lock');
  sessionStorage.removeItem('ad-lock');
  if(reason)el('loginStatus').textContent=accessMessage(reason);
}catch{}
el('credential').onchange=async event=>{
  const file=event.target.files[0];
  if(!file)return;
  event.target.value='';
  const button=el('unlock'),msg=el('loginStatus');
  button.disabled=true;
  msg.textContent=text('Opening the local workspace…','正在打开本地工作区…');
  let phase=0;
  try{
    if(!globalThis.crypto?.subtle||!globalThis.DecompressionStream||!globalThis.indexedDB||!navigator.locks){
      msg.textContent=text('Use a recent Chrome or Edge browser over HTTPS.','请使用新版 Chrome 或 Edge，通过 HTTPS 访问。');return;
    }
    if(file.size>2e6)throw Error();
    const keyData=await file.arrayBuffer(),profile=JSON.parse(new TextDecoder().decode(keyData));
    const key=await crypto.subtle.importKey('raw',keyData,'HKDF',false,['deriveKey','deriveBits']);
    const managed=profile.format==='Auto Download Scanner 2';
    if(managed&&(!assets||location.protocol!=='https:'))throw Object.assign(Error(),{code:'connection'});
    const seat=managed?await openSeat(key,profile.id,__TOTALS_ENDPOINT__):null;
    const componentKeys=seat?.keys||key;
    const app=await unseal(componentKeys,'app',bytes(el('sealed').textContent));
    phase=1;
    const {start,makeEngine}=await moduleFrom(app);
    const loader=tools(componentKeys,makeEngine,profile.screen);
    const access=seat?monitorSeat(seat,lockSeat):null;
    refresh=await start({sourceKey:key,key:await derive(key,'archive'),id:profile.secret.slice(0,20),
      screen:profile.screen,text,loader,access});
    el('sealed').remove();
    el('gate').hidden=true;
    el('workspace').hidden=el('lock').hidden=false;
    lang();
    loader.warm();
  }catch(error){
    msg.textContent=['connection','access'].includes(error.code)?accessMessage(error.code):error.message==='busy'?text('Close the other Scanner tab before unlocking.','请先关闭另一个扫描员标签页。'):phase?text('Cannot open the workspace. Reload in Chrome or Edge and allow browser storage.','工作区启动失败。请使用新版 Chrome 或 Edge，允许浏览器存储后刷新。'):
      text('Access file not recognized. Choose the original .scanner file.','访问文件不匹配。请使用原始 .scanner 文件。');
  }finally{button.disabled=false}
};
