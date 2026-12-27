// Local, short-lived review copies. Never pass a result to the filing ledger.
import {digest,needsCopy} from './ledger.js';
import {eligibleEmail} from './drop.js';

const limit=128*1024**2;
const fail=code=>{throw Object.assign(Error('Copy unavailable'),{code})};
export function hold(row){
  return ['bank','payroll','restrictedPDF','interactivePDF'].includes(row.reason)?row.reason:'';
}

export function copies(vault){
  // Replacing a row invalidates its copy, even if its ID is unchanged.
  const cache=new Map();
  const current=row=>vault.rows.includes(row)&&needsCopy(row)&&!hold(row);
  const get=row=>current(row)?cache.get(row):undefined;
  async function make(row,file,run){
    if(!current(row))fail(hold(row)||'mismatch');
    if(get(row))return get(row);
    if(!eligibleEmail(file))fail('original');
    const bytes=new Uint8Array(await file.arrayBuffer());
    if(await digest(bytes)!==row.hash||!current(row))fail('mismatch');
    const result=await run(bytes,true,null,null,null,true);
    if(!current(row))fail('mismatch');
    if(!result?.bytes?.length||!Number.isInteger(result.pages)||result.pages<1)fail('INCOMPLETE');
    if(result.bytes.length>limit)fail('LIMIT');
    const copy={name:'EXPRESS_REVIEW_'+row.hash.slice(0,16)+'.pdf',bytes:result.bytes};
    cache.set(row,copy);
    let size=0,n=0;
    for(const [key,item] of [...cache].reverse()){
      size+=item.bytes.length;
      if(!current(key)||++n>50||size>limit)cache.delete(key);
    }
    return copy;
  }
  // A file picker can select a folder's worth of old mail. No fallback by
  // filename, subject, or position. Never send unrelated files to ingest().
  async function match(files,rows,remember){
    const pending=new Map(rows.filter(current).map(row=>[row.hash,row]));
    const found=new Map();
    for(const file of files){
      if(!eligibleEmail(file))continue;
      try{
        const row=pending.get(await digest(await file.arrayBuffer()));
        if(row&&current(row)){remember(row.id,file);found.set(row,file)}
      }catch{/* An unreadable original counts as unmatched. */}
    }
    return found;
  }
  return {get,make,match,clear:()=>cache.clear()};
}

// PDF streams are already compressed. Use bounded, stored ZIP entries so a
// batch needs just one download and no extra libraries, workers or services.
const crcTable=Uint32Array.from({length:256},(_,i)=>{
  for(let b=0;b<8;b++)i=(i>>>1)^((i&1)?0xedb88320:0);
  return i;
});
export function zipCopies(files){
  if(!files.length||files.length>50)fail('LIMIT');
  const data=[],directory=[],seen=new Set();
  let offset=0,size=0;
  for(const {name,bytes} of files){
    if(!/^EXPRESS_REVIEW_[a-f0-9]{16}\.pdf$/.test(name)||seen.has(name)||!bytes.length)fail('invalid');
    seen.add(name);
    if(offset+bytes.length>limit+8192)fail('LIMIT');
    const filename=new TextEncoder().encode(name);
    let crc=0xffffffff;
    for(const b of bytes)crc=(crc>>>8)^crcTable[(crc^b)&255];
    const header=new DataView(new ArrayBuffer(30));
    header.setUint32(0,0x04034b50,true);
    header.setUint16(4,20,true);
    header.setUint16(12,33,true); // Fixed 1980-01-01, no message metadata
    header.setUint32(14,~crc,true);
    header.setUint32(18,bytes.length,true);
    header.setUint32(22,bytes.length,true);
    header.setUint16(26,filename.length,true);
    const entry=new DataView(new ArrayBuffer(46));
    entry.setUint32(0,0x02014b50,true);
    entry.setUint16(4,20,true);
    new Uint8Array(entry.buffer,6,26).set(new Uint8Array(header.buffer,4));
    entry.setUint32(42,offset,true);
    data.push(header,filename,bytes);
    directory.push(entry,filename);
    offset+=30+filename.length+bytes.length;
    size+=46+filename.length;
  }
  const end=new DataView(new ArrayBuffer(22));
  end.setUint32(0,0x06054b50,true);
  end.setUint16(8,files.length,true);
  end.setUint16(10,files.length,true);
  end.setUint32(12,size,true);
  end.setUint32(16,offset,true);
  return new Blob([...data,...directory,end],{type:'application/zip'});
}
