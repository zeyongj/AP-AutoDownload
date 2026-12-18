import test from 'node:test';
import assert from 'node:assert/strict';
import {installDrop,eligibleEmail,mailAccept} from './drop.js';

function fixture({zh=false}={}){
  const target=()=>Object.assign(new EventTarget(),{classList:{
    values:new Set(),toggle(key,value){if(value)this.values.add(key);else this.values.delete(key)}
  }});
  const doc=target(),zone=target(),batches=[],notes=[];
  doc.body=target();
  doc.defaultView=target();
  zone.ownerDocument=doc;
  let enabled=true;
  const remove=installDrop({zone,
    ingest:(...args)=>batches.push(args),
    feedback:(...args)=>notes.push(args),
    enabled:()=>enabled,text:(en,cn)=>zh?cn:en
  });
  function send(type,transfer={types:['Files']}){
    const e=Object.assign(new Event(type,{cancelable:true}),{dataTransfer:transfer});
    doc.dispatchEvent(e);
    return e;
  }
  function hover(expected){
    assert.equal(doc.body.classList.values.has('draggingMail'),expected);
    assert.equal(zone.classList.values.has('over'),expected);
  }
  return {doc,send,hover,batches,notes,remove,busy:()=>{enabled=false},target:v=>{enabled=v}};
}

const eml=name=>new File(['Synthetic'],name+'.eml');
const item=file=>({kind:'file',getAsFile:()=>file});

test('A page drop collects the batch synchronously once, including matching names',()=>{
  const {send,hover,batches,notes}=fixture();
  const a=eml('one'),b=eml('one'),c=new File(['c'],'TWO.EML');
  const transfer={files:[a,b,c],items:[item(a),item(b),item(c)]};
  const enter=send('dragenter');
  assert.equal(enter.dataTransfer.dropEffect,'copy');
  assert(send('dragover').defaultPrevented);
  send('dragenter');send('dragleave');hover(true);
  assert(send('drop',transfer).defaultPrevented);
  transfer.files.length=0;
  hover(false);
  assert.equal(batches.length,1);
  const [files,warning]=batches[0];
  assert.equal(files.length,3);
  assert.equal(files[0],a);
  assert.equal(files[1],b);
  assert.equal(files[2],c);
  assert.equal(warning,'');
  assert.deepEqual(notes,[]);
});

test('Item fallback ignores URL strings and reports unreadable or unsupported items',()=>{
  const {send,batches,notes}=fixture();
  const a=eml('first'),b=eml('last');
  const link={kind:'string',getAsString(){assert.fail('do not read links')}};
  const bad={kind:'file',getAsFile(){throw Error('unavailable')}};
  send('drop',{files:[],items:[link,item(a),bad,item(null),item(new File(['x'],'mail.txt')),item(b)]});
  assert.deepEqual(batches[0][0],[a,b]);
  assert.match(batches[0][1],/Skipped 3/);
  assert.match(batches[0][1],/Outlook/);
  assert.deepEqual(notes,[]);
});

test('Folder entries cannot masquerade as mail files and are never traversed',()=>{
  const {send,batches,notes}=fixture();
  const directory=eml('folder');
  const entry={kind:'file',webkitGetAsEntry:()=>({isDirectory:true})};
  send('drop',{files:[directory],items:[entry]});
  assert.equal(batches.length,0);
  assert.match(notes[0][0],/\.eml/);
});

test('Links, empty Outlook drags and shortcuts explain how to save without navigating',()=>{
  const {send,batches,notes}=fixture({zh:true});
  for(const data of [{types:['text/uri-list']},{files:[]},{files:[new File(['x'],'one.url')]}]){
    assert(send('drop',data).defaultPrevented);
  }
  assert.equal(batches.length,0);
  assert.equal(notes.length,3);
  for(const [message,bad] of notes){
    assert.match(message,/另存为 \.eml 或 \.msg/);
    assert(bad);
  }
});

