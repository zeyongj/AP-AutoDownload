"""Build an offline Auto Download demo from the allow-listed fictional inbox.

Run python docs/build_demo.py after changing the UI or fixtures. All processing
takes place in a disposable ledger with PDF generation on and OCR off. The HTML
replays the local API in English and Chinese without a backend or browser storage.
"""
import hashlib
import json
from pathlib import Path
import re
import sys
import tempfile
import types

DOCS = Path(__file__).resolve().parent
ROOT = DOCS.parent
sys.path.insert(0, str(ROOT))

import app, i18n  # noqa: E402
from store import Trial  # noqa: E402

DEMO_OUT = 'AP-AutoDownload/test'
SEARCH = ('Auto Download offline demo. Run 26 fictional accounts payable emails, check dashboard totals, '
          'review invoice exceptions and browse the generated PDFs in English or Chinese.')
NOTES = {
    'en': {'banner': 'Demo · 26 fictional emails · PDF generation on, OCR off · No mailbox or file access',
           'off': 'This action is disabled in the demo. In the local app it would {0}.',
           'graph': 'sign in to Microsoft 365 and read the selected mailbox',
           'auto': 'sign in and read the mailbox on a timer',
           'publish': 'create the PDF for this invoice after your check',
           'hold': 'record that this email is held for review',
           'open': 'open the PDF folder on this computer',
           'import': 'read your own .eml files. In the demo, use Run samples',
           'stop': 'close the program. In the demo, just close the tab',
           'unavailable': 'This item is unavailable in the demo.',
           'repo': 'Source and download'},
    'zh': {'banner': '演示版 · 26 封虚构邮件 · 已开启 PDF 生成，已关闭 OCR · 不访问邮箱或本地文件',
           'off': '演示版里这个操作已关闭。在本地程序里，它会{0}。',
           'graph': '登录 Microsoft 365 并读取选定邮箱',
           'auto': '登录并按间隔定时读取邮箱',
           'publish': '在你核对后生成这张发票的 PDF',
           'hold': '记录这封邮件暂缓处理',
           'open': '打开本机的 PDF 文件夹',
           'import': '读取你自己的 .eml 文件。演示版请点“运行样本”',
           'stop': '关闭程序。演示版直接关掉网页即可',
           'unavailable': '演示版中没有这项内容。',
           'repo': '源代码与下载'},
}


def scrub(value, roots):
    """Replace temporary paths, including resolved macOS aliases and Windows paths."""
    text = json.dumps(value, ensure_ascii=False)
    forms = {json.dumps(str(p), ensure_ascii=False)[1:-1] for root in roots for p in (root, root.resolve())}
    for path in sorted(forms, key=len, reverse=True):
        text = text.replace(path, DEMO_OUT)
    return json.loads(text)


# Pin the byte-exact fictional inbox. Refuse even a known filename if replaced.
FIXTURES = 'd3bba0dfefa71cec2f1ff96e6915d5d3bde331b104751b091cda648f29d8a58a'


