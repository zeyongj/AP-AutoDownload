const maxSize=32*1024*1024;
const eml='message/rfc822';
const mimeTypes=[eml,'application/vnd.ms-outlook','application/x-msg','application/x-ms-outlook'];
export const mailAccept=['.eml','.msg',...mimeTypes].join(',');
const mime=type=>String(type||'').split(';',1)[0].trim().toLowerCase();
const emailType=file=>file&&(/\.(eml|msg)$/i.test(file.name)||
  (!/\.[^\s.]+$/.test(file.name)&&mimeTypes.includes(mime(file.type))));
export const eligibleEmail=file=>emailType(file)&&file.size>0&&file.size<=maxSize;

// Some clients expose a virtual file only through a callback. Request it
// during drop, before the browser clears the drag store.
function deferred(request){
  return new Promise(resolve=>{
    const timer=setTimeout(()=>resolve(null),8000);
    function done(value){clearTimeout(timer);resolve(value)}
    try{request(done)}catch{done(null)}
  });
}

// A promised file can arrive as a subject with no extension and a generic
// MIME type. Inspect only a bounded local prefix, never a link or a directory.
// Keep the original bytes so the normal parser and duplicate checks still run.
function identify(file){
  if(eligibleEmail(file)||!(file instanceof Blob)||file.size<16||file.size>maxSize||
     /\.(url|webloc|lnk|html?|txt|rtf)$/i.test(file.name)||
     !['','application/octet-stream','binary/octet-stream',...mimeTypes].includes(mime(file.type)))return file;
  return deferred(async done=>{
    try{
      const bytes=await file.slice(0,65536).arrayBuffer(),view=new DataView(bytes);
      if(view.getUint32(0)===0xd0cf11e0&&view.getUint32(4)===0xa1b11ae1){
        // Other Office files also use CFB. Look for MSG directory entries.
        const size=2**view.getUint16(30,true),offset=(1+view.getUint32(48,true))*size;
        if([512,4096].includes(size)&&offset+size<=file.size){
          const dir=await file.slice(offset,offset+size).arrayBuffer();
          if(/__(substg1\.0_|(properties|attach|recip)_version1\.0)/i.test(new TextDecoder('utf-16le').decode(dir)))
            return done(new File([file],'message.msg',{type:mimeTypes[1]}));
        }
      }else{
        const head=new TextDecoder().decode(bytes).split(/\r?\n\r?\n/,2);
        if(head.length===2&&/^from:[^\r\n]+@/im.test(head[0])&&
            /^(subject|date|message-id|mime-version|content-type):[^\r\n]+/im.test(head[0])&&
            head[0].split(/\r?\n/).every(line=>/^(?:[a-z0-9-]+:|[ \t])/i.test(line)))
          return done(new File([file],'message.eml',{type:eml}));
      }
    }catch{}
    done(null);
  });
}

function droppedFile(item,file){
  const type=mime(item.type);
  let entry;
  try{entry=item.webkitGetAsEntry?.()}catch{}
  if(entry?.isDirectory)return null;
  function typed(f){
    // Some virtual files have a MIME type only on the drag item.
    if(f instanceof Blob&&f.size<=maxSize&&!emailType(f)&&mimeTypes.includes(type)&&!/\.[^\s.]+$/.test(f.name))
      return new File([f],f.name,{type});
    return f;
  }
  if(!eligibleEmail(file)){
    try{
      const candidate=typed(item.getAsFile());
      if(!file?.size||eligibleEmail(candidate))file=candidate||file;
    }catch{}
  }
  // Start both requests while the drag store is still readable. A browser
  // may expose an empty File or an unusable entry alongside a live handle.
  let waiting=Number(!!entry?.isFile)+Number(!!item.getAsFileSystemHandle);
  if(file?.size||!waiting)return typed(file);
  return deferred(done=>{
    function take(f){
      if(f?.size)done(f);
      else if(--waiting===0)done(file);
    }
    const fail=()=>take(null);
    if(entry?.isFile)try{entry.file(take,fail)}catch{fail()}
    if(item.getAsFileSystemHandle)try{
      item.getAsFileSystemHandle().then(h=>h?.kind==='file'?h.getFile():null).then(take,fail);
    }catch{fail()}
  }).then(typed);
}

function fromSource(value){
  if(typeof value!=='string'||value.length>maxSize||/[\0\ufffd]/.test(value))return null;
  const end=value.search(/\r?\n\r?\n/);
  if(end<1||!/^[A-Za-z0-9-]+:/.test(value)||
     !/^(from|subject|date|message-id):[^\r\n]+/im.test(value.slice(0,end)))return null;
  return new File([value],'message.eml',{type:eml});
}

const gather=list=>list.some(f=>f instanceof Promise)?Promise.all(list):list;

