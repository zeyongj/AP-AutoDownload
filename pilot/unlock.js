'use strict';
const el=id=>document.getElementById(id);
let zh=false, refresh=()=>{};
function lang(){
  document.documentElement.lang=zh?'zh-CN':'en';
  for(const n of document.querySelectorAll('[data-en]')) n.textContent=zh?n.dataset.zh:n.dataset.en;
  el('lang').textContent=zh?'English':'中文';
  el('lang').setAttribute('aria-label',zh?'切换至英文':'Switch to Chinese');
  refresh();
}
lang();
el('lang').onclick=()=>{zh=!zh;lang()};
el('lock').onclick=()=>location.reload();
for(const type of ['dragover','drop'])window.addEventListener(type,event=>event.preventDefault());
el('unlock').onclick=()=>el('credential').click();
const text=(en,cn)=>zh?cn:en;
const url=script=>URL.createObjectURL(new Blob([script],{type:'text/javascript'}));
const bytes=b64=>Uint8Array.fromBase64?Uint8Array.fromBase64(b64):Uint8Array.from(atob(b64),v=>v.charCodeAt(0));
el('credential').onchange=async event=>{
  const file=event.target.files[0];
  if(!file)return;
  event.target.value='';
  const button=el('unlock'),msg=el('loginStatus');
  button.disabled=true;
  msg.textContent=text('Opening the local workspace…','正在打开本地工作区…');
  let phase=0;
  try{
    if(!globalThis.crypto?.subtle||!globalThis.DecompressionStream||!globalThis.indexedDB||!navigator.locks) {
      msg.textContent=text('Use a recent Chrome or Edge browser over HTTPS.','请使用新版 Chrome 或 Edge，通过 HTTPS 访问。');return
    }
    if(file.size>2e6)throw Error();
    const keyData=await file.arrayBuffer(),profile=JSON.parse(new TextDecoder().decode(keyData));
    const key=await crypto.subtle.importKey('raw',keyData,'HKDF',false,['deriveKey','deriveBits']);
    const enc=s=>new TextEncoder().encode(s);
    const derive=info=>crypto.subtle.deriveKey({name:'HKDF',hash:'SHA-256',salt:enc('Auto Download pilot 1'),info:enc(info)},key,{name:'AES-GCM',length:256},false,['encrypt','decrypt']);
    const payload=bytes(el('sealed').textContent.trim());
    const raw=await crypto.subtle.decrypt({name:'AES-GCM',iv:payload.subarray(0,12)},await derive('bundle'),payload.subarray(12));
    phase=1;
    const bundle=await new Response(new Blob([raw]).stream().pipeThrough(new DecompressionStream('gzip'))).json();
    const code=url(bundle.app);
    window.pdfWorkerURL=url(bundle.pdf);
    const {start}=await import(code);
    URL.revokeObjectURL(code);
    const workspace=await start({sourceKey:key,key:await derive('archive'),id:profile.secret.slice(0,20),screen:profile.screen,
      runtime:url(bundle.worker),resources:bundle.resources,sources:bundle.sources,text});
    el('sealed').remove();
    refresh=workspace;
    el('gate').hidden=true;
    el('workspace').hidden=el('lock').hidden=false;
    lang();
  }catch(error){
    msg.textContent=error.message==='busy'?text('Close the other Scanner tab before unlocking.','请先关闭另一个扫描员标签页。'):phase?text('Cannot open the workspace. Reload in Chrome or Edge and allow browser storage.','工作区启动失败。请使用新版 Chrome 或 Edge，允许浏览器存储后刷新。'):
      text('Access file not recognized. Choose the original .scanner file.','访问文件不匹配。请使用原始 .scanner 文件。');
  }finally{button.disabled=false}
};