test('The same import limits apply before processing a drop',()=>{
  const {send,batches,notes}=fixture();
  const file=eml('mail');
  send('drop',{files:Array(51).fill(file)});
  send('drop',{files:[new File([],'empty.eml'),{name:'big.eml',size:32*1024*1024+1}]});
  assert.match(notes[0][0],/50/);
  assert.match(notes[1][0],/32 MiB/);
  assert.equal(batches.length,0);
  send('drop',{files:Array(50).fill({name:'limit.EML',size:32*1024*1024})});
  assert.equal(batches[0][0].length,50);
});

test('Cancel, busy state and teardown clear the cue without starting another batch',()=>{
  const {doc,send,batches,notes,busy,hover,remove}=fixture();
  send('dragenter');send('dragleave');hover(false);
  send('dragenter');send('dragend');hover(false);
  send('dragover');hover(true);doc.defaultView.dispatchEvent(new Event('blur'));hover(false);
  send('dragenter');busy();
  const files=[eml('mail')];
  assert(send('drop',{files}).defaultPrevented);
  hover(false);
  assert.match(notes[0][0],/current task/);
  remove();
  assert(!send('drop',{files}).defaultPrevented);
  assert.equal(notes.length,1);
  assert.equal(batches.length,0);
});

const source='From: sender@example.invalid\r\nSubject: Example\r\n\r\nHello.';
const rfcType='message/rfc822';
const raw=getAsString=>({kind:'string',type:rfcType,getAsString});
const tick=()=>new Promise(resolve=>setImmediate(resolve));

test('The picker and drop support message files and extensionless typed Outlook files',async()=>{
  const {send,batches,notes}=fixture();
  for(const expected of ['.msg','.eml','message/rfc822','application/vnd.ms-outlook'])
    assert(mailAccept.split(',').includes(expected));
  const outlook=new File([new Uint8Array([0xd0,0xcf,0x11,0xe0])],'invoice.MSG');
  const typed=new File([source],'Email',{type:rfcType});
  const unknown=new File([source],'Unknown');
  const typedItem={...item(unknown),type:'application/vnd.ms-outlook'};
  const shortcut=new File([source],'item.url',{type:rfcType});
  assert(eligibleEmail(outlook));
  assert(eligibleEmail(typed));
  assert(!eligibleEmail(shortcut));
  assert(!eligibleEmail(unknown));
  send('drop',{files:[outlook,typed,unknown,shortcut],items:[item(outlook),item(typed),typedItem,item(shortcut)]});
  const [[files,warning]]=batches;
  assert.equal(files.length,3);
  assert.equal(files[0],outlook);
  assert.equal(files[1],typed);
  assert.equal(files[2].type,typedItem.type);
  assert.equal(await files[2].text(),source);
  assert.match(warning,/Skipped 1/);
  assert.deepEqual(notes,[]);
});

test('A real file wins over an alternate RFC 822 payload and placeholder files',()=>{
  const {send,batches,notes}=fixture();
  const file=new File(['payload'],'invoice.msg'),empty=new File([],'invoice.msg');
  let reads=0;
  send('drop',{files:[empty],types:['Files',rfcType],items:[item(file),raw(()=>reads++)],getData(){reads++}});
  assert.deepEqual(batches,[[[file],'']]);
  assert.equal(reads,0);
  assert.deepEqual(notes,[]);
});

test('An RFC 822 source imports verbatim. Link, HTML and plain-text drag data are never read',async()=>{
  const {send,batches,notes,hover}=fixture();
  const types=['text/uri-list','text/html','text/plain','Message/RFC822'];
  send('dragover',{types});hover(true);
  const reads=[];
  const shortcut=new File(['https://example.invalid/mail/123'],'open.url');
  const event=send('drop',{types,files:[shortcut],getData(type){reads.push(type);return source}});
  assert(event.defaultPrevented);
  hover(false);
  assert.deepEqual(reads,['Message/RFC822']);
  assert.equal(batches[0][0][0].type,rfcType);
  assert.equal(await batches[0][0][0].text(),source);
  send('drop',{types:types.slice(0,3),getData(type){reads.push(type);return source}});
  assert.equal(reads.length,1);
  assert.match(notes[0][0],/Outlook/);
  assert.equal(batches.length,1);
});

