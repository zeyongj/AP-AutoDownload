"""Build docs/demo/index.html: a click-through demo of the program that runs in any browser.

Usage:  python docs/build_demo.py

It runs the six fictional sample emails through the real program once, records
what the program answered (in English and Chinese), and saves a copy of the
interface that replays those answers. The demo has no server: it cannot read
a mailbox, sign in, save files or send anything. Everything in it is fictional.
"""
import json, re, sys, tempfile, types
from pathlib import Path

DOCS = Path(__file__).resolve().parent
ROOT = DOCS.parent
sys.path.insert(0, str(ROOT))

import app, i18n  # noqa: E402
from store import Trial  # noqa: E402

DEMO_OUT = 'AP-AutoDownload/试用PDF'
SEARCH = ('Click-through demo of AP AutoDownload, a read-only accounts payable email tool. Run six fictional '
          'sample emails, see invoices split into PDFs, review emails and switch between English and Chinese. '
          'A local web app screen with import, review and history tabs.')
NOTES = {
    'en': {'banner': 'Demo · six fictional emails · runs in your browser only. Nothing is read, saved or sent.',
           'off': 'This button is turned off in the demo. In the real program it would {0}.',
           'graph': 'sign in to Microsoft 365 and read the shared AP mailbox',
           'auto': 'sign in and read the mailbox on a timer',
           'publish': 'create the PDF for this invoice after your check',
           'hold': 'record that this email is held for review',
           'open': 'open the PDF folder on this computer',
           'import': 'read your own .eml files. In the demo, use Run samples',
           'stop': 'close the program. In the demo, just close the tab',
           'repo': 'Source and download'},
    'zh': {'banner': '演示版 · 6 封虚构邮件 · 只在你的浏览器里运行，不读取、不保存、不发送任何东西。',
           'off': '演示版里这个按钮已关闭。在真实程序里，它会{0}。',
           'graph': '登录 Microsoft 365 并读取共享 AP 邮箱',
           'auto': '登录并按间隔定时读取邮箱',
           'publish': '在你核对后生成这张发票的 PDF',
           'hold': '记录这封邮件暂缓处理',
           'open': '打开本机的 PDF 文件夹',
           'import': '读取你自己的 .eml 文件。演示版请点“运行样本”',
           'stop': '关闭程序。演示版直接关掉网页即可',
           'repo': '源代码与下载'},
}


def scrub(value, roots):
    """Replace temporary folder paths with a neutral demo path."""
    text = json.dumps(value, ensure_ascii=False)
    for root in roots:
        for form in {str(root), str(root).replace('\\', '\\\\')}:
            text = text.replace(form, DEMO_OUT)
    return json.loads(text)


def record():
    with tempfile.TemporaryDirectory() as tmp:
        out, state = Path(tmp) / 'out', Path(tmp) / 'state'
        trial = Trial(out, state)
        server = types.SimpleNamespace(trial=trial, auto=None, auto_paused='', auto_last=None, auto_runs=0)
        try:
            call = lambda path, arg: app.api(server, path, json.dumps(arg).encode(), {})
            rec = {'info': call('/info', {}), 'historyBefore': call('/history', {})}
            rec['info'].update(ocr=False, session=[], settings={})
            rec['samples'] = [call('/sample', {'index': i, 'auto': True, 'ocr': False})
                              for i in range(len(app.examples()))]
            rec['historyAfter'] = call('/history', {})
            rec['infoAfter'] = dict(call('/info', {}), ocr=False, settings={})
            rec['reopen'], rec['pages'] = {}, {}
            for r in rec['samples']:
                mid = r['mid']
                rec['reopen'][mid] = call('/reopen', {'mid': mid, 'ocr': False})
                for page in r.get('pages') or []:
                    rec['pages'][f"{mid}:{page['id']}"] = call('/page', {'mid': mid, 'page': page['id']})
            rec['autoStatus'] = app.auto_status(server)
        finally:
            trial.close()
        rec = scrub(rec, [out.resolve(), out, state.resolve(), state, Path(tmp).resolve(), Path(tmp)])
    pages = rec.pop('pages')
    data = {lang: i18n.localize(rec, lang) for lang in ('en', 'zh')}
    return data, pages


