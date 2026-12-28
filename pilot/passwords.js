// A password belongs only to the exact original attachment. The per-copy map
// also supports multiple protected parts without confusing their credentials.
const fail=code=>{throw Object.assign(Error('Attachment unavailable'),{code})};
export function passwordSession(show){
  const remembered=new Map();
  let epoch=0;
  return {
    get size(){return remembered.size},
    clear(){epoch++;remembered.clear()},
    async use(generate){
      const start=epoch,attempt=new Map();
      const current=()=>{if(start!==epoch)fail('passwordSkipped')};
      async function ask({sha,name,wrong,office}){
        current();
        if(typeof sha!=='string'||!/^[a-f0-9]{64}$/.test(sha))fail('INCOMPLETE');
        if(wrong){
          remembered.delete(sha);
          fail('passwordIncorrect');
        }
        if(remembered.has(sha))return remembered.get(sha);
        if(!attempt.has(sha)){
          const value=await show({name,sha,office});
          current();
          if(!value?.password)fail('passwordSkipped');
          attempt.set(sha,value);
        }
        return attempt.get(sha).password;
      }
      try{
        const result=await generate(ask);
        current();
        // Remember an opt-in only after all evidence and holds were checked.
        for(const [sha,entry] of attempt){
          if(entry.remember&&result?.bytes?.length){
            remembered.set(sha,entry.password);
            if(remembered.size>50)remembered.delete(remembered.keys().next().value);
          }
        }
        return result;
      }finally{attempt.clear()}
    }
  };
}

// No form submission, storage, password in dialog.returnValue, or filename HTML.
// Closing by Escape, workspace revocation or Skip all abandon this one email.
export function passwordPrompt(t,{name,sha,office}){
  return new Promise(resolve=>{
    const dialog=document.createElement('dialog');
    dialog.id='attachmentPrompt';
    dialog.setAttribute('aria-labelledby','attachmentTitle');
    dialog.innerHTML=`
      <small>Global Express</small>
      <h2 id="attachmentTitle">${t('Open protected attachment','打开受保护附件')}</h2>
      <p id="attachmentName"></p>
      <p id="attachmentNotice">${t('Only continue if you can export this document. The review copy will be unencrypted.','请确认你有权导出此文件。生成的核对副本未加密。')}</p>
      <label for="attachmentPassword">${t('Attachment password','附件打开密码')}</label>
      <input id="attachmentPassword" type="password" autocomplete="off" maxlength="255"
        autocapitalize="off" spellcheck="false" aria-describedby="attachmentName attachmentNotice" autofocus>
      <label class="rememberAttachment"><input id="rememberAttachment" type="checkbox" autocomplete="off">
        <span>${t('Remember for this attachment until lock or reload','为同一附件记住密码，直至锁定或刷新')}</span></label>
      <small>${office&&location.protocol==='https:'?
          t('Opening this file may download Office tools from this site. Your file and password stay on this device.',
            '打开时可能从本站下载 Office 组件。文件和密码均保留在本机。'):
          t('Use the file password only. It stays on this device.','仅填写文件打开密码。密码留在本机。')}</small>
      <div class="row">
        <button id="skipAttachment">${t('Skip email','跳过此邮件')}</button>
        <button id="openAttachment" class="primary" disabled>${t('Open attachment','打开附件')}</button>
      </div>`;
    const el=id=>dialog.querySelector('#'+id);
    const title=String(name||t('Attachment','附件')).replace(/[\u0000-\u001f\u007f\u202a-\u202e\u2066-\u2069]/g,'').slice(0,170);
    el('attachmentName').textContent=title+' · '+sha.slice(0,10);
    const field=el('attachmentPassword'),open=el('openAttachment');
    function finish(accept){
      const result=accept?{password:field.value,remember:el('rememberAttachment').checked}:null;
      field.value='';
      if(dialog.open)dialog.close();
      dialog.remove();
      resolve(result);
    }
    dialog.onclose=()=>finish(false);
    el('skipAttachment').onclick=()=>finish(false);
    field.oninput=()=>{open.disabled=!field.value};
    open.onclick=()=>{if(field.value&&dialog.open)finish(true)};
    field.onkeydown=e=>{
      if(e.key==='Enter'&&!e.isComposing){e.preventDefault();open.click()}
    };
    document.body.append(dialog);
    dialog.showModal();
  });
}
