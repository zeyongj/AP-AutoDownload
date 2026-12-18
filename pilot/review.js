// Keep references to recent files only while this tab is unlocked. Reattach
// older records by their byte digest. Never reconstruct evidence from a title.
import {revisit} from './ledger.js';
import {eligibleEmail,mailAccept} from './drop.js';

export function missingLabels(fields,t){
  const names={number:t('invoice number','票号'),vendor:t('supplier','供应商'),date:t('invoice date','开票日期'),
    currency:t('currency','币种'),buyer:t('buyer','购方')};
  return fields.map(k=>names[k]).join(t(', ','、'));
}

export function reviewDesk({vault,loader,access,text:t,messages,lock,done}){
  const sources=new Map();
  let active;
  function remember(id,file){
    sources.delete(id);
    sources.set(id,file);
    let size=0,count=0;
    for(const [key,f] of [...sources].reverse()){
      size+=f.size;
      if(++count>50||size>64*1024*1024)sources.delete(key);
    }
  }
  function open(row){
    if(active)return;
    lock(true);
    const dialog=document.createElement('dialog');
    dialog.className='reviewDesk';
    dialog.setAttribute('aria-labelledby','reviewTitle');
    document.body.append(dialog);
    const el=id=>dialog.querySelector('#'+id);
    dialog.innerHTML=`
      <div class="row reviewHead"><div><small>${t('Email review','邮件复核')}</small><h2 id="reviewTitle"></h2></div>
        <button id="dismiss">${t('Close','关闭')}</button></div>
      <div id="reviewPrompt">
        <p id="why"></p>
        <div id="attachZone"><h3>${t('Drop the original .eml or .msg here','请将原始 .eml 或 .msg 拖到这里')}</h3>
          <p>${t('Only the history entry was saved. Choose the exact original to view its pages without adding another email.','浏览器只保留了处理记录，请选择完全相同的原邮件来查看页面，不会增加邮件数。')}</p>
          <button class="primary" id="attach">${t('Choose original email','选择原邮件')}</button>
          <input id="original" type="file" accept="${mailAccept}" hidden></div>
      </div>
      <div id="reviewStatus" role="status"></div><div id="reviewPanel" hidden></div>`;
    el('reviewTitle').textContent=row.subject||t('Untitled email','无主题邮件');
    el('why').textContent=t(...(messages[row.reason]||messages.invalid));
    let running=false,finish,rendering=false;
    const status=s=>el('reviewStatus').textContent=s;
    const waiting=()=>!running&&!finish;
    function leave(result){
      if(dialog.open)dialog.close();
      dialog.remove();
      active=null;
      lock(false);
      done(row,result);
    }
    function cancel(){
      if(rendering)return;
      if(finish)finish(false);
      else if(waiting())leave('cancel');
    }
    dialog.oncancel=e=>{e.preventDefault();cancel()};
    el('dismiss').onclick=cancel;
    el('attach').onclick=()=>el('original').click();
    el('original').onchange=e=>{
      const files=Array.from(e.target.files);
      e.target.value='';
      if(files.length)receive(files);
    };
    async function display({offer,mail,pages,preview,reason}){
      running=false;
      el('reviewPrompt').hidden=true;
      el('dismiss').disabled=false;
      const panel=el('reviewPanel');
      panel.hidden=false;
      dialog.classList.add('opened');
      panel.innerHTML=`
        <div class="originalPane">
          <div class="row reviewNav"><button id="prevPage" aria-label="${t('Previous page','上一页')}">‹</button>
            <b id="position"></b><button id="nextPage" aria-label="${t('Next page','下一页')}">›</button>
            <div class="spacer"></div><button id="zoom">${t('Zoom in','放大')}</button></div>
          <div id="paper"><canvas id="pageCanvas" role="img"></canvas></div>
          <small id="sourceName"></small>
        </div>
        <div class="reviewInfo">
          <div id="reviewAlert"></div>
          <div id="facts"><small>${t('Invoice number','发票号码')}</small><strong id="invoiceNo"></strong>
            <small>${t('Detected total','识别合计')}</small><strong id="invoiceTotal"></strong></div>
          <details id="letterCopy"><summary>${t('View email','查看邮件正文')}</summary><pre></pre></details>
          <div id="decision">
            <p>${t('The invoice comes first, followed by any supporting pages and the email.','发票在前，随后是相关附页和邮件正文。')}</p>
            <label><input id="verified" type="checkbox" disabled><span>${t('I checked every page, the invoice number, supplier, buyer, date, amount and currency against the original.','我已逐页对照原件，核实票号、供应商、购方、日期、金额和币种。')}</span></label>
            <button class="primary" id="createPDF" disabled>${t('Create PDF','生成 PDF')}</button>
            <small>${t('For filing only. This does not approve payment.','仅供归档，不代表批准付款。')}</small>
          </div>
        </div>`;
      const body=Object.entries(mail.headers).filter(([,v])=>v).map(([k,v])=>k+': '+v).join('\n');
      el('letterCopy').querySelector('pre').textContent=body+'\n\n'+(mail.body||t('[No message body]','[无正文]'));
      const check=el('verified'),create=el('createPDF'),canvas=el('pageCanvas');
      el('facts').hidden=el('decision').hidden=!offer;
      if(offer){
        el('invoiceNo').textContent=offer.number;
        el('invoiceTotal').textContent=(offer.currency?offer.currency+' ':'')+offer.amount;
        el('reviewAlert').textContent=t('Check against the original — ','请对照原件核实以下字段　')+missingLabels(offer.missing,t)+t('.','。');
      }else{
        el('reviewAlert').textContent=t(...(messages[reason]||messages.invalid))+' '+
          t('This case cannot be filed here. Keep the original and refer it for separate review.','此项不能在外网出件。请保留原件并转交主管另行复核。');
      }
      const order=offer?.candidate.ids||pages.map(p=>p.id);
      const viewed=new Set();
      let index=0,failed=false;
      function controls(){
        el('prevPage').disabled=rendering||index===0;
        el('nextPage').disabled=rendering||index>=order.length-1;
        el('dismiss').disabled=rendering;
        check.disabled=!offer||failed||rendering||viewed.size!==order.length;
        create.disabled=check.disabled||!check.checked;
      }
      async function showPage(at){
        if(rendering||at<0||at>=order.length)return;
        index=at;rendering=true;controls();canvas.width=0;
        const page=pages[order[index]-1];
        el('position').textContent=t('Page ','第 ')+(index+1)+' / '+order.length+t('',' 页');
        el('sourceName').textContent=page.file+' · '+t('Page ','第 ')+page.page+t('',' 页');
        canvas.setAttribute('aria-label',el('sourceName').textContent);
        el('paper').scrollTo(0,0);
        try{await preview(page.id,canvas);viewed.add(page.id)}
        catch{failed=true;status(t('Preview failed. Keep the original and check the attachment.','预览失败，请保留原件并检查附件。'))}
        finally{rendering=false;controls()}
      }
      el('prevPage').onclick=()=>showPage(index-1);
      el('nextPage').onclick=()=>showPage(index+1);
      el('zoom').onclick=()=>{
        el('zoom').textContent=canvas.classList.toggle('zoomed')?t('Fit page','适合页面'):t('Zoom in','放大');
      };
      check.onchange=controls;
      status('');
      const choice=new Promise(resolve=>{
        finish=ok=>{
          if(rendering||!finish||(ok&&create.disabled))return;
          finish=null;running=true;
          canvas.width=0;
          panel.hidden=true;
          el('dismiss').disabled=true;
          status(t('Finishing…','正在完成…'));
          resolve(ok);
        };
        create.onclick=async()=>{
          if(access&&!await access.check())return;
          finish?.(true);
        };
      });
      if(order.length)await showPage(0);
      else{el('paper').parentElement.hidden=true;el('letterCopy').open=true}
      return choice;
    }
    async function receive(files,warning){
      if(!waiting())return;
      const file=files[0];
      if(warning||files.length!==1||!eligibleEmail(file)){
        status(t('Choose one matching .eml or .msg file, up to 32 MiB.','请选择一封匹配的 .eml 或 .msg 邮件，最大 32 MiB。'));return;
      }
      running=true;
      el('attachZone').hidden=true;
      el('dismiss').disabled=true;
      status(t('Opening the original on this device…','正在本机打开原件…'));
      try{
        if(access&&!await access.check())return;
        const run=await loader.prepare(!!row.ocrAttempt);
        const result=await revisit(file,row,vault,run,async context=>{
          remember(row.id,file);
          return display(context);
        });
        if(result==='ready'||result==='cancel'){
          if(result==='ready')sources.delete(row.id);
          leave(result);return;
        }
        status(result==='mismatch'?t('That file does not match this record. Choose the original email file.','这封邮件与记录不匹配，请选择原始邮件文件。'):
          t('The record changed. Close and reopen Review.','记录已变化，请关闭后重新复核。'));
      }catch{
        sources.delete(row.id);
        status(t('Review could not finish. Check the original file and local storage, then retry. Nothing was filed.','复核未能完成。请检查原件和本机存储后重试，未生成归档。'));
      }
      running=false;
      dialog.classList.remove('opened');
      el('reviewPanel').hidden=true;
      el('reviewPrompt').hidden=el('attachZone').hidden=el('dismiss').disabled=false;
    }
    active={receive,waiting,status};
    dialog.showModal();
    if(sources.has(row.id))receive([sources.get(row.id)]);
  }
  return {remember,open,get active(){return active},
    source:id=>sources.get(id),forget:id=>sources.delete(id)};
}
