// Build a small hosted entry page and a separate single-file offline copy.
// No EMLs, ledger or access file enter either output.
import {servicePath,buildSupervisor} from './build-live.mjs';
import {buildOCR,ocrNotices} from './ocr-build.mjs';
import {assetURL} from './assets.js';
import {build} from 'esbuild';
import {readdirSync,readFileSync,writeFileSync,mkdirSync,realpathSync,unlinkSync} from 'node:fs';
import {dirname,sep} from 'node:path';
import {fileURLToPath} from 'node:url';
import {createHash,createCipheriv,randomBytes,hkdfSync} from 'node:crypto';
import {gzipSync} from 'node:zlib';
import {execFileSync} from 'node:child_process';

process.chdir(dirname(fileURLToPath(import.meta.url)));
const endpoint=servicePath(process.argv[3]);
const base=process.argv[4];
if(base && (!endpoint || !base.endsWith('/') || new URL(base).protocol!=='https:' ||
    new URL(base).href!==base || /[?#;@'"]/.test(base)))throw Error('Expected HTTPS Scanner directory');
const read=path=>readFileSync(path,'utf8');
const keyPath=realpathSync(process.argv[2]||'');
if(keyPath.startsWith(realpathSync('..')+sep)||!keyPath.endsWith('.scanner'))throw Error('Use a private key file outside this checkout');
const key=readFileSync(keyPath);
if(JSON.parse(key).format!=='Auto Download Scanner 1')throw Error('Invalid Scanner key');

function seal(name, value, context) {
  const iv=randomBytes(12);
  const derived=hkdfSync('sha256',key,'Auto Download pilot 1','component-v1-'+name,32);
  const cipher=createCipheriv('aes-256-gcm',derived,iv);
  if(context)cipher.setAAD(Buffer.from(context));
  const bytes=gzipSync(JSON.stringify(value),{level:8});
  return Buffer.concat([iv,cipher.update(bytes),cipher.final(),cipher.getAuthTag()]);
}
async function compile(entry,define={},format='esm'){
  const js=await build({define,entryPoints:[entry],write:false,bundle:true,loader:{'.wasm':'binary'},
    minify:true,format,target:'es2022',legalComments:'inline',charset:'utf8'});
  return js.outputFiles[0].text;
}
const py='node_modules/pyodide/';
const sources=Object.fromEntries(['../analyze.py','../claims.py','../payroll.py','screen.py','outlook_msg.py','bridge.py',
  'office.py','docx.py','xlsx.py','rich_html.py','rich_layout.py','legacy.py','legacy_xls.py','protected.py']
  .map(file=>[file.split('/').pop(),read(file)]));
const office=JSON.parse(execFileSync(process.env.PYTHON||(process.platform==='win32'?'python':'python3'),
  ['build_office.py'],{maxBuffer:12*1024**2,encoding:'utf8'}));
// The small OLE reader identifies ordinary binary documents and protected
// containers before a prompt. Only the password reader needs the other wheels.
const wheels={},protectedWheels={};
for(const [file,data] of Object.entries(office.wheels)){
  (file.startsWith('olefile-')?wheels:protectedWheels)[file]=data;
}
if(Object.keys(wheels).length!==1 || !Object.keys(protectedWheels).some(n=>n.startsWith('msoffcrypto_tool-')))
  throw Error('Missing Office component');
const resources={wheels,lock:JSON.parse(read(py+'pyodide-lock.json'))};
for(const name of ['pyodide.asm.wasm','python_stdlib.zip'])resources[name]=readFileSync(py+name).toString('base64');
const maps='node_modules/pdfjs-dist/cmaps/';
const cmaps=Object.fromEntries(readdirSync(maps).filter(f=>f.endsWith('.bcmap'))
  .map(f=>[f,readFileSync(maps+f).toString('base64')]));
const workerSource=file=>read(file).replace(/^\/\/# sourceMappingURL=.*$/gm,'');
const components={
  ocr:seal('ocr',await buildOCR()),
  engine:seal('engine',{resources,sources,worker:[py+'pyodide.js',py+'pyodide.asm.js','runtime.js'].map(workerSource).join('\n;\n')}),
  // Current managed grants already authorize the engine. Bind this separate
  // payload to its own purpose without adding a new grant or changing seats.
  office:seal('engine',protectedWheels,'office-tools-v1'),
  pdf:seal('pdf',{render:await compile('render.js',{__OFFLINE_CMAPS__:JSON.stringify(cmaps)}),
    worker:workerSource('node_modules/pdfjs-dist/build/pdf.worker.min.mjs')})
};
const manifest={};
mkdirSync('dist/assets',{recursive:true});
for(const file of readdirSync('dist/assets')){
  if(/^(engine|pdf|ocr|office)-[a-f0-9]{64}\.bin$/.test(file))unlinkSync('dist/assets/'+file);
}
for(const [name,data] of Object.entries(components)){
  const hash=createHash('sha256').update(data).digest('hex');
  manifest[name]={hash,size:data.length};
  if(endpoint)writeFileSync('dist/assets/'+name+'-'+hash+'.bin',data);
}
const noticeFiles=['pdfjs-dist/LICENSE','pdfjs-dist/cmaps/LICENSE','pdf-lib/LICENSE.md',
  '@pdf-lib/standard-fonts/LICENSE.md','@pdf-lib/upng/LICENSE','pako/LICENSE','tslib/LICENSE.txt',
  ...['JBIG2','OPENJPEG','PDFJS_JBIG2','PDFJS_OPENJPEG'].map(k=>'pdfjs-dist/wasm/LICENSE_'+k)];
const notices=['Pyodide 0.29.3 · Mozilla Public License 2.0 · https://github.com/pyodide/pyodide/tree/0.29.3',
  'Python Software Foundation · https://docs.python.org/3/license.html',
  ocrNotices(),office.notices,
  ...noticeFiles.map(p=>p+'\n'+read('node_modules/'+p))].join('\n\n');
async function page(hosted){
  const app=seal('app',await compile('app.js',{__TOTALS_ENDPOINT__:JSON.stringify(hosted?endpoint:'')})).toString('base64');
  const boot=await compile('unlock.js',{__ASSETS__:JSON.stringify(hosted?manifest:null),__TOTALS_ENDPOINT__:JSON.stringify(hosted?endpoint:'')},'iife');
  if(/<\/script/i.test(boot))throw Error('Unsafe inline script');
  const hash=createHash('sha256').update(boot).digest('base64');
  const embedded=hosted?'':Object.entries(components).map(([name,data])=>
    '<script type="application/octet-stream" id="'+name+'Data">'+data.toString('base64')+'</script>').join('');
  let html=read('index.html').replace('__NOTICES__',()=>gzipSync(notices,{level:9}).toString('base64'))
    .replace('__CSS__',()=>read('style.css')).replace('__HASH__',hash)
    .replace('__BOOT__',()=>boot).replace('__BUNDLE__',app).replace('__EMBEDDED__',()=>embedded);
  if(hosted){
    const allowed=base?Object.entries(manifest).map(([name,spec])=>assetURL(base,name,spec.hash)).join(' '):"'self'";
    html=html.replace("connect-src 'none';",'connect-src '+allowed+' '+endpoint+';');
    if(Buffer.byteLength(html)>=100000)throw Error('Scanner entry exceeds 100 KB');
  }
  return html;
}
const offline=await page(false);
writeFileSync('dist/offline.html',offline);
const html=endpoint?await page(true):offline;
writeFileSync('dist/index.html',html);
console.log('Scanner HTML',Buffer.byteLength(html),'bytes. Components',Object.values(manifest).map(c=>c.size));
if(endpoint)await buildSupervisor(endpoint);
