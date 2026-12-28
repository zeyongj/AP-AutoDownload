// Run after building a hosted release. Never read or print the private files.
import {readFileSync,readdirSync} from 'node:fs';
import assert from 'node:assert/strict';
import {gunzipSync} from 'node:zlib';
import {createHash} from 'node:crypto';

const read=name=>readFileSync(new URL('dist/'+name,import.meta.url));
const digest=(input,encoding)=>createHash('sha256').update(input).digest(encoding);
const html=read('index.html').toString();
const offline=read('offline.html').toString();
for(const page of [html,offline]){
  const script=page.match(/<script>([\s\S]+?)<\/script>/)[1];
  assert(page.includes("'sha256-"+digest(script,'base64')+"'"));
  assert.match(page,/<button [^>]*id="unlock"[^>]*>Choose \.scanner file<\/button>/);
  assert(!page.includes('<script src='));
  assert(!page.includes('__BOOT__'));
  const notices=gunzipSync(Buffer.from(page.match(/id="notices" data-gzip="([^"]+)"/)[1],'base64')).toString();
  for(const name of ['Pyodide','tesseract.js-core','pdf-lib/LICENSE','pdfjs-dist/LICENSE'])assert(notices.includes(name));
}
assert(Buffer.byteLength(html)<100000);
assert(offline.includes("connect-src 'none';"));
assert(!offline.includes('/api/totals'));
const files=readdirSync(new URL('dist/assets/',import.meta.url));
assert.equal(files.length,4);
const sizeOf=name=>read('assets/'+files.find(f=>f.startsWith(name+'-'))).length;
// Catch accidental re-bundling of the optional password reader.
assert(sizeOf('engine')<6800000, 'Startup bundle exceeds 6.8 MB');
assert(sizeOf('office')>0 && sizeOf('office')<2500000, 'Unexpected Office tool size');
for(const name of ['engine','pdf','ocr','office']){
  const file=files.find(f=>f.startsWith(name+'-'));
  const data=read('assets/'+file);
  const hash=digest(data,'hex');
  assert.equal(file,name+'-'+hash+'.bin');
  assert(html.includes(hash)&&html.includes(String(data.length)));
  assert(!html.includes('id="'+name+'Data"'));
  assert(offline.includes('id="'+name+'Data">'+data.toString('base64')+'</script>'));
}
console.log('Verified Scanner size, static labels, script hashes, components and offline copy.');
