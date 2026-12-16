// One explicit HTTPS path for both roles. Omit it for the offline Scanner.
import {build} from 'esbuild';
import {createHash} from 'node:crypto';
import {mkdirSync,readFileSync,writeFileSync} from 'node:fs';

export function servicePath(value=''){
  if(!value)return '';
  const url=new URL(value);
  if(url.protocol!=='https:'||value!==url.origin+'/api/totals')throw Error('Expected https://HOST/api/totals');
  return value;
}
export async function buildSupervisor(endpoint){
  const folder='../supervisor/';
  const read=name=>readFileSync(folder+name,'utf8');
  const result=await build({entryPoints:[folder+'app.js'],write:false,bundle:true,
    format:'iife',minify:true,target:'es2022',define:{__TOTALS_ENDPOINT__:JSON.stringify(endpoint)}});
  const source=result.outputFiles[0].text;
  if (/<\/script/i.test(source)) throw Error('Unsafe inline bundle');
  const hash=createHash('sha256').update(source).digest('base64');
  const html=read('index.html').replace('__SCRIPT__',()=>source).replace('__HASH__',hash)
    .replace('__CSS__',()=>read('style.css')).replace('__ENDPOINT__',endpoint);
  mkdirSync(folder+'dist',{recursive:true});
  writeFileSync(folder+'dist/index.html',html);
  console.log('Built Supervisor dashboard',Buffer.byteLength(html),'bytes');
}
