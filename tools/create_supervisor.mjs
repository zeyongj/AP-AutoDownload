// Issue a portable read-only credential. Never print either credential or a bearer token.
import {readFileSync,writeFileSync,realpathSync} from 'node:fs';
import {resolve,dirname,sep} from 'node:path';
import {fileURLToPath} from 'node:url';
import {randomBytes,createHash,hkdfSync} from 'node:crypto';
const root = realpathSync(fileURLToPath(new URL('..',import.meta.url)));
const [scanner, supervisor, flag] = process.argv.slice(2);
if (!scanner?.endsWith('.scanner') || !supervisor?.endsWith('.supervisor') || (flag && flag!=='--hashes'))
  throw Error('Usage: node tools/create_supervisor.mjs PRIVATE.scanner NEW.supervisor [--hashes]');
for (const path of [scanner, supervisor]) {
  if ((realpathSync(dirname(resolve(path)))+sep).startsWith(root+sep))
    throw Error('Keep both files outside the checkout');
}
const bytes=readFileSync(scanner);
if(JSON.parse(bytes).format!=='Auto Download Scanner 1')throw Error('Invalid Scanner file');
if(!flag){
  writeFileSync(supervisor,JSON.stringify({format:'Auto Download Supervisor 1',secret:randomBytes(32).toString('hex')}),
    {flag:'wx',mode:0o600});
  console.log('Supervisor file created. Deliver separately to the supervisor.');
}else{
  const read=readFileSync(supervisor);
  if(JSON.parse(read).format!=='Auto Download Supervisor 1') throw Error('Invalid Supervisor file');
  function verifier(data,role){
    const token=Buffer.from(hkdfSync('sha256',data,'Auto Download pilot 1','totals-'+role+'-v1',32)).toString('hex');
    return createHash('sha256').update(token).digest('hex');
  }
  console.log(JSON.stringify({AP_WRITE_HASH:verifier(bytes,'write'),AP_READ_HASH:verifier(read,'read')}));
}