def record():
    payload = b''.join(hashlib.sha256(p.read_bytes()).digest() for p in app.all_examples())
    if hashlib.sha256(payload).hexdigest() != FIXTURES:
        raise ValueError('Review and re-pin changed fictional messages before building the public demo.')
    # Each JPEG is embedded only once, even when it occurs in two PDFs or source attachments.
    images, source_pages, pdf_pages = {}, {}, {}

    def image_id(result):
        return images.setdefault(result['image'], len(images))

    with tempfile.TemporaryDirectory() as tmp:
        out, state = Path(tmp) / 'out', Path(tmp) / 'state'
        trial = Trial(out, state)
        server = types.SimpleNamespace(trial=trial, auto=None, auto_paused='', auto_last=None, auto_runs=0)

        def call(path, **arg):
            return app.api(server, path, json.dumps(arg).encode(), {})

        def snapshot(suffix):
            rec['history' + suffix] = call('/history')
            rec['dashboard' + suffix] = call('/dashboard')
            outputs = call('/outputs', search='', offset=0)
            while len(outputs['items']) < outputs['total']:
                more = call('/outputs', search='', offset=len(outputs['items']))
                if not more['items']:
                    raise RuntimeError('Missing output records in demo')
                outputs['items'].extend(more['items'])
            rec['outputs' + suffix] = outputs

        try:
            rec = {'info': dict(call('/info'), ocr=False, demo=True, session=[], settings={})}
            snapshot('Before')
            rec['samples'] = [call('/sample', index=i, auto=True, ocr=False)
                              for i in range(len(app.all_examples()))]
            snapshot('After')
            rec['infoAfter'] = dict(call('/info'), ocr=False, demo=True, settings={})
            rec['autoStatus'] = app.auto_status(server)
            for item in rec['outputsAfter']['items']:
                for page in range(1, item['pages'] + 1):
                    key = item['id']
                    pdf_pages[f'{key}:{page}'] = image_id(call('/pdf-page', id=key, page=page))
            if len(pdf_pages) != rec['dashboardAfter']['pages']:
                raise RuntimeError('The dashboard and PDF preview count disagree')
            rec['reopen'] = {}
            for report in rec['samples']:
                mid = report['mid']
                for page in report.get('pages') or []:
                    key = page['id']
                    source_pages[f'{mid}:{key}'] = image_id(call('/page', mid=mid, page=key))
                rec['reopen'][mid] = call('/reopen', mid=mid, ocr=False)
            rec = scrub(rec, [out, state, Path(trial.cache.name), Path(tmp)])
        finally:
            trial.close()
    data = {lang: i18n.localize(rec, lang) for lang in ('en', 'zh')}
    return data, {'images': list(images), 'source': source_pages, 'pdf': pdf_pages}


MOCK = r'''<script>
// Only the demo uses these in-memory preferences and recorded responses.
const demoStorage=(()=>{
  const mem=new Map();
  return {getItem:key=>mem.get(key)??null,setItem:(key,value)=>mem.set(key,String(value)),removeItem:key=>mem.delete(key)};
})();
(()=>{
const DATA=__DATA__, PAGES=__PAGES__, NOTES=__NOTES__;
const seen=new Set(), reopened=new Set();
const reply=(body,code=200)=>Promise.resolve(new Response(JSON.stringify(body),{status:code,headers:{'Content-Type':'application/json'}}));
const off=(l,what)=>reply({error:NOTES[l].off.replace('{0}',NOTES[l][what])},400);
window.fetch=(url,init={})=>{
  const path=String(url).replace(/^.*\//,''), h=init.headers||{}, l=(h['X-Lang']||'en').startsWith('zh')?'zh':'en';
  const d=DATA[l], ran=seen.size>0, missing=()=>reply({error:NOTES[l].unavailable},404);
  let arg={};
  try{if(typeof init.body==='string')arg=JSON.parse(init.body)}catch(e){return missing()}
  if(!arg||typeof arg!=='object')return missing();
  switch(path){
    case 'info': return reply(ran?{...d.infoAfter,session:d.infoAfter.session.map(r=>reopened.has(r.mid)?d.reopen[r.mid]:r)}:d.info);
    case 'auto-status': return reply(d.autoStatus);
    case 'read-status': return reply({running:false,kind:'',seq:0,text:'',outcome:null,message:'',autoState:d.autoStatus});
    case 'progress': return reply({text:''});
    case 'history': return reply(ran?d.historyAfter:d.historyBefore);
    case 'dashboard': return reply(ran?d.dashboardAfter:d.dashboardBefore);
    case 'outputs': {
      const {search='',offset=0}=arg;
      if(typeof search!=='string'||search.length>200||!Number.isInteger(offset)||offset<0||offset>1e9)return missing();
      const term=search.trim().toLowerCase();
      const items=(ran?d.outputsAfter:d.outputsBefore).items.filter(item=>item.name.toLowerCase().includes(term));
      return reply({total:items.length,items:items.slice(offset,offset+24),offset});
    }
    case 'roster': return reply({names:['Starvale, Morgan']});
    case 'sample': {
      if(!Number.isInteger(arg.index)||!d.samples[arg.index])return missing();
      const sample=d.samples[arg.index], repeated=seen.has(sample.mid);
      seen.add(sample.mid);
      return reply({...reopened.has(sample.mid)?d.reopen[sample.mid]:sample,repeated});
    }
    case 'reopen':
      if(!ran||!Object.hasOwn(d.reopen,arg.mid))return missing();
      reopened.add(arg.mid);
      return reply(d.reopen[arg.mid]);
    case 'page':
    case 'pdf-page': {
      const index=path==='page'?PAGES.source[arg.mid+':'+arg.page]:PAGES.pdf[arg.id+':'+arg.page];
      return ran&&Number.isInteger(index)?reply({image:PAGES.images[index]}):missing();
    }
    case 'graph': return off(l,'graph');
    case 'auto-start': return off(l,'auto');
    case 'auto-stop': return reply(d.autoStatus);
    case 'publish': return off(l,'publish');
    case 'hold': return off(l,'hold');
    case 'open': return off(l,'open');
    case 'import': return off(l,'import');
    case 'stop': return off(l,'stop');
  }
  return missing();
};
// Stop a drop before the real UI's handlers can inspect files.
for(const type of ['dragover','drop'])window.addEventListener(type,e=>{e.preventDefault();e.stopImmediatePropagation()},true);
document.addEventListener('DOMContentLoaded',()=>{
  const disabled='input[type=file], [data-i18n="pickFiles"], #auto, #ocr, #graph input, #graph select, #graphGo, #autoStartBtn, #autoStopBtn';
  document.querySelectorAll(disabled).forEach(el=>{
    el.disabled=true;
    if(el.id==='auto'||el.id==='ocr')el.checked=el.id==='auto';
  });
  const bar=document.createElement('div'), link=document.createElement('a');
  bar.id='demo-bar';
  bar.style.cssText='background:#153e44;color:#fff;font:13px/1.45 system-ui,sans-serif;padding:8px 14px;text-align:center';
  link.href='https://github.com/zeyongj/AP-AutoDownload';
  link.target='_blank';link.rel='noopener noreferrer';link.style.color='inherit';link.style.textDecoration='underline';
  const paint=()=>{
    const l=(document.documentElement.lang||'en').startsWith('zh')?'zh':'en';
    link.textContent=NOTES[l].repo;
    bar.replaceChildren(NOTES[l].banner+' · ',link);
  };
  paint();document.body.prepend(bar);
  new MutationObserver(paint).observe(document.documentElement,{attributes:true,attributeFilter:['lang']});
});
})();
</script>
'''


