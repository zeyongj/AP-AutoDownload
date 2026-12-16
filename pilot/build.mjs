// Build a self-contained, encrypted pilot in dist/. No EMLs, ledger or key in this output.
import {servicePath,buildSupervisor} from './build-live.mjs';
import { build } from 'esbuild';
import { readdirSync, readFileSync, writeFileSync, mkdirSync, realpathSync } from 'node:fs';
import { dirname, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createHash, createCipheriv, randomBytes, hkdfSync } from 'node:crypto';
import { gzipSync } from 'node:zlib';

process.chdir(dirname(fileURLToPath(import.meta.url)));
const endpoint = servicePath(process.argv[3]);
const read = path=>readFileSync(path,'utf8');
const keyPath = realpathSync(process.argv[2] || '');
if(keyPath.startsWith(realpathSync('..')+sep)||!keyPath.endsWith('.scanner'))throw Error('Use a private key file outside this checkout');
const key = readFileSync(keyPath);
if(JSON.parse(key).format!=='Auto Download Scanner 1')throw Error('Invalid Scanner key');
const py='node_modules/pyodide/';
const sources = Object.fromEntries(['../analyze.py','../claims.py','../payroll.py','screen.py','bridge.py']
  .map(file=>[file.split('/').pop(),read(file)]));
const resources={lock:JSON.parse(read(py+'pyodide-lock.json'))};
for(const name of ['pyodide.asm.wasm','python_stdlib.zip'])resources[name]=readFileSync(py+name).toString('base64');
const maps='node_modules/pdfjs-dist/cmaps/';
const cmaps=Object.fromEntries(readdirSync(maps).filter(f=>f.endsWith('.bcmap'))
  .map(f=>[f,readFileSync(maps+f).toString('base64')]));
const js=await build({define:{__TOTALS_ENDPOINT__:JSON.stringify(endpoint),__OFFLINE_CMAPS__:JSON.stringify(cmaps)},entryPoints:['app.js'],write:false,bundle:true,loader:{'.wasm':'binary'},minify:true,format:'esm',target:'es2022',legalComments:'inline'});
const payload={app:js.outputFiles[0].text,
  worker:[py+'pyodide.js',py+'pyodide.asm.js','runtime.js'].map(f=>read(f).replace(/^\/\/# sourceMappingURL=.*$/gm,'')).join('\n;\n'),
  pdf:read('node_modules/pdfjs-dist/build/pdf.worker.min.mjs').replace(/^\/\/# sourceMappingURL=.*$/gm,''),
  resources,sources};
const buffer=gzipSync(JSON.stringify(payload),{level:8});
const iv=randomBytes(12);
const cipher=createCipheriv('aes-256-gcm',hkdfSync('sha256',key,'Auto Download pilot 1','bundle',32),iv);
const blob=Buffer.concat([iv,cipher.update(buffer),cipher.final(),cipher.getAuthTag()]).toString('base64');
const boot=read('unlock.js');
const hash=createHash('sha256').update(boot).digest('base64');
const noticeFiles=['pdfjs-dist/LICENSE','pdfjs-dist/cmaps/LICENSE','pdf-lib/LICENSE.md',
  '@pdf-lib/standard-fonts/LICENSE.md','@pdf-lib/upng/LICENSE','pako/LICENSE','tslib/LICENSE.txt',
  ...['JBIG2','OPENJPEG','PDFJS_JBIG2','PDFJS_OPENJPEG'].map(k=>'pdfjs-dist/wasm/LICENSE_'+k)];
const notices=['Pyodide 0.29.3 · Mozilla Public License 2.0 · https://github.com/pyodide/pyodide/tree/0.29.3',
  'Python Software Foundation · https://docs.python.org/3/license.html',
  ...noticeFiles.map(p=>p+'\n'+read('node_modules/'+p))].join('\n\n');
const html=read('index.html').replace('__NOTICES__',()=>notices.replaceAll('&','&amp;').replaceAll('<','&lt;')).replace('__CSS__',()=>read('style.css')).replace('__HASH__',hash)
  .replace('__BOOT__',()=>boot).replace('__BUNDLE__',blob)
  .replace("connect-src 'none';",endpoint?"connect-src "+endpoint+";":"connect-src 'none';");
mkdirSync('dist',{recursive:true});
writeFileSync('dist/index.html',html);
console.log('Built sealed scanner page',Buffer.byteLength(html),'bytes');
if(endpoint)await buildSupervisor(endpoint);
