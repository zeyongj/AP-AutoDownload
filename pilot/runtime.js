// All Python resources arrive inside the application. No package downloads at runtime.
let engine, evaluateMail;
const decode = text => Uint8Array.from(atob(text), c => c.charCodeAt(0));
async function start({resources, sources, screen}) {
  self.fetch = async input => {
    const name = String(input).split('/').pop();
    if (!['pyodide.asm.wasm', 'python_stdlib.zip'].includes(name)) throw Error('offline');
    return new Response(decode(resources[name]), {headers:{'Content-Type':
        name.endsWith('.wasm') ? 'application/wasm' : 'application/zip'}});
  };
  engine = await loadPyodide({indexURL:'https://offline.invalid/', lockFileContents:resources.lock,
                             stdout:()=>{}, stderr:()=>{}});
  for(const [name,source] of Object.entries(sources))engine.FS.writeFile(name,source);
  engine.globals.set('config_json', JSON.stringify(screen));
  evaluateMail = engine.runPython(`
import json
from bridge import copy_plan, parse_eml, plan
from screen import held
screen_config = json.loads(config_json)
def dispatch(op, arg):
    if op in ('parse', 'copy-parse'):
        return json.dumps(parse_eml(bytes(arg.to_py()), global_copy=op == 'copy-parse'), ensure_ascii=False)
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
    const answer=JSON.parse(evaluateMail(op,arg));
    self.postMessage({ok:true,answer});
  } catch(e) {
    // Never forward raw tracebacks, original mail, or names to the document.
    self.postMessage({ok:false,reason:op==='init'?'engine':'invalid'});
  }
};