test('Malformed raw drags and empty or oversize mail do not enter the ledger',async()=>{
  const {send,batches,notes}=fixture();
  for(const data of ['<html>\n'+source,'<html>only</html>','From: missing body','\0'+source,source+'\ufffd']){
    send('drop',{types:[rfcType],getData:()=>data});
  }
  send('drop',{files:[{name:'oversize.msg',size:32*1024*1024+1},new File([],'empty.msg')]});
  send('drop',{items:Array(51).fill(raw(()=>assert.fail()))});
  assert.equal(notes.length,7);
  assert.match(notes[5][0],/32 MiB/);
  assert.match(notes[6][0],/50/);
  assert.deepEqual(batches,[]);
});

test('Delayed RFC 822 payloads preserve source order and cannot race a second drop',async()=>{
  const {send,batches,notes}=fixture();
  const callbacks=[];
  send('drop',{items:[raw(callback=>callbacks.push(callback)),raw(callback=>callbacks.push(callback))]});
  assert.equal(callbacks.length,2);
  send('drop',{files:[eml('racing')]});
  assert.match(notes[0][0],/current task/);
  callbacks[1](source+'2');callbacks[0](source+'1');
  await tick();
  assert.deepEqual(await Promise.all(batches[0][0].map(f=>f.text())),[source+'1',source+'2']);
  assert.equal(batches.length,1);
});

test('A virtual file arrives via an asynchronous file entry. Cancelling a review invalidates the drop',async()=>{
  const {send,batches,target,remove}=fixture();
  let callback;
  const file=eml('virtual');
  const drop=()=>send('drop',{items:[{kind:'file',getAsFile:()=>null,
    webkitGetAsEntry:()=>({isFile:true,file:done=>{callback=done}})}]});
  drop();callback(file);await tick();
  assert.deepEqual(batches,[[[file],'']]);
  target({});drop();target({});callback(file);await tick();
  target({});drop();target(true);callback(file);await tick();
  drop();remove();callback(file);await tick();
  assert.equal(batches.length,1);
});

test('Unreadable virtual files fail locally. A new drop still works',async()=>{
  const {send,batches,notes}=fixture();
  send('drop',{items:[{kind:'file',getAsFile:()=>null,
    webkitGetAsEntry:()=>({isFile:true,file:(_,fail)=>fail()})}]});
  await tick();
  assert.equal(notes.length,1);
  assert.match(notes[0][0],/Outlook/);
  const file=eml('next');
  send('drop',{files:[file]});
  assert.deepEqual(batches,[[[file],'']]);
});

test('A deferred file retains the Outlook MIME type after the drag store is cleared',async()=>{
  const {send,batches}=fixture();
  let done;
  const entry={isFile:true,file:cb=>{done=cb}};
  const virtual={kind:'file',type:'application/vnd.ms-outlook',webkitGetAsEntry:()=>entry};
  send('drop',{items:[virtual]});
  virtual.type='';
  done(new File([Uint8Array.of(0xd0,0xcf)],'Untitled'));
  await tick();
  const [file]=batches[0][0];
  assert.equal(file.type,'application/vnd.ms-outlook');
  assert.deepEqual(new Uint8Array(await file.arrayBuffer()),Uint8Array.of(0xd0,0xcf));
});

test('Outlook placeholders can resolve through a file handle requested within the drop',async()=>{
  const {send,batches,notes}=fixture();
  const file=eml('real'),empty=new File([],'empty.eml');
  let answer;
  const virtual={...item(empty),
    webkitGetAsEntry:()=>({isFile:true,file:(_,fail)=>fail()}),
    getAsFileSystemHandle:()=>new Promise(resolve=>answer=resolve)};
  send('drop',{files:[empty],items:[virtual]});
  assert.equal(typeof answer,'function');
  answer({kind:'file',getFile:async()=>file});
  await tick();
  assert.deepEqual(batches,[[[file],'']]);
  assert.deepEqual(notes,[]);
});

