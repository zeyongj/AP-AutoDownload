import {installDrop,eligibleEmail,mailAccept} from './drop.js';
import {copyTools} from './copy-tools.js';
import {reviewDesk,missingLabels} from './review.js';
import {createPublisher,sharingAvailable} from './live.js';
export {makeEngine} from './engine.js';
import {compactCopy,openVault,ingest,stats,csv,canExpressInvoice} from './ledger.js';

const $=id=>document.getElementById(id);
const esc=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const glyphs={
  mail:'M3 5h18v14H3z M3 6l9 7 9-7',
  file:'M5 3h9l5 5v13H5z M14 3v6h5M9 13h6m-6 4h5',
  download:'M12 3v12m-4-4 4 4 4-4M4 15v5h16v-5',
  upload:'M12 16V4m-4 4 4-4 4 4M4 15v5h16v-5',
  review:'M12 8v5m0 3v.3 M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0',
  globe:'M2 12a10 10 0 1 0 20 0a10 10 0 1 0-20 0ZM2 12h20M12 2C6.5 7 6.5 17 12 22C17.5 17 17.5 7 12 2Z',
  bolt:'M13 2 4 14h7l-1 8 10-13h-8z'
};
const icon=name=>'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="'+glyphs[name]+'"/></svg>';
const labels={
  PETTY_CASH:['Petty Cash','零用金'], EMPLOYEE_REIMBURSEMENT:['Employee Reimbursement','员工报销'],
  CHEQUE_REQUEST:['Cheque Request','支票申请'], INVOICE:['Invoice','发票'], RECEIPT:['Receipt','收据'],
  QUOTE:['Quote','报价'], 'SERVICE ORDER':['Service order','工单'], STATEMENT:['Statement','对账单'],
  INQUIRY:['Payment inquiry','付款查询'], VOICE:['Voice','语音'], UNKNOWN:['Unknown','未识别'],
  FLYER:['Flyer','宣传单'], NOTICE:['Notice','通知'], CREDIT:['Credit note','贷项通知单']
};
const messages={
  mismatch:['No original matched these results. Choose the exact .eml or .msg file.','没有匹配当前记录的原件。请选择完全相同的 .eml 或 .msg 文件。'],
  original:['The original is unavailable. Choose the original file again.','无法读取原邮件，请重新选择原文件。'],
  password:['Protected attachment. Use Global Express mode with the authorized opening password.','附件受保护。请开启全局极速模式，使用获授权的文件打开密码。'],
  passwordSkipped:['Attachment skipped. Retry with the authorized password.','已跳过受保护附件。可使用获授权的密码重试。'],
  passwordIncorrect:['Incorrect attachment password. Retry with the correct password.','附件打开密码不正确，请使用正确密码重试。'],
  interactivePDF:['This PDF includes a form or embedded files. Request all pages and supporting files separately.','PDF 包含表单或内嵌文件。请索取完整的静态页面和单独的支持文件。'],
  restrictedPDF:['The PDF permissions do not allow a review copy. Request a copy approved for export.','此 PDF 的权限不允许导出核对副本。请索取获准导出的文件。'],
  invalid:['Invalid or incomplete email or PDF.','邮件或 PDF 不完整，无法处理。'],
  thread:['An email is attached. Turn on Express merge and choose Express PDF to include both messages with one invoice.','附有邮件往来。开启极速合并，点击极速出件，即可将两封邮件与一份发票合并。'],
  officeTools:['Office password tools unavailable. Reconnect and choose Create review PDF again.','Office 密码组件暂不可用。请恢复连接后再次点击「生成核对副本」。'],
  office:['Word or Excel could not be converted completely. Check for protected files, missing formula results or unsupported content.','Word 或 Excel 未能完整转换，请检查文件保护、缺失的公式结果或不支持的内容。'],
  layout:['The HTML email could not be printed completely. Check the original before filing.','HTML 邮件未能完整排版，请核对原信后再归档。'],
  conflict:['Financial details conflict across the subject, email versions or attachments. Check the original.','邮件主题、正文版本或附件中的财务信息不一致，请核对原信。'],
  referenceConflict:['The subject and the attached invoice have different invoice numbers. Open Review to compare them.','邮件主题与发票附件中的票号不一致。请点击「复核」进行比对。'],
  packet:['Check the invoice, estimate and attached email together. Open Review for a copy.','请一并核对发票、估价单及附带邮件。点击「复核」可下载核对副本。'],
  unsupported:['Unsupported attachment. Open Review with the original email to check for newly supported documents.','存在不支持的附件。请打开「复核」并选择原邮件，检查新版能否读取。'],
  missing:['Incomplete evidence or no PDF.','缺少凭证或没有 PDF 附件。'],
  bank:['Payment detail change detected. Refer to a supervisor.','检测到收款资料变更，请联系主管。'],
  payroll:['Payroll hold. Refer to a supervisor.','薪资暂缓。请联系主管。'],
  scan:['Compare the scanned pages with the originals.','请将扫描页与原件核对。'],
  OCR:['Text recognition failed. Check the original and retry.','文字识别失败，请检查原件并重试。'],
  claim:['Receipt checks incomplete or failed.','收据核对未完成或存在差异。'],
  invoice:['Check the invoice and its supporting pages.','请核对发票及附页。'],
  ambiguous:['Document type or pages unclear.','文种或附件归属不明确。'],
  revision:['Evidence changed under the same reference. Check the first copy.','同一编号出现不同凭证，请复核原件。'],
  linked:['An existing package contains this evidence.','这些凭证已有归档。'],
  engine:['Local processing could not start. Reload the page.','处理组件启动失败，请刷新页面。'],
  LIMIT:['File, image or page limit exceeded.','文件、图像或页数超限。'],
  IMAGE:['Unreadable or unsupported image.','图像无法读取或格式不支持。'],
  PDF:['Could not read the whole PDF. Check for damage or encryption.','PDF 无法完整读取，请检查损坏或加密情况。'],
  INCOMPLETE:['One or more pages could not be rendered.','部分页面无法完整显示。'],
  TIMEOUT:['Processing timed out. Retry in the local app.','处理超时，请使用本机版重试。']
};
function saveAs(blob,name){
  const link=document.createElement('a');
  const url=URL.createObjectURL(blob);
  link.href=url;link.download=name;
  document.body.append(link);link.click();link.remove();
  setTimeout(()=>URL.revokeObjectURL(url),60000);
}
function acquire(name){
  return new Promise((resolve,reject)=>{
    navigator.locks.request(name,{ifAvailable:true},lock=>{
      if(!lock){reject(new Error('busy'));return}
      resolve();
      return new Promise(()=>{}); // One tab owns the archive until the page is closed.
    }).catch(reject);
  });
}

