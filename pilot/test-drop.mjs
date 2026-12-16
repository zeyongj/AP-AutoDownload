import test from 'node:test';
import assert from 'node:assert/strict';
import {installDrop} from './drop.js';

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
  return {doc,send,hover,batches,notes,remove,busy:()=>{enabled=false}};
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

test('Item fallback ignores URL strings and reports unreadable or non-EML items',()=>{
  const {send,batches,notes}=fixture();
  const a=eml('first'),b=eml('last');
  const link={kind:'string',getAsString(){assert.fail('do not read links')}};
  const bad={kind:'file',getAsFile(){throw Error('unavailable')}};
  send('drop',{files:[],items:[link,item(a),bad,item(null),item(new File(['x'],'mail.msg')),item(b)]});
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

test('Links, empty Outlook drags and .msg files explain how to export without navigating',()=>{
  const {send,batches,notes}=fixture({zh:true});
  for(const data of [{types:['text/uri-list']},{files:[]},{files:[new File(['x'],'one.msg')]}]){
    assert(send('drop',data).defaultPrevented);
  }
  assert.equal(batches.length,0);
  assert.equal(notes.length,3);
  for(const [message,bad] of notes){
    assert.match(message,/导出为 \.eml/);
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