function filesFrom(transfer,paste){
  const files=Array.from(transfer?.files||[]);
  const items=Array.from(transfer?.items||[]);
  const handles=items.filter(item=>item.kind==='file');
  const raw=paste?[]:items.filter(item=>item.kind==='string'&&mime(item.type)===eml);
  if(Math.max(files.length,handles.length,raw.length)>50)return null;
  // FileList and DataTransferItemList usually represent the same set.
  // Prefer actual bytes over an alternate text representation of the mail.
  const batch=handles.length<files.length?files:
    handles.map((item,i)=>droppedFile(item,handles.length===files.length?files[i]:null));
  if(paste)return gather(batch);
  const primary=gather(batch.map(f=>f instanceof Promise?f.then(identify):identify(f)));
  if(batch.some(eligibleEmail))return primary;
  // Only an explicitly typed RFC 822 message is eligible. Never resolve an
  // Outlook URL, read HTML or plain text, or treat a title as an email.
  const type=Array.from(transfer?.types||[]).find(t=>mime(t)===eml);
  let alternate;
  if(type&&raw.length<2){
    try{
      const data=transfer.getData(type);
      if(data)alternate=fromSource(data);
    }catch{}
  }
  // Capture the alternate encoding before event dispatch ends. Consume it
  // only when no file materializes, never as a second copy of the email.
  const fallback=alternate?[alternate]:raw.map(item=>deferred(done=>item.getAsString(done)).then(fromSource));
  if(!fallback.length)return primary;
  function choose(result){
    if(result.some(eligibleEmail))return result;
    const skipped=Math.max(0,result.length-fallback.length);
    return gather(fallback.concat(Array(skipped).fill(null)));
  }
  return primary instanceof Promise?primary.then(choose):choose(primary);
}

export function installDrop({zone,ingest,enabled,feedback,text:t}){
  const doc=zone.ownerDocument,controller=new AbortController();
  const options={capture:true,signal:controller.signal};
  let depth=0,pending=false;
  function highlight(active){
    zone.classList.toggle('over',active);
    doc.body.classList.toggle('draggingMail',active);
  }
  function reset(){
    depth=0;
    highlight(false);
  }
  function hover(event){
    event.preventDefault();
    const transfer=event.dataTransfer;
    if(!transfer)return;
    transfer.dropEffect=['link','linkMove'].includes(transfer.effectAllowed)?'link':'copy';
    const types=Array.from(transfer.types||[]);
    highlight(!pending&&enabled()&&(!types.length||types.includes('Files')||
      types.some(type=>mime(type)===eml)||!!transfer.files?.length));
  }
  doc.addEventListener('dragenter',event=>{depth++;hover(event)},options);
  doc.addEventListener('dragover',hover,options);
  doc.addEventListener('dragleave',()=>{
    // Entering a child dispatches enter on the child before leave on its parent.
    if(--depth<=0)reset();
  },options);
  doc.addEventListener('dragend',reset,options);
  doc.defaultView.addEventListener('blur',reset,options);
  async function receive(event){
    const paste=event.type==='paste',transfer=paste?event.clipboardData:event.dataTransfer;
    // No clipboard API access. Leave text, images and form controls alone.
    if(paste&&(event.target.closest?.('input,textarea,select,[contenteditable]')||
       !Array.from(transfer?.files||[]).some(emailType)))return;
    event.preventDefault();
    reset();
    const target=enabled();
    if(!target||pending)return feedback(t('Finish the current task, then drop your emails again.',
      '请先完成当前操作，再重新拖入邮件。'),true);
    let files=filesFrom(transfer,paste);
    if(!files)return feedback(t('Drop up to 50 emails at a time.','每次最多拖入 50 封邮件。'),true);
    if(files instanceof Promise){
      pending=true;
      try{files=await files}finally{pending=false}
      // Never turn a drop into a different review or a new import after
      // the intended review was closed or the workspace was repainted.
      if(controller.signal.aborted||enabled()!==target)return;
    }
    const valid=files.filter(eligibleEmail),skipped=files.length-valid.length;
    const help=(files.length?t('No readable email file. ','未收到可读取的邮件文件。'):
      t('No email file received. A link or title alone cannot be imported. ','未收到邮件文件，仅有链接或标题无法导入。'))+
      t('In Outlook, save the message as .eml or .msg, then drop or paste the saved file here.',
        '请在 Outlook 将邮件另存为 .eml 或 .msg，再将文件拖入或粘贴到此处。');
    const size=t('Each .eml or .msg file must be nonempty and no larger than 32 MiB.',
      '每个 .eml 或 .msg 文件不能为空，也不能超过 32 MiB。');
    if(!valid.length)return feedback(files.length&&files.every(emailType)?size:help,true);
    const warning=skipped?t('Skipped ','已跳过 ')+skipped+t(
      ' · Save Outlook messages as .eml or .msg, up to 32 MiB each.',
      ' 项 · 请将 Outlook 邮件另存为 .eml 或 .msg，每封最多 32 MiB。'):'';
    ingest(valid,warning);
  }
  doc.addEventListener('drop',receive,options);
  doc.addEventListener('paste',receive,options);
  return ()=>{controller.abort();reset()};
}