MOCK = r'''<script>
// Demo only: no server. The answers below were recorded from the real program on fictional samples.
(()=>{
// Some viewers block browser storage; fall back to memory so the page still works.
try{sessionStorage.setItem('ap-demo-probe','1')}catch(e){
  const mem={};const store={getItem:k=>k in mem?mem[k]:null,setItem:(k,v)=>{mem[k]=String(v)},removeItem:k=>{delete mem[k]}};
  for(const name of ['sessionStorage','localStorage']){try{Object.defineProperty(window,name,{value:store,configurable:true})}catch(e2){}}
}
const DATA=__DATA__, PAGES=__PAGES__, NOTES=__NOTES__;
location.hash='#demo';
let ran=sessionStorage.getItem('ap-demo-ran')==='1';
const lang=h=>(h['X-Lang']||'en').startsWith('zh')?'zh':'en';
const reply=(body,code=200)=>Promise.resolve(new Response(JSON.stringify(body),{status:code,headers:{'Content-Type':'application/json'}}));
const off=(l,what)=>reply({error:NOTES[l].off.replace('{0}',NOTES[l][what])},400);
window.fetch=(url,init={})=>{
  const path=String(url).replace(/^.*\//,''), h=init.headers||{}, l=lang(h), d=DATA[l];
  let arg={}; try{arg=typeof init.body==='string'?JSON.parse(init.body):{}}catch(e){}
  switch(path){
    case 'info': return reply(ran?d.infoAfter:d.info);
    case 'auto-status': return reply(d.autoStatus);
    case 'read-status': return reply({running:false,kind:'',seq:0,text:'',outcome:null,message:'',autoState:d.autoStatus});
    case 'progress': return reply({text:''});
    case 'history': return reply(ran?d.historyAfter:d.historyBefore);
    case 'sample': ran=true; sessionStorage.setItem('ap-demo-ran','1'); return reply(d.samples[arg.index]||{error:'?'});
    case 'reopen': return reply(d.reopen[arg.mid]||{error:'?'});
    case 'page': return reply(PAGES[arg.mid+':'+arg.page]||{error:'?'});
    case 'graph': return off(l,'graph');
    case 'auto-start': return off(l,'auto');
    case 'auto-stop': return reply(d.autoStatus);
    case 'publish': return off(l,'publish');
    case 'hold': return off(l,'hold');
    case 'open': return off(l,'open');
    case 'import': return off(l,'import');
    case 'stop': return off(l,'stop');
  }
  return reply({error:'?'},404);
};
document.addEventListener('DOMContentLoaded',()=>{
  const bar=document.createElement('div');
  bar.id='demo-bar';
  bar.style.cssText='position:sticky;top:0;z-index:50;background:#1f4e79;color:#fff;font:13px/1.4 system-ui,sans-serif;padding:7px 14px;text-align:center';
  const paint=()=>{const l=(document.documentElement.lang||'en').startsWith('zh')?'zh':'en';
    bar.innerHTML=NOTES[l].banner+' · <a style="color:#fff" href="https://github.com/zeyongj/AP-AutoDownload" target="_blank" rel="noopener">'+NOTES[l].repo+'</a>';};
  paint(); document.body.prepend(bar);
  new MutationObserver(paint).observe(document.documentElement,{attributes:true,attributeFilter:['lang']});
});
})();
</script>
'''


def main():
    data, pages = record()
    ui = (ROOT / 'ui.html').read_text(encoding='utf-8')
    mock = (MOCK.replace('__DATA__', json.dumps(data, ensure_ascii=False))
                .replace('__PAGES__', json.dumps(pages))
                .replace('__NOTES__', json.dumps(NOTES, ensure_ascii=False)))
    marker = '<script>'
    assert ui.count(marker) == 1, 'ui.html should have one script block'
    page = ui.replace(marker, mock + marker, 1)
    old = "history.replaceState(null,'','/')"
    assert page.count(old) == 1, 'ui.html changed: update the demo builder'
    # The demo is not served from the site root, so keep its own address.
    page = page.replace(old, "(()=>{try{history.replaceState(null,'',location.pathname+location.search)}catch(e){}})()", 1)
    page = re.sub(r'<title>(.*?)</title>', lambda m: '<title>AP AutoDownload demo</title>\n<meta name="claude:search" content="'
                  + SEARCH + '">', page, count=1)
    dest = DOCS / 'demo' / 'index.html'
    dest.parent.mkdir(exist_ok=True)
    dest.write_text(page, encoding='utf-8')
    print(f'wrote docs/demo/index.html ({dest.stat().st_size // 1024} KiB, {len(pages)} page images)')


if __name__ == '__main__':
    main()
