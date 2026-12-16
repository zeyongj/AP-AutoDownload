// Copy handles during the drop event. Browsers clear DataTransfer before the
// asynchronous import starts. Never look up a URL, read drag text or open a folder.
function filesFrom(transfer){
  const files=Array.from(transfer?.files||[]);
  const items=Array.from(transfer?.items||[]).filter(item=>item.kind==='file');
  // The two lists usually describe the same files. Do not concatenate them.
  if(items.length<files.length)return files;
  return items.map((item,i)=>{
    try{
      if(item.webkitGetAsEntry?.()?.isDirectory)return null;
      return items.length===files.length?files[i]:item.getAsFile();
    }catch{return null}
  });
}

export const eligibleEmail=file=>file && /\.eml$/i.test(file.name) && file.size>0 && file.size<=32*1024*1024;

export function installDrop({zone,ingest,enabled,feedback,text:t}){
  const doc=zone.ownerDocument,controller=new AbortController();
  const options={capture:true,signal:controller.signal};
  let depth=0;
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
    // File names can be hidden until drop. Still allow the drop to explain
    // Outlook shortcuts and other formats that did not provide a File.
    transfer.dropEffect='copy';
    const types=Array.from(transfer.types||[]);
    highlight(enabled()&&(!types.length||types.includes('Files')||!!transfer.files?.length));
  }
  doc.addEventListener('dragenter',event=>{depth++;hover(event)},options);
  doc.addEventListener('dragover',hover,options);
  doc.addEventListener('dragleave',()=>{
    // Entering a child dispatches enter on the child before leave on its parent.
    if(--depth<=0)reset();
  },options);
  doc.addEventListener('dragend',reset,options);
  doc.defaultView.addEventListener('blur',reset,options);
  doc.addEventListener('drop',event=>{
    event.preventDefault();
    reset();
    if(!enabled())return feedback(t('Finish the current task, then drop your emails again.',
      '请先完成当前操作，再重新拖入邮件。'),true);
    const files=filesFrom(event.dataTransfer);
    if(files.length>50)return feedback(t('Drop up to 50 emails at a time.','每次最多拖入 50 封邮件。'),true);
    const valid=files.filter(eligibleEmail),skipped=files.length-valid.length;
    const help=t('Drop saved .eml files. For Outlook links or .msg files, export each email as .eml first.',
      '请拖入已保存的 .eml 文件。若是 Outlook 链接或 .msg，请先将邮件导出为 .eml。');
    const size=t('Each .eml file must be nonempty and no larger than 32 MiB.',
      '每个 .eml 文件不能为空，也不能超过 32 MiB。');
    if(!valid.length)return feedback(files.length&&files.every(file=>/\.eml$/i.test(file?.name))?size:help,true);
    const warning=skipped?t('Skipped ','已跳过 ')+skipped+t(
      ' · Use saved .eml files up to 32 MiB each. Export Outlook messages as .eml first.',
      ' 项 · 请拖入已保存的 .eml 文件，每封最多 32 MiB。Outlook 邮件请先导出为 .eml。'):'';
    ingest(valid,warning);
  },options);
  return ()=>{controller.abort();reset()};
}