export async function start({sourceKey,key,id,loader,screen,text:t,access}){
  await acquire('scanner-'+id);
  const vault=await openVault(key,id);
  const rows=vault.rows;
  let busy=false,express=false,useOCR=false,filter='all',limit=25,query='',status='',warning=false;
  let removeDrop;
  const desk=reviewDesk({vault,loader,access,text:t,messages,saveAs,lock:setBusy,done:(row,result)=>{
    if(result==='ready'){
      filter='all';query='';limit=Math.max(25,rows.findIndex(m=>m.id===row.id)+1);
      $('filter').value=filter;$('search').value=query;
      drawRows();
      say(t('PDF created. Choose Download PDF in Email history.','已生成 PDF，请在邮件记录中点击下载 PDF。'));
    }
    const entry=$('rows').querySelector('[data-entry="'+row.id+'"]');
    entry?.querySelector(result==='ready'?'.download':'.reviewAction')?.focus();
  }});
  const live=sharingAvailable();
  const preference='ad-live-v1-'+id;
  let sharing=false, syncState='off', changedAt=null;
  if(access)sharing=true;
  else if(live)try{sharing=localStorage.getItem(preference)==='yes'}catch{}
  function paintSharing(){
    if(!live||!$('sharing'))return;
    $('share').checked=sharing;
    const copy={
      off:t('Off · Only this browser keeps your totals.','已关闭 · 统计仅在本浏览器保存。'),
      pending:t('Waiting to send the latest totals…','等待发送最新汇总…'),
      sending:t('Sending totals…','正在发送统计…'),
      waiting:t('Ready · Waiting for the first email.','已就绪 · 等待首封邮件。'),
      shared:t('Shared · Last change ','已共享 · 最后变化时间 ')+
        (changedAt?new Date(changedAt).toLocaleString(document.documentElement.lang):''),
      offline:t('Offline · Your work is saved locally. Totals will retry automatically.','连接中断 · 记录已保存在本机，将自动重试。'),
      conflict:t('Earlier totals are higher. Use the original browser profile. No totals were replaced.','原统计数较大，请使用原浏览器配置。未覆盖原统计。'),
      denied:t('Sharing failed. Check your access with the pilot owner.','共享失败，请向负责人核对访问权限。')
    };
    $('shareStatus').textContent=copy[syncState];
    $('shareStatus').dataset.state=syncState;
    $('retry').hidden=!['offline','denied','conflict'].includes(syncState);
  }
  const publisher=createPublisher(sourceKey,(state,at)=>{
    if(access&&state==='denied')return access.deny();
    syncState=state;changedAt=at;paintSharing();
  });
  function setSharing(value){
    sharing=value;
    try{if(value)localStorage.setItem(preference,'yes');else localStorage.removeItem(preference)}catch{}
    if(sharing)publisher.start(stats(rows));else publisher.stop();
    paintSharing();
  }
  window.addEventListener('pagehide',()=>publisher.stop());
  let lastTouch=Date.now();
  for(const event of ['keydown','pointerdown','drop'])document.addEventListener(event,()=>lastTouch=Date.now());
  setInterval(()=>{if((!busy||desk.active||$('attachmentPrompt'))&&Date.now()-lastTouch>20*60*1000)location.reload()},30000);
  window.addEventListener('pageshow',event=>{if(event.persisted)location.reload()});
  const pill=(text,tone='')=>'<span class="tag '+tone+'">'+esc(text)+'</span>';
  const say=(message,bad=false)=>{
    status=message;warning=bad;
    $('notice').className=bad?'alert':'ok';
    $('notice').textContent=message;
    $('notice').hidden=!message;
  };
  const copies=copyTools({id,vault,desk,loader,access,saveAs,t,messages,say,lock:setBusy,isBusy:()=>busy,refresh:drawRows,icon});
  function revealNotice(){
    const notice=$('notice');
    if(!notice.hidden)notice.scrollIntoView({block:'center'});
  }
  function drawStats(){
    const s=stats(rows);
    if(sharing) publisher.update(s);
    const card=(symbol,n,title,sub)=>'<div class="card metric"><div>'+icon(symbol)+' '+title+'</div><strong>'+n.toLocaleString(document.documentElement.lang)+'</strong><small>'+sub+'</small></div>';
    $('metrics').innerHTML=
      card('mail',s.unique_emails,t('Emails','已导入邮件'),t('Duplicates skipped','重复跳过')+' · '+s.duplicates_skipped)+
      card('file',s.pdfs_created,t('PDFs created','已生成 PDF'),t('Pages','页数')+' · '+s.pages)+
      card('bolt',s.express_unverified,t('Express PDFs','极速 PDF'),t('Included in PDFs created','已计入 PDF 总数'))+
      card('review',s.needs_review+s.processing_errors+s.prior_review_open,t('Needs attention','待处理'),t('Payroll holds','薪资暂缓')+' · '+s.payroll_holds)+
      card('download',s.downloads_requested,t('Downloads','下载请求'),t('Requests initiated','按发起次数统计'));
  }
  function descriptor(m){
    if(m.files.some(f=>f.mode==='express'))return pill('EXPRESS MODE','amber');
    switch(m.status){
      case 'ready':return pill(m.reviewedAt?t('Manually filed','人工归档'):t('PDF ready','已生成 PDF'),'green');
      case 'review':return pill(t('Needs review','待复核'),'amber');
      case 'linked':return pill(t('Already filed','已关联'));
      case 'classified':return pill(t('Classified','已分类'));
      default:return pill(t('Error','处理失败'),'red');
    }
  }
  function drawRows(){
    const visible=rows.filter(m=>
      (filter==='all'||filter==='pdf'&&m.files.length||filter==='express'&&m.files.some(f=>f.mode==='express')||
       filter==='review'&&(m.priorReview||['review','error'].includes(m.status))) &&
      [m.subject,...m.labels,...m.files.map(f=>f.name),...(m.ocrPages||[]).map(p=>p.text)].join(' ').toLowerCase().includes(query.toLowerCase().trim()));
    copies.toolbar(visible);
    $('count').textContent=visible.length;
    $('more').hidden=visible.length<=limit;
    const list=$('rows');list.replaceChildren();
    if(!visible.length){
      list.innerHTML='<div class="empty">'+icon('mail')+t('No matching emails yet.','还没有符合条件的邮件。')+'</div>';
    }
    for(const m of visible.slice(0,limit)){
      const row=document.createElement('article');
      row.dataset.entry=m.id;
      const checks=m.checks?Object.entries(m.checks).map(([name,v])=>
        pill(({included:t('Receipts','齐全'),amounts:t('Amounts','逐笔'),total:t('Total','合计')})[name]+' · '+
          (v==='pass'?t('Pass','通过'):v==='fail'?t('Mismatch','不符'):t('Review','待核')),v==='pass'?'green':'amber')).join(''):'';
      const scan=m.reason==='scan'&&m.labels.includes('UNKNOWN')&&canExpressInvoice(m);
      const retry=scan||(express&&canExpressInvoice(m));
      const original=retry&&desk.source(m.id);
      const reason=scan?t('One invoice with photos? Express PDF skips verification. Use the original email.', '一张发票附现场照片？可用原邮件极速出件，跳过核验。'):retry?(original?t('Use the original from this session to make an unverified copy.','可用本次导入的原件直接生成未核验副本。'):
        t('Choose the original email or drop it again to merge without review.','选择或重新拖入同一封原邮件，无需复核即可合并。')):
        (m.priorReview?t('Earlier review still open. ','原复核项仍待处理。'):'')+
        (m.reason==='invoice'&&m.missing?.length?t('Please verify ','请核实')+missingLabels(m.missing,t):
          m.reason==='password'&&copies.enabled?t('Protected attachment','受保护附件'):
          m.reason?t(...(messages[m.reason]||messages.invalid)):'');
      const date=new Date(m.at).toLocaleString(document.documentElement.lang.startsWith('zh')?'zh-CN':'en-CA',{dateStyle:'medium',timeStyle:'short'});
      row.innerHTML='<div class="letter"><h3>'+esc(m.subject||t('Untitled email','无主题邮件'))+'</h3><small>'+
        esc(m.labels.map(l=>labels[l]?t(...labels[l]):l).join(' · '))+' &nbsp; '+esc(date)+'</small>'+
        (reason?'<p>'+esc(reason)+'</p>':'')+(checks?'<div class="checks">'+checks+'</div>':'')+'</div><div>'+descriptor(m)+'</div>';
      if(m.ocrPages?.length){
        const detail=document.createElement('details');detail.className='ocrResult';
        const title=document.createElement('summary');
        title.textContent=t('OCR text · Check against original','OCR 文字 · 请核对原件');
        detail.append(title);
        for(const page of m.ocrPages){
          const heading=document.createElement('b'),excerpt=document.createElement('pre');
          heading.textContent=t('Page ','第 ')+page.page+t(' · Confidence ',' 页 · 识别置信度 ')+Math.round(page.confidence)+'%'+
            (page.uncertain?t(' · Uncertain',' · 存疑'):'');
          excerpt.textContent=page.text||t('No readable text.','未识别出可读文字。');
          detail.append(heading,excerpt);
        }
        const foot=document.createElement('small');
        foot.textContent=t('Local excerpts, up to 2,400 characters per page.','仅本机显示，每页最多 2,400 字。')+
          (m.ocrSkipped?t(' OCR skipped ',' 未识别 ')+m.ocrSkipped+t(' further pages.',' 页。'):'');
        detail.append(foot);
        row.querySelector('.letter').append(detail);
      }
      const actions=document.createElement('div');actions.className='actions';
      copies.action(m,row.querySelector('.letter'),actions);
      if(retry){
        const quick=document.createElement('button');
        quick.className=actions.childElementCount?'expressAction':'primary expressAction';
        quick.disabled=busy;
        quick.innerHTML=icon('bolt')+t('Express PDF','极速出件');
        quick.onclick=()=>{
          if(busy||(!express&&!scan))return;
          if(original){ingestBatch([original],'',m);return}
          const input=document.createElement('input');
          input.type='file';input.accept=mailAccept;
          input.onchange=()=>{
            if(input.files.length&&(express||scan)&&!busy)ingestBatch([input.files[0]],'',m);
          };
          input.click();
        };
        actions.append(quick);
      }
      if((copies.enabled||!retry||!express)&&(m.status==='review'||m.priorReview||m.status==='error')){
        const review=document.createElement('button');
        review.className=retry||actions.childElementCount?'reviewAction':'primary reviewAction';
        review.disabled=busy;
        review.innerHTML=icon('review')+t('Review','复核');
        review.onclick=()=>desk.open(m);
        actions.append(review);
      }
      for(const file of m.files){
        const btn=document.createElement('button');
        btn.disabled=busy;btn.className='download'+(file.mode==='express'&&!m.priorReview?' primary':'');
        btn.title=file.name;
        btn.innerHTML=icon('download')+'<span>'+t('Download','下载')+' '+(m.files.length>1?esc(file.name.replace(/^(?:AP|EXPRESS_UNVERIFIED|EXPRESS_MODE)_/,'').split('_').slice(0,-2).join(' ')):'PDF')+'</span>';
        btn.onclick=async()=>{
          if(busy)return;
          setBusy(true);
          try{
            if(access&&!await access.check())return;
            const content=await vault.readFile(file);
            saveAs(new Blob([content],{type:'application/pdf'}),file.name);
            await vault.noteDownload(m,file);
            say(t('Download requested. Check your browser downloads.','已发起下载。请查看浏览器下载记录。'));
          }catch{say(t('Could not read the archive or update the count. Check browser storage.','无法读取归档或更新计数，请检查浏览器存储。'),true)}
          finally{setBusy(false)}
        };
        if(file.mode==='express'&&!file.compact&&m.status==='ready'&&!m.priorReview){
          const compact=document.createElement('button');
          compact.disabled=busy;compact.className='compactCopy';
          compact.title=t('Choose the original email to download with the new layout.','选择原始邮件，按新版式下载。');
          compact.textContent=t('Compact PDF','紧凑版 PDF')+(m.files.length>1?' '+(m.files.indexOf(file)+1):'');
          compact.onclick=()=>{
            if(busy)return;
            const input=document.createElement('input');
            input.type='file';input.accept=mailAccept;
            input.onchange=async()=>{
              if(busy||!input.files.length)return;
              setBusy(true);
              try{
                if(access&&!await access.check())return;
                const source=input.files[0];
                const copy=eligibleEmail(source)&&await compactCopy(source,m,file,vault,await loader.prepare(false));
                if(!copy)return say(t('Use the exact original email. A different file or a new hold prevents this download.',
                  '请选择完全相同的原邮件。文件不符或新发现的暂缓事项会阻止下载。'),true);
                saveAs(new Blob([copy.bytes],{type:'application/pdf'}),copy.name);
                await vault.noteDownload(m,file);
                say(t('Compact PDF requested. The original archive is unchanged.','已发起紧凑版下载，原归档保留。'));
              }catch{say(t('Could not finish the compact download. Check the original and browser storage.','未能完成紧凑版下载，请检查原件和浏览器存储。'),true)}
              finally{setBusy(false)}
            };
            input.click();
          };
          actions.append(compact);
          if(m.files.length===1)btn.querySelector('span').textContent=t('Original PDF','原版 PDF');
        }
        actions.append(btn);
      }
      row.append(actions);list.append(row);
    }
  }
  function setBusy(value){
    busy=value;
    for(const id of ['lang','lock','choose','express','globalExpress','export','forget'])$(id).disabled=busy;
    $('ocr').disabled=busy||express;
    $('drop').classList.toggle('busy',busy);
    $('progress').hidden=!busy||!!desk.active;
    if(!busy)lastTouch=Date.now();
    drawStats();drawRows();
  }
  async function ingestBatch(input,dropWarning='',expectedRow){
    // An explicit row action never changes the mode for other emails.
    const quick=express||!!expectedRow;
    const batch=Array.from(input);
    if(!batch.length||busy)return;
    if(batch.length>50){say(t('Choose up to 50 emails at a time.','每次最多选择 50 封邮件。'),true);return}
    const count={duplicate:0,error:0,review:0,ready:0,linked:0,classified:0,skipped:0,reconnected:0,copies:0};
    const eligible=eligibleEmail;
    setBusy(true);say('');
    $('progress').value=0;
    try{
      if(access&&!await access.check())return;
      // Resolve both components before reading any email file or writing to the ledger.
      // A network error must never count as a failed email or a duplicate.
      let run;
      if(batch.some(eligible)){
        $('progress').hidden=true;
        say(t('Preparing local tools. Your emails are waiting on this device.','正在准备本地处理工具，邮件留在本机等待处理。'));
        try{run=await loader.prepare(useOCR&&!quick)}
        catch{
          say(t('Nothing imported. Retry the tools above, then select your emails again.','本批尚未导入。请重试加载上方工具，然后重新选择邮件。'),true);
          return;
        }
        $('progress').hidden=false;
      }
      for(const [i,file] of batch.entries()){
        $('progress').value=i/batch.length;
        say(t('Processing email ','正在处理邮件 ')+(i+1)+' / '+batch.length);
        if(!eligible(file)){count.skipped++;continue}
        // Verify again after lazy downloads and during a long batch.
        if(access&&!await access.check())return;
        let pendingId;
        const result=await ingest(file,quick,vault,run,useOCR&&!quick,page=>{
          say(t('Reading scan · Email ','正在识别 · 邮件 ')+(i+1)+' / '+batch.length+t(' · Scan ',' · 扫描页 ')+page);
        },(id,original)=>{pendingId=id;desk.remember(id,original)},expectedRow,copies.enabled);
        if(copies.enabled&&pendingId){
          const row=rows.find(r=>r.id===pendingId);
          if(row&&await copies.prepare(row,file,run))count.copies++;
        }
        if(result==='mismatch'){
          say(t('That file does not match this record. Choose the original file or drop a new email in the workspace.','文件与记录不符，请选择原始邮件文件。新邮件请拖到工作区。'),true);
          return;
        }
        if(expectedRow&&result==='ready')desk.forget(expectedRow.id);
        count[result]++;
        drawStats();
      }
      const attention=count.error+count.review;
      const message=[t('Ready','已出件')+' '+count.ready,t('Classified','已分类')+' '+count.classified,
        t('Needs attention','待处理')+' '+attention,t('Duplicates / resends','重复或重发')+' '+(count.duplicate+count.linked)];
      if(count.skipped)message.push(t('Skipped (empty, too big or wrong format)','跳过（空文件、过大或格式不符）')+' '+count.skipped);
      if(dropWarning)message.push(dropWarning);
      if(quick&&count.ready)message.push(t('Download your PDFs below. Express copies are unverified.','请在下方下载 PDF。极速副本未核验。'));
      if(count.reconnected)message.push(t('Originals matched','匹配原件')+' '+count.reconnected);
      if(copies.enabled&&(attention||count.reconnected))message.push(t('Review copies prepared','已生成核对副本')+' '+count.copies+
        t(' · See Email history for downloads or skipped items.',' · 请在邮件记录中下载或查看跳过原因。'));
      else if(attention)message.push(t('Select Review beside an email below.','点击下方邮件旁的复核按钮。'));
      say(t('Last import · ','本次导入 · ')+message.join('   ·   '),!!attention||!!count.skipped||!!dropWarning);
    }catch(e){say(e?.name==='NotReadableError'||e?.name==='NotFoundError'?
      t('Cannot read this file. Save the email as .eml or .msg and choose it again.','无法读取原件，请另存为 .eml 或 .msg 后重新选择。'):
      t('Import stopped. Check file permissions and browser storage. Earlier records are saved.','导入中断。请检查文件权限和浏览器空间。先前记录已保存。'),true)}
    finally{
      filter='all';query='';limit=25;$('filter').value=filter;$('search').value=query;
      if(expectedRow)limit=Math.max(limit,rows.findIndex(m=>m.id===expectedRow.id)+1);
      setBusy(false);
      const button=expectedRow&&$('rows').querySelector('[data-entry="'+expectedRow.id+'"] .download');
      if(button)button.focus();else revealNotice();
    }
  }
  function paint(){
    $('workspace').innerHTML=`
      <div class="row top"><div><h1>${access?(access.id===4?'General':'Scanner '+access.id)+' · ':''}${t('Scanner dashboard','扫描员仪表盘')}</h1>
      <p>${t('Management pilot · Totals for this browser profile','管理层评估 · 当前浏览器配置的累计数据')}</p></div>
      <button id="export">${icon('download')}${t('Export summary CSV','导出汇总 CSV')}</button></div>
      <div class="metrics" id="metrics"></div>
      <div class="dragCue" aria-hidden="true">${icon('upload')}${t('Drop emails to import','松开以导入邮件')}</div>
      ${live?`<section id="sharing" class="card">
        <div>${access?`<strong>${t('Automatic reporting','自动同步统计')}</strong>
        <p>${t('12 counts are shared with your supervisor. Emails, names and PDFs stay on this device. Keep using this browser profile.','自动向主管同步 12 项计数。邮件、姓名及 PDF 留在本机。请固定使用此浏览器配置。')}</p>`:`<label for="share">${t('Share totals','共享统计')}</label>
        <p>${t('Send 12 cumulative counts to the supervisor, including earlier activity. No messages, names, payroll flags, files or amounts. Turning off sharing keeps the last snapshot.','向主管同步 12 项累计计数，包含以往记录。邮件、姓名、薪资标记、文件与金额不发送。关闭后保留上次快照。')}</p>`}</div>
        <div class="shareAction"><span id="shareStatus" role="status"></span>
          <button id="retry">${t('Retry','重试')}</button>
          <input id="share" type="checkbox" role="switch"></div>
      </section>`:''}
      <div class="card intake">
        <div class="intakeColumn"><div id="drop">
          <div class="upload">${icon('upload')}</div>
          <div><h2>${t('Drop emails from Outlook or your computer','从 Outlook 或电脑拖入邮件')}</h2>
          <p>${t('Drop or paste .eml or .msg files. If Outlook sends only a link, save the email first.','可拖入或粘贴 .eml 或 .msg 文件。若 Outlook 只传链接，请先另存邮件。')}</p>
          <p>${t('Up to 50 emails · 32 MiB each · No uploads','每批最多 50 封 · 每封 32 MiB · 文件不上传')}</p></div>
          <button id="choose" class="primary">${t('Choose emails','选择邮件')}</button>
          <input type="file" accept="${mailAccept}" id="mail" multiple hidden>
        </div>
        <details class="conversionNote">
          <summary>${t('Automatic conversion · HTML, Word and Excel','自动转换 HTML 正文、Word 及 Excel 附件')}</summary>
          <p>${t('Include supported .doc, .xls, .docx and .xlsx attachments. For protected PDFs and Office files, switch on Global Express mode and enter an authorized opening password when prompted.','支持符合条件的 .doc、.xls、.docx 和 .xlsx 附件。受保护的 PDF 或 Office 文件可开启全局极速模式，按提示填写获授权的文件打开密码。')}</p>
          <p>${t('Excel uses saved formula results. Macros stay disabled and remote images are blocked. Restricted files and unsupported content need review.','Excel 仅使用已保存的公式结果。程序不会执行宏或加载远程图片。导出权限受限或不支持的内容需人工复核。')}</p>
        </details></div>
        <div class="options">
          <div class="optionGroup">
            <label for="globalExpress"><span>${icon('globe')}${t('Global Express mode','全局极速模式')}</span><input id="globalExpress" type="checkbox" role="switch" aria-describedby="copyPolicy"></label>
            <p id="copyPolicy">${t('Prepare a copy when an email needs review. Download past cases individually or as a ZIP. Copies stay outside the archive and cannot be used for payment.','自动为待复核邮件准备副本。历史记录可单封或打包下载。副本不归档，不能用于付款。')}</p>
            <button id="forgetAttachments" hidden>${t('Forget attachment passwords','清除附件密码')}</button>
          </div>
          <div class="optionGroup">
            <label for="express"><span>${icon('bolt')}${t('Express merge','极速合并')}</span><input id="express" type="checkbox" role="switch"></label>
            <p>${t('Invoices, Petty Cash, Employee Reimbursement and Cheque Requests. One PDF per invoice. Invoice first, supporting documents and photos next, email last. Skips field and amount checks.','适用于发票、零用金、员工报销和支票申请。每张发票一份 PDF，依次放发票、佐证文件及照片、邮件正文。跳过字段和金额核验。')}</p>
          </div>
          <div class="optionGroup">
            <label for="ocr"><span>${icon('file')}${t('On-device OCR','本机 OCR')}</span><input id="ocr" type="checkbox" role="switch" aria-describedby="ocrNote"></label>
            <p id="ocrNote"></p>
          </div>
          <div id="policy"></div>
        </div>
      </div>
      <progress id="progress" max="1" hidden></progress><div id="notice" role="status" hidden></div>
      <div class="card archive">
        <div class="row tools"><h2>${t('Email history','邮件记录')} <span id="count"></span></h2>
          <div class="spacer"></div>
          <input type="search" id="search" placeholder="${t('Search mail, number or OCR','搜索主题、单号或 OCR 文字')}" aria-label="${t('Search','搜索')}">
          <select id="filter" aria-label="${t('Filter','筛选')}"><option value="all">${t('All emails','全部邮件')}</option>
          <option value="pdf">${t('With PDFs','已出件')}</option><option value="express">${t('Express only','仅极速')}</option>
          <option value="review">${t('Needs attention','待处理')}</option></select>
        </div>
        <div id="copyBar" class="row" hidden>
          <div><strong id="copyCount"></strong><p id="copyHint"></p></div>
          <button id="pickCopies">${t('Choose originals','批量选择原邮件')}</button>
          <button id="zipCopies" class="primary"></button>
        </div>
        <div id="rows"></div>
        <button id="more" hidden>${t('Show more','显示更多')}</button>
      </div>
      <div class="retention"><small>${t('Only this browser keeps the encrypted PDF archive and history. Clearing site data removes both. Export totals before ending the pilot. The workspace locks after 20 idle minutes.','加密 PDF 与历史只保存在此浏览器，清理站点数据会同时删除。评估结束前请导出汇总。空闲 20 分钟后自动锁定。')}</small><button id="forget">${t('Clear pilot data','清除试用数据')}</button></div>`;
    $('drop').after(loader.panel);
    function policy(){
      $('ocr').checked=useOCR&&!express;
      $('ocr').disabled=busy||express;
      $('ocrNote').textContent=express?t('Express skips recognition. Turn it off for OCR.','极速模式跳过 OCR，关闭后可识别。'):
        t('English and Simplified Chinese · Up to 8 scans per email. Check the text against the original.','英文及简体中文 · 每封最多识别 8 个扫描页，请与原件核对。');
      $('policy').className=express?'warning':'';
      $('policy').textContent=(express?t('Unverified copies · No manual confirmation. ','未核验副本 · 无需人工确认。'):t('Standard checks on. ','已开启常规核对。'))+
        (screen.keys.length?t('Payroll screening uses readable text only.','仅对可读文字匹配薪资名单。'):t('No payroll list loaded.','未配置薪资名单。'))+
        (useOCR&&!express?t(' OCR text stays here.',' 识别文字仅留在本机。'):'');
    }
    if(live){
      $('share').hidden=!!access;
      $('share').disabled=!!access;
      if(!access)$('share').onchange=e=>setSharing(e.target.checked);
      $('retry').onclick=()=>publisher.retryNow();
      paintSharing();
    }
    copies.bind();
    $('express').checked=express;
    $('express').onchange=e=>{express=e.target.checked;if(express)useOCR=false;policy();drawRows()};
    $('ocr').onchange=e=>{useOCR=!express&&e.target.checked;policy()};
    policy();
    $('choose').onclick=()=>$('mail').click();
    $('mail').onchange=e=>{const files=Array.from(e.target.files);e.target.value='';ingestBatch(files)};
    removeDrop?.();
    removeDrop=installDrop({zone:$('drop'),text:t,
      enabled:()=>desk.active?desk.active.waiting()&&desk.active:!busy,
      feedback:(msg,bad)=>{if(desk.active)desk.active.status(msg);else{say(msg,bad);revealNotice()}},
      ingest:(files,warning)=>desk.active?desk.active.receive(files,warning):ingestBatch(files,warning)});
    $('filter').value=filter;$('search').value=query;
    $('filter').onchange=e=>{filter=e.target.value;limit=25;drawRows()};
    $('search').oninput=e=>{query=e.target.value;limit=25;drawRows()};
    $('more').onclick=()=>{limit+=25;drawRows()};
    $('export').onclick=async()=>{if(access&&!await access.check())return;saveAs(new Blob([csv(rows)],{type:'text/csv;charset=utf-8'}),'Scanner-summary-'+new Date().toISOString().slice(0,10)+'.csv')};
    $('forget').hidden=!!access;
    $('forget').onclick=async()=>{
      if(access)return;
      if(confirm(t('Permanently delete this browser’s pilot history, counts and archived PDFs? Downloaded files and previously shared totals are unaffected.','确定永久清除本浏览器内的试用历史、计数及 PDF 归档？已下载文件和已共享的统计不受影响。'))){
        setBusy(true);
        try{setSharing(false);await vault.clear();copies.reset();location.reload()}catch{setBusy(false);say(t('Could not clear browser storage.','未能清除浏览器存储。'),true)}
      }
    };
    setBusy(false);say(status,warning);
  }
  if(sharing)publisher.start(stats(rows));
  return paint;
}
