import {passwordPrompt,passwordSession} from './passwords.js';
import {copies,hold,zipCopies} from './copies.js';
import {needsCopy} from './ledger.js';
import {mailAccept} from './drop.js';

export function copyTools({id,vault,desk,loader,access,saveAs,t,messages,say,lock,isBusy,refresh,icon}){
  const $=id=>document.getElementById(id);
  const preference='ad-global-express-v1-'+id;
  const cache=copies(vault),errors=new Map();
  let enabled=false;
  try{enabled=localStorage.getItem(preference)==='yes'}catch{}
  const canUse=row=>needsCopy(row)&&!hold(row);
  const available=row=>cache.get(row)||desk.source(row.id);
  const reason=code=>t(...(messages[code]||messages.invalid));
  const allowed=async()=>!access||await access.check();

  const passwords=passwordSession(async challenge=>{
    if(!await allowed())return null;
    const answer=await passwordPrompt(t,challenge);
    return answer&&await allowed()?answer:null;
  });
  function forget(){
    passwords.clear();cache.clear();errors.clear();
  }
  window.addEventListener('pagehide',forget);
  function reset(){
    enabled=false;
    forget();
    try{localStorage.removeItem(preference)}catch{}
  }
  function bind(){
    const toggle=$('globalExpress');
    toggle.checked=enabled;
    $('forgetAttachments').onclick=()=>{
      if(isBusy())return;
      forget();refresh();
      say(t('Attachment passwords and temporary review copies cleared.','已清除附件密码和临时核对副本。'));
    };
    toggle.onchange=()=>{
      if(isBusy())return;
      enabled=toggle.checked;
      if(!enabled)forget();
      try{if(enabled)localStorage.setItem(preference,'yes');else localStorage.removeItem(preference)}
      catch{say(t('The switch applies to this session only.','开关仅对本次会话生效。'),true)}
      refresh();
    };
  }
  async function prepare(row,file,run){
    if(!enabled||!canUse(row))return false;
    try{
      await cache.make(row,file,(...args)=>passwords.use(ask=>run(...args,ask)));
      errors.delete(row.id);
      return true;
    }catch(e){
      const code=e.code||(e.name==='NotReadableError'||e.name==='NotFoundError'?'original':'invalid');
      errors.set(row.id,code);
      if(code==='mismatch'||code==='original')desk.forget(row.id);
      return false;
    }
  }
  function choose(rows,single){
    const input=document.createElement('input');
    input.type='file';input.accept=mailAccept;input.multiple=!single;
    input.onchange=()=>{if(input.files.length)download(rows,single,[...input.files])};
    input.click();
  }
  async function download(rows,single,files){
    if(!enabled||isBusy())return;
    if(files?.length>50){say(t('Choose up to 50 originals.','每次最多选择 50 封原邮件。'),true);return}
    lock(true);
    const progress=$('progress');
    progress.value=0;
    try{
      if(!await allowed())return;
      say(t('Matching original emails on this device…','正在本机匹配原邮件…'));
      const matches=files?await cache.match(files,rows,desk.remember):null;
      const targets=matches?[...matches.keys()]:rows;
      const ignored=files?files.length-matches.size:0;
      if(!targets.length){say(reason('mismatch'),true);return}
      let run;
      const built=[];
      let bytes=0,skipped=0;
      for(const [i,row] of targets.entries()){
        if(!await allowed())return;
        say(t('Preparing review copies · ','正在生成核对副本 · ')+(i+1)+' / '+targets.length);
        progress.value=i/targets.length;
        if(!cache.get(row)){
          run??=await loader.prepare(false);
          await prepare(row,matches?.get(row)||desk.source(row.id),run);
        }
        const copy=cache.get(row);
        if(!copy){skipped++;continue}
        if(bytes+copy.bytes.length>128*1024**2){
          say(t('The ZIP exceeds 128 MiB. Narrow your search or select fewer originals.','压缩包超过 128 MiB。请缩小搜索范围或减少原件数量。'),true);
          return;
        }
        bytes+=copy.bytes.length;
        built.push(copy);
      }
      if(!built.length){
        say(single?reason(errors.get(targets[0].id)):t('No complete copies. See the reason beside each email.','没有可完整生成的副本。请查看每封邮件旁的原因。'),true);
        return;
      }
      const blob=single?new Blob([built[0].bytes],{type:'application/pdf'}):zipCopies(built);
      if(!await allowed()||!targets.every(row=>vault.rows.includes(row)&&canUse(row)))return;
      saveAs(blob,single?built[0].name:'Express-review-'+new Date().toISOString().slice(0,10)+'.zip');
      say(t('Review copies requested · ','已请求下载核对副本 · ')+built.length+
        (skipped?t(' · Skipped ',' · 跳过 ')+skipped:'')+
        (ignored?t(' · Unmatched or repeated originals ',' · 未匹配或重复的原件 ')+ignored:'')+
        t(' · Reviews stay open.',' · 复核状态保留。'),!!skipped||!!ignored);
    }catch{say(t('Could not finish the download. Check the originals and retry a smaller batch.','未能完成下载，请核对原件并缩小批次后重试。'),true)}
    finally{lock(false);$('notice').scrollIntoView({block:'nearest'})}
  }
  function action(row,letter,buttons){
    if(!enabled||!canUse(row))return;
    const button=document.createElement('button');
    button.className='primary copyAction';button.disabled=isBusy();
    const ready=!!cache.get(row),local=!!available(row);
    button.innerHTML=icon('download')+(ready?t('Download copy','下载核对副本'):
      local?t('Create review PDF','生成核对 PDF'):t('Choose original','选择原邮件'));
    if(ready)button.title=cache.get(row).name;
    button.onclick=()=>local?download([row],true):choose([row],true);
    buttons.append(button);
    if(errors.has(row.id)||ready){
      const note=document.createElement('p');
      note.className=ready?'copyReady':'copyError';
      note.textContent=ready?t('Review copy ready · Not for payment','核对副本已就绪 · 禁止付款')+' · '+row.hash.slice(0,16):
        t('Copy skipped · ','已跳过副本 · ')+reason(errors.get(row.id));
      letter.append(note);
    }
  }
  function toolbar(visible){
    $('forgetAttachments').hidden=!enabled||!passwords.size;
    $('forgetAttachments').disabled=isBusy();
    const bar=$('copyBar');
    const pending=visible.filter(needsCopy);
    bar.hidden=!enabled||!pending.length;
    if(bar.hidden)return;
    const rows=pending.filter(canUse);
    const local=rows.filter(available);
    const missing=rows.length-local.length,held=pending.length-rows.length;
    const batch=local.slice(0,50);
    $('copyCount').textContent=t('Review copies','核对副本')+' · '+t('Available here ','本机可用 ')+local.length+
      (missing?t(' · Need original ',' · 需原件 ')+missing:'')+(held?t(' · Restricted ',' · 受限 ')+held:'');
    $('copyHint').textContent=missing?
      t('Choose up to 50 original emails together. Only exact matches in these results enter the ZIP.','可一次选择最多 50 封原邮件。只打包与搜索结果完全匹配的原件。'):
      t('One PDF per email in the current results. Review status and totals stay unchanged.','当前结果每封邮件一份 PDF，复核状态及统计不变。');
    const pick=$('pickCopies'),zip=$('zipCopies');
    pick.hidden=!missing&&local.length<=50;
    pick.disabled=zip.disabled=isBusy();
    pick.onclick=()=>choose(rows,false);
    zip.hidden=!local.length;
    zip.textContent=(local.length>50?t('Download first 50 · ZIP','下载前 50 封 · ZIP'):t('Download ZIP','下载 ZIP')+' ('+batch.length+')');
    zip.onclick=()=>download(batch,false);
  }
  return {get enabled(){return enabled},bind,prepare,action,toolbar,reset};
}