test('Denied or directory handles never open the directory or prevent a later import',async()=>{
  const {send,batches,notes}=fixture();
  let reads=0;
  const virtual=getAsFileSystemHandle=>({...item(null),getAsFileSystemHandle});
  send('drop',{items:[
    virtual(async()=>{throw Error('denied')}),
    virtual(async()=>({kind:'directory',getFile:()=>reads++})),
    virtual(()=>{throw Error('unavailable')})
  ]});
  await tick();
  assert.equal(reads,0);
  assert.match(notes[0][0],/save the message/);
  const file=eml('retry');
  send('drop',{files:[file]});
  assert.deepEqual(batches,[[[file],'']]);
});

test('An alternate MIME source survives a failed promise but never duplicates a resolved file',async()=>{
  const {send,batches}=fixture();
  let read=false;
  const drop=file=>send('drop',{items:[
    {...item(null),getAsFileSystemHandle:async()=>({kind:'file',getFile:async()=>file})},
    raw(done=>{read=true;done(source)})
  ]});
  drop(null);
  assert(read);
  await tick();
  assert.equal(await batches[0][0][0].text(),source);
  const file=eml('resolved');
  drop(file);
  await tick();
  assert.deepEqual(batches[1],[[file],'']);
  assert.equal(batches.length,2);
});

test('Subject-named EML and MSG files keep the original bytes in order',async()=>{
  const {send,batches}=fixture();
  // Only the CFB header and a directory marker are relevant to the drop.
  // The full MSG parser in the worker is still responsible for validation.
  const bytes=new Uint8Array(1024);
  bytes.set([0xd0,0xcf,0x11,0xe0,0xa1,0xb1,0x1a,0xe1]);
  bytes[30]=9;
  const office=new File([bytes],'Other');
  bytes.set(Buffer.from('__properties_version1.0','utf16le'),640);
  const msg=new File([bytes],'Invoice 1.0',{type:'application/octet-stream'});
  const email=new File([source],'Subject');
  const ordinary=eml('original');
  send('drop',{files:[msg,ordinary,office,email]});
  await tick();
  const [[files,warning]]=batches;
  assert.equal(files.length,3);
  assert.match(files[0].name,/\.msg$/);
  assert.deepEqual(new Uint8Array(await files[0].arrayBuffer()),bytes);
  assert.equal(files[1],ordinary);
  assert.match(files[2].name,/\.eml$/);
  assert.equal(await files[2].text(),source);
  assert.match(warning,/Skipped 1/);
});

test('Unknown files need structured email headers. Never import shortcuts or text snippets',async()=>{
  const {send,batches,notes}=fixture();
  send('drop',{files:[
    new File([source],'page.webloc'),new File([source],'link.url'),new File([source],'note.txt'),
    new File([source],'Subject',{type:'text/html'}),new File([source],'',{type:'text/plain'}),
    new File(['<html>\n'+source],'Unknown'),new File(['Subject: only a title\n\nhello'],'Unknown'),
    new File(['From: sender@example.invalid\n\nhello'],'Unknown')
  ]});
  await tick();
  assert.deepEqual(batches,[]);
  assert.match(notes[0][0],/No readable email/);
});

test('Pasting saved mail files shares the batch limits, leaves text and form controls alone',()=>{
  const {doc,batches,notes,remove}=fixture();
  const file=eml('file');
  function paste(files){
    const e=Object.assign(new Event('paste',{cancelable:true}),{clipboardData:{
      files,types:[rfcType,'text/plain'],getData(){assert.fail('never read clipboard text')}
    }});
    doc.dispatchEvent(e);
    return e.defaultPrevented;
  }
  assert(!paste([]));
  assert(!paste([new File(['img'],'image.png')]));
  doc.closest=()=>({});
  assert(!paste([file]));
  doc.closest=()=>null;
  assert(paste(Array(51).fill(file)));
  assert.match(notes[0][0],/50/);
  assert(paste([file]));
  assert.deepEqual(batches,[[[file],'']]);
  remove();
  assert(!paste([file]));
});

test('A link-only drag can reach the save instructions without opening the URL',()=>{
  const {send,notes}=fixture();
  const link={effectAllowed:'link',types:['text/uri-list'],getData:()=>assert.fail()};
  send('dragover',link);
  assert.equal(link.dropEffect,'link');
  assert(send('drop',link).defaultPrevented);
  assert.match(notes[0][0],/link or title/);
});