def script_data(obj):
    """Keep all sample text inside JSON, including literal closing script tags and line separators."""
    text = json.dumps(obj, ensure_ascii=False, allow_nan=False)
    return (text.replace('<', r'\u003c').replace('>', r'\u003e').replace('&', r'\u0026')
            .replace('\u2028', r'\u2028').replace('\u2029', r'\u2029'))


def build():
    data, pages = record()
    ui = (ROOT / 'ui.html').read_text(encoding='utf-8')
    marker = '<script>'
    assert ui.count(marker) == 1, 'ui.html should have one script block'
    # A local demo needs neither the app's session token nor its browser preferences.
    ui = re.sub(r'\b(?:sessionStorage|localStorage)\.', 'demoStorage.', ui)
    ui = ui.replace("history.replaceState(null,'','/')", 'void 0')
    values = {'DATA': script_data(data), 'NOTES': script_data(NOTES),
              'PAGES': script_data(pages).replace('/', r'\u002f')}
    mock = re.sub(r'__(DATA|NOTES|PAGES)__', lambda match: values[match[1]], MOCK)
    meta = ('<title>Auto Download demo</title>\n<meta name="description" content="' + SEARCH + '">\n'
            '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
            'img-src data:; font-src data:; style-src \'unsafe-inline\'; script-src \'unsafe-inline\'; '
            'connect-src \'none\'; form-action \'none\'; base-uri \'none\'">')
    ui = re.sub(r'<title>.*?</title>', lambda _: meta, ui, count=1)
    return ui.replace(marker, mock + marker, 1), pages


def main():
    page, pages = build()
    dest = DOCS / 'demo' / 'index.html'
    dest.parent.mkdir(exist_ok=True)
    dest.write_text(page, encoding='utf-8')
    print(f"wrote docs/demo/index.html ({dest.stat().st_size // 1024} KiB, "
          f"{len(pages['pdf'])} PDF pages, {len(pages['images'])} distinct images)")


if __name__ == '__main__':
    main()
