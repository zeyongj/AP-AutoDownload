// Provision four independent managed seats outside the repository. Server
// configuration contains only verifiers and per-seat encrypted grants.
import {createCipheriv, createHash, hkdfSync, randomBytes} from 'node:crypto';
import {mkdirSync, readFileSync, realpathSync, writeFileSync} from 'node:fs';
import {dirname, join, resolve, sep} from 'node:path';
import {fileURLToPath} from 'node:url';

const root = realpathSync(fileURLToPath(new URL('..',import.meta.url)));
const [base, folder, option, extra] = process.argv.slice(2);
if (!base?.endsWith('.scanner') || !folder || (option && option !== '--config') || extra)
  throw Error('Usage: node tools/create_team.mjs PRIVATE.scanner NEW_DIRECTORY [--config]');
const dir = resolve(folder);
function outside(path) {
  if ((realpathSync(path)+sep).startsWith(root+sep)) throw Error('Use private storage outside the checkout');
}
outside(base);
outside(option ? dir : dirname(dir));
function check(data, format) {
  const value = JSON.parse(data);
  if (value.format !== format || !/^[a-f0-9]{64}$/.test(value.secret)) throw Error('Unexpected access file');
  return value;
}
const source = readFileSync(base);
const {screen} = check(source,'Auto Download Scanner 1');
if (!Array.isArray(screen?.keys) || !Array.isArray(screen?.sizes)) throw Error('Invalid screening configuration');
const paths = ['Scanner-1','Scanner-2','Scanner-3','General'].map(name=>join(dir,name+'.scanner'));
const owner = join(dir,'Owner.supervisor');
const managed = 'Auto Download Scanner 2', manager = 'Auto Download Owner 1';
const derive = (key,info)=>Buffer.from(hkdfSync('sha256',key,'Auto Download pilot 1',info,32));
const verifier = (key,role)=>createHash('sha256').update(derive(key,'totals-'+role+'-v1').toString('hex')).digest('hex');

if (!option) {
  // Refuse to replace even one existing file during a repeated invocation.
  mkdirSync(dir,{mode:0o700});
  const issue = (path,format,fields={})=>writeFileSync(path,
    JSON.stringify({format,secret:randomBytes(32).toString('hex'),...fields}),{flag:'wx',mode:0o600});
  paths.forEach((path,i)=>issue(path,managed,{id:i+1,screen}));
  issue(owner,manager);
  console.log('Issued four managed Scanner files and one Owner file. Distribute separately.');
} else {
  // Only the component keys are common. Neither the original file nor
  // its reporting and archive keys are in a managed Scanner grant.
  const material = Buffer.concat(['app','engine','pdf','ocr'].map(name=>derive(source,'component-v1-'+name)));
  const seats = paths.map((path,index)=>{
    outside(path);
    const raw = readFileSync(path);
    const {id} = check(raw,managed);
    if (id!==index+1) throw Error('Seat assignment mismatch');
    const iv = randomBytes(12);
    const cipher = createCipheriv('aes-256-gcm',derive(raw,'grant-v2-'+id),iv);
    const grant = Buffer.concat([iv,cipher.update(material),cipher.final(),cipher.getAuthTag()]);
    return {id,hash:verifier(raw,'write'),grant:grant.toString('base64')};
  });
  outside(owner);
  const raw = readFileSync(owner);
  check(raw,manager);
  // Pipe directly into the deployment secret manager. Never publish this output.
  console.log(JSON.stringify({AP_OWNER_HASH:verifier(raw,'owner'),AP_SEATS:JSON.stringify(seats)}));
}
