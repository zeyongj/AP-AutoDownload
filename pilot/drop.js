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
  if(!file?.size&&entry?.isFile)return deferred(done=>entry.file(done,()=>done(null))).then(typed);
  return typed(file);
}

function fromSource(value){
  if(typeof value!=='string'||value.length>maxSize||/[\0\ufffd]/.test(value))return null;
  const end=value.search(/\r?\n\r?\n/);
  if(end<1||!/^[A-Za-z0-9-]+:/.test(value)||
     !/^(from|subject|date|message-id):[^\r\n]+/im.test(value.slice(0,end)))return null;
  return new File([value],'message.eml',{type:eml});
}

function filesFrom(transfer){
  const files=Array.from(transfer?.files||[]);
  const items=Array.from(transfer?.items||[]);
  const handles=items.filter(item=>item.kind==='file');
  const raw=items.filter(item=>item.kind==='string'&&mime(item.type)===eml);
  if(Math.max(files.length,handles.length,raw.length)>50)return null;
  // FileList and DataTransferItemList usually represent the same set.
  // Prefer actual bytes over an alternate text representation of the mail.
  const batch=handles.length<files.length?files:
    handles.map((item,i)=>droppedFile(item,handles.length===files.length?files[i]:null));
  if(batch.some(file=>file instanceof Promise||file?.size&&!/\.(url|webloc)$/i.test(file.name)))return batch;
  // Only an explicitly typed RFC 822 message is eligible. Never resolve an
  // Outlook URL, read HTML or plain text, or treat a title as an email.
  const type=Array.from(transfer?.types||[]).find(t=>mime(t)===eml);
  if(type&&raw.length<2){
    try{
      const data=transfer.getData(type);
      if(data)return [fromSource(data)];
    }catch{}
  }
  return raw.length?raw.map(item=>deferred(done=>item.getAsString(done)).then(fromSource)):batch;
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
    transfer.dropEffect='copy';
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
  doc.addEventListener('drop',async event=>{
    event.preventDefault();
    reset();
    const target=enabled();
    if(!target||pending)return feedback(t('Finish the current task, then drop your emails again.',
      '请先完成当前操作，再重新拖入邮件。'),true);
    let files=filesFrom(event.dataTransfer);
    if(!files)return feedback(t('Drop up to 50 emails at a time.','每次最多拖入 50 封邮件。'),true);
    if(files.some(file=>file instanceof Promise)){
      pending=true;
      try{files=await Promise.all(files)}finally{pending=false}
      // Never turn a drop into a different review or a new import after
      // the intended review was closed or the workspace was repainted.
      if(controller.signal.aborted||enabled()!==target)return;
    }
    const valid=files.filter(eligibleEmail),skipped=files.length-valid.length;
    const help=t('No email file received. If Outlook sends only a link, save the message as .eml or .msg and drop that file here.',
      '未收到邮件文件。若 Outlook 只发送链接，请将邮件另存为 .eml 或 .msg 后拖入。');
    const size=t('Each .eml or .msg file must be nonempty and no larger than 32 MiB.',
      '每个 .eml 或 .msg 文件不能为空，也不能超过 32 MiB。');
    if(!valid.length)return feedback(files.length&&files.every(emailType)?size:help,true);
    const warning=skipped?t('Skipped ','已跳过 ')+skipped+t(
      ' · Save Outlook messages as .eml or .msg, up to 32 MiB each.',
      ' 项 · 请将 Outlook 邮件另存为 .eml 或 .msg，每封最多 32 MiB。'):'';
    ingest(valid,warning);
  },options);
  return ()=>{controller.abort();reset()};
}
