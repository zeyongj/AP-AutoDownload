// Only sealed application resources reach this worker. Pyodide never uses
// external package hosts, including when the optional Office reader starts.
let engine, evaluateMail, wheels;
function decode(text){
  if(Uint8Array.fromBase64)return Uint8Array.fromBase64(text);
  const raw=atob(text), bytes=new Uint8Array(raw.length);
  for(let i=0;i<raw.length;i++)bytes[i]=raw.charCodeAt(i);
  return bytes;
}
function mountPython(packages){
  for(const [name,data] of Object.entries(packages)){
    if(!name.startsWith('olefile-')&&!name.startsWith('msoffcrypto_tool-'))continue;
    engine.FS.writeFile(name,decode(data));
    engine.runPython('import sys; sys.path.insert(0,'+JSON.stringify(name)+')');
  }
}
async function start({resources, sources, screen}) {
  wheels=resources.wheels;
  self.fetch = async input => {
    const name = String(input).split('/').pop();
    if (Object.hasOwn(resources.wheels,name)) return new Response(decode(resources.wheels[name]));
    if (!['pyodide.asm.wasm', 'python_stdlib.zip'].includes(name)) throw Error('offline');
    return new Response(decode(resources[name]), {headers:{'Content-Type':
        name.endsWith('.wasm') ? 'application/wasm' : 'application/zip'}});
  };
  engine = await loadPyodide({indexURL:'https://offline.invalid/', packageBaseUrl:'https://offline.invalid/', lockFileContents:resources.lock,
                             stdout:()=>{}, stderr:()=>{}});
  for(const [name,source] of Object.entries(sources))engine.FS.writeFile(name,source);
  mountPython(wheels);
  engine.globals.set('config_json', JSON.stringify(screen));
  evaluateMail = engine.runPython(`
import json
from bridge import copy_plan, parse_eml, plan
from screen import held
from protected import PasswordRequired
screen_config = json.loads(config_json)
def dispatch(op, arg):
    if op in ('parse', 'copy-parse'):
        arg = arg.to_py()
        copy = op == 'copy-parse'
        passwords = {} if copy else None
        if copy and isinstance(arg, dict):
            passwords, arg = arg['passwords'], arg['bytes']
        try:
            result = parse_eml(bytes(arg), global_copy=copy, passwords=passwords, browser=True)
        except PasswordRequired as request:
            result = dict(passwordRequired=dict(sha=request.sha, name=request.name, wrong=request.wrong))
        return json.dumps(result, ensure_ascii=False)
    mail, pages, express = json.loads(arg)
    result = copy_plan(mail, pages) if op == 'copy-plan' else plan(mail, pages, express)
    if held(mail, pages, screen_config):
        result.pop('review', None)
        result.update(status='review', reason='payroll', plans=[])
    return json.dumps(result, ensure_ascii=False)
dispatch
`);
}
self.onmessage = async ({data:{op,arg}}) => {
  try {
    if(op === 'init'){await start(arg); self.postMessage({ok:true});return}
    if(op==='office-init'){
      Object.assign(wheels,arg);
      mountPython(arg);
      await engine.loadPackage('cryptography');
      self.postMessage({ok:true});
      return;
    }
    const answer=JSON.parse(evaluateMail(op,arg));
    self.postMessage({ok:true,answer});
  } catch(e) {
    // Never forward raw tracebacks, original mail, or names to the document.
    self.postMessage({ok:false,reason:op==='init'?'engine':'invalid'});
  }
};
