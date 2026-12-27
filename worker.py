"""One constrained local conversion job per process. No network or email access."""
import json
from pathlib import Path
import sys
import io

def main():
    if sys.platform != 'win32':
        import resource
        resource.setrlimit(resource.RLIMIT_CPU,(100,105))
        resource.setrlimit(resource.RLIMIT_FSIZE,(140*1024**2,140*1024**2))
    from documents import analyze_mail, make_package, image_for_page
    path=Path(sys.argv[1])
    task=json.load(sys.stdin)
    op=task['op']
    try:
        if op=='read':
            result=analyze_mail((path/'mail.eml').read_bytes(),path,task['ocr'],task.get('express',False))
            (path/'report.json').write_text(json.dumps(result,ensure_ascii=False),'utf-8')
            return {}
        if op in ('review-copy','copy-check'):
            from documents import make_review_copy, parse_eml
            from pilot.protected import PasswordRequired
            from analyze import BANK_NOTICE
            try:
                raw=(path/'mail.eml').read_bytes()
                passwords=task.get('passwords',{})
                if op=='copy-check':
                    # Preflight only. Neither render a file nor write any parsed
                    # source, plaintext password or authorization to disk.
                    parse_eml(raw,global_copy=True,passwords=passwords)
                    return {}
                data,count,screen=make_review_copy(raw,path,passwords=passwords)
            except PasswordRequired as challenge:
                return {'challenge':dict(sha=challenge.sha,name=challenge.name,wrong=challenge.wrong)}
            except Exception as exc:
                # A skipped item may be listed in a shared ZIP. Never return
                # an exception from a parser, source data or a path there.
                if str(exc) in {BANK_NOTICE,'Word 或 Excel 文件未能完整转换，请核对原件。',
                               'HTML 正文未能完整排版，请核对原信。'}:
                    return {'error':str(exc)}
                return {'error':'无法完整读取邮件及附件，请检查格式、加密或损坏情况。'}
            (path/'screen.json').write_text(json.dumps(screen,ensure_ascii=False),'utf8')
            (path/'file.tmp').write_bytes(data)
            return {'count':count}
        if op=='output':
            from documents import pdfium, render
            with pdfium.PdfDocument(str(path/'verified.pdf')) as pdf:
                im=render(pdf,task['page']-1,width=1500)
                im.save(path/'preview.jpg','JPEG',quality=90)
            return {}
        report=json.loads((path/'report.json').read_text('utf-8'))
        if op=='build':
            data,count=make_package(report,path,task['invoice'],task['support'],task['body'])
            (path/'file.tmp').write_bytes(data)
            return {'count':count}
        if op=='preview':
            page=next(p for p in report['pages'] if p['id']==task['page'])
            im=image_for_page(path,page,1140)
            im.save(path/'preview.jpg','JPEG',quality=89)
            return {}
        return {'error':'未知操作'}
    except ValueError as exc:
        # Do not expose tracebacks, paths or input data.
        return {'error':str(exc)[:140] if any('\u4e00'<=x<='\u9fff' for x in str(exc)) else '格式或内容异常，请核对原邮件。'}
    except Exception:
        return {'error':'本地解析或转换失败。请核对文件、页面、磁盘及权限。'}

if __name__=='__main__':
    print(json.dumps(main()))
