"""Local-only AP trial. Source files are never opened for writing."""
import argparse
import base64
import hmac
import io
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import re
from pathlib import Path
import secrets
import shutil
import sys
import threading
import time
import webbrowser
import zipfile
from urllib.parse import quote
from team import SUPERVISOR, Team
from team_work import TeamError, TeamWorkspace

from store import HERE, Trial, Problem, MAX, needs_review, CopyPassword, check_passwords
import graph_reader
import i18n

VERSION='0.19.1'
CLI_LANG=i18n.system_lang()


def say(text):
    print(i18n.tr(text,CLI_LANG),flush=True)

OUT=HERE/'test'

def examples():
    # Do not accidentally process other mail copied into examples/ or include it in a public demo.
    return [
        HERE/'example.eml',
        HERE/'examples'/'2-oak.eml',
        HERE/'examples'/'3-coast.eml',
        HERE/'examples'/'4-garden.eml',
        HERE/'examples'/'5-bay.eml',
        HERE/'examples'/'6-office.eml',
        HERE/'examples'/'7-work-order-first.eml',
        HERE/'examples'/'8-other-vendor.eml',
        HERE/'examples'/'9-same-name.eml',
        HERE/'examples'/'10-original.eml',
        HERE/'examples'/'11-resend.eml',
        HERE/'examples'/'12-revision.eml',
        HERE/'examples'/'13-remittance-change.eml',
        HERE/'examples'/'14-body-only.eml',
        HERE/'examples'/'15-unassigned-order.eml',
        HERE/'examples'/'16-mixed-statement.eml',
        HERE/'examples'/'17-ambiguous-currency.eml',
        HERE/'examples'/'18-credit.eml',
        HERE/'examples'/'19-missing-page.eml',
        HERE/'examples'/'20-voicemail.eml',
    ]


def claim_examples():
    return [HERE/'examples'/name for name in (
        '21-petty-cash.eml','22-employee-review.eml','23-cheque-request.eml',
        '24-missing-receipt.eml','25-line-mismatch.eml','26-incorrect-total.eml')]


def all_examples():
    return examples()+claim_examples()


def acquire(state):
    state.mkdir(mode=0o700,parents=True,exist_ok=True)
    handle=(state/'run.lock').open('a+b')
    try:
        if sys.platform=='win32':
            import msvcrt
            handle.write(b'.')
            handle.flush()
            handle.seek(0)
            msvcrt.locking(handle.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(handle,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except OSError:
        handle.close()
        raise Problem('该目录已有程序运行，请使用原窗口或先退出原实例。') from None
    return handle


def has_ocr():
    if sys.platform=='darwin':
        return (HERE/'.runtime'/'ap-ocr').is_file()
    return bool(shutil.which('tesseract'))


def api(server,path,raw,headers):
    team=getattr(server,'team',None)
    role=team.role(headers) if team else 'local'
    if team and not team.allowed(role,path):
        raise Problem('此操作需要主管权限。')
    arg={} if path=='/import' else json.loads(raw)
    if not isinstance(arg,dict):
        raise Problem('无效输入。')
    def handle():
        return _operation(server,path,raw,headers,arg,team,role)
    if team:
        return server.workspace.run(team,role,path,raw,headers,arg,handle)
    return handle()


def _operation(server,path,raw,headers,arg,team,role):
    t=server.trial
    if path=='/import':
        return t.import_mail(raw,ocr=headers.get('X-OCR')=='1',auto=headers.get('X-Auto')=='1',
                             express=headers.get('X-Express')=='1')
    mid=arg.get('mid','')
    if path=='/info':
        return {'version':VERSION,'out':'' if team else str(t.out),'ocr':has_ocr(),
                'sampleCount':0 if team else len(all_examples()),'role':role,
                'globalExpress':not team and t._state('global-express')=='1',
                'session':[t.get(key) for key in t.live],'settings':{} if team else t.settings()}
    if path=='/express-preference' and not team:
        if type(arg.get('enabled')) is not bool:
            raise Problem('无效输入。')
        t._set_state('global-express','1' if arg['enabled'] else '0')
        return {'globalExpress':arg['enabled']}
    if path=='/express-copy':
        return t.review_copy(mid,budget=arg.get('budget',128*1024**2),
                             passwords=arg.get('passwords',{}),probe=arg.get('probe') is True,
                             skip=arg.get('skip') is True)
    if path=='/roster':
        return dict(names=t.payroll.names())
    if path in ('/roster-add','/roster-remove'):
        return dict(names=t.edit_roster(path.removeprefix('/roster-'),arg))
    if path=='/release-hold':
        return dict(report=t.release_payroll(mid,arg))
    if path=='/claim-check':
        return t.check_claim(mid,arg)
    if path=='/claim-publish':
        return dict(message=t.publish_claim(mid,arg),report=t.get(mid))
    if path=='/download':
        name,data=t.verified_output(arg.get('id'))
        t.log('download','下载已验证的成品',arg['id'][:12])
        return name,data
    if path=='/sample':
        index=arg.get('index',-1)
        if not isinstance(index,int) or not 0<=index<len(all_examples()):
            raise Problem('无效样本。')
        result=t.import_mail(all_examples()[index].read_bytes(),'example',arg.get('ocr') is True,arg.get('auto') is True)
        if result.get('prior'):
            return t.reopen(result['mid'],arg.get('ocr') is True)
        return result
    if path=='/dashboard':
        return t.dashboard()
    if path=='/outputs':
        return t.outputs(arg.get('search',''),arg.get('offset',0))
    if path=='/pdf-page':
        image=t.pdf_page(arg.get('id'),arg.get('page'))
        return {'image':base64.b64encode(image).decode()}
    if path=='/history':
        return t.history()
    if path=='/page':
        return {'image':base64.b64encode(t.preview(mid,int(arg.get('page',0)))).decode()}
    if path=='/reopen':
        return t.reopen(mid,arg.get('ocr') is True)
    if path=='/publish':
        message=t.publish(mid,arg.get('inv',{}))
        return dict(message=message,report=t.get(mid))
    if path=='/hold':
        t.get(mid)['manualHold']=True
        t.log(mid,'人工暂缓','保留待核，不自动重试')
        return {'ok':True}
    if path=='/open':
        if not t.out.is_dir():
            raise Problem('试用目录不可用。')
        if sys.platform=='darwin':
            import subprocess
            subprocess.Popen(['/usr/bin/open',str(t.out)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        elif sys.platform=='win32':
            os.startfile(str(t.out))
        else:
            raise Problem('请在文件管理器中打开显示的输出路径。')
        return {'ok':True}
    if path=='/graph':
        if arg.get('intent')!='READ_PERSONAL_INBOX_SINCE_LAST':
            raise Problem('未确认本次登录和读取。')
        a=server.auto
        if a is not None:
            # 定时读取已开启时立即读一轮，沿用内存中的登录，不再打开浏览器。
            return start_read(server,'read',lambda:auto_read(server,a))
        tenant,client,mailbox=sign_in_details(server,arg)
        ocr,pdf=arg.get('ocr') is True,arg.get('auto') is True
        def work():
            result=read_inbox(server,tenant,client,ocr,pdf,mailbox=mailbox)
            result.pop('signin')
            return result
        return start_read(server,'read',work)
    if path=='/auto-start':
        if arg.get('intent')!='AUTO_READ_PERSONAL_INBOX_WHILE_OPEN':
            raise Problem('未确认开启定时读取。')
        if server.auto is not None:
            raise Problem('定时读取已开启。')
        every=arg.get('every')
        if every not in AUTO_EVERY:
            raise Problem('请选择 5、10、15、30 或 60 分钟。')
        tenant,client,mailbox=sign_in_details(server,arg)
        ocr,pdf=arg.get('ocr') is True,arg.get('auto') is True
        def work():
            # 登录在后台进行：等待浏览器登录时页面仍可使用。
            session=graph_reader.Session(tenant,client,progress_to(server),renew=True,shared=bool(mailbox))
            with server.lock:
                if server.stopping:
                    session.close()
                    raise Problem('已退出。')
                a=server.auto=Auto(session,every,ocr,pdf,mailbox)
                server.auto_paused=''
                server.trial.log('auto','定时读取',f'已开启，每 {every} 分钟读取一次，最长 {AUTO_HOURS} 小时')
            result=auto_read(server,a)
            result['autoState']=auto_status(server)
            return result
        return start_read(server,'auto-start',work)
    if path=='/auto-stop':
        auto_end(server)
        return auto_status(server)
    if path=='/stop':
        server.stopping=True
        threading.Thread(target=server.shutdown,daemon=True).start()
        return {'ok':True}
    raise Problem('本机服务没有该操作。')


AUTO_EVERY=(5,10,15,30,60)
AUTO_HOURS=12
RESCAN_CAP=5000  # 每周回扫过去 7 天时，单次最多列出的邮件数


def sign_in_details(server,arg):
    """Check the IDs and the mailbox before signing in, and keep them only on this computer."""
    try:
        tenant,client=graph_reader.check_ids(arg.get('tenant',''),arg.get('client',''))
        mailbox=graph_reader.check_mailbox(arg.get('mailbox',''))
    except graph_reader.GraphError as exc:
        raise Problem(str(exc)) from None
    server.trial.save_settings(tenant=tenant,client=client,mailbox=mailbox)
    return tenant,client,mailbox


def progress_to(server):
    def progress(text):
        server.progress=text
    return progress


class Reader:
    """At most one mailbox read at a time. It runs in the background so the page stays usable."""
    def __init__(self):
        self.lock=threading.Lock()
        self.thread=None
        self.running=False
        self.kind=''
        self.seq=0
        self.result=None
        self.problem=''


def begin_read(server,kind):
    r=server.reader
    if not r.lock.acquire(blocking=False):
        return False
    r.seq+=1
    r.kind,r.running,r.result,r.problem=kind,True,None,''
    return True


def run_read(server,work):
    """Run one read that begin_read has started, keep its result for the page, and always finish it."""
    r=server.reader
    result,problem=None,''
    try:
        result=work()
    except (Problem,graph_reader.GraphError) as exc:
        problem=str(exc)
    except Exception:
        problem='操作未完成，请检查文件是否完整、磁盘空间与目录权限。'
    finally:
        r.result,r.problem=result,problem
        server.progress=''
        r.running=False
        r.lock.release()
    return result


def start_read(server,kind,work):
    if not begin_read(server,kind):
        raise Problem('正在读取邮件，请等这一轮结束后再试。')
    r=server.reader
    r.thread=threading.Thread(target=run_read,args=(server,work),daemon=True)
    r.thread.start()
    return dict(started=True,seq=r.seq,kind=kind)


def read_status(server):
    r=server.reader
    # outcome is the finished read's result; message is why it could not finish, if it could not.
    return dict(running=r.running,kind=r.kind,seq=r.seq,text=server.progress if r.running else '',
                outcome=None if r.running else r.result,message='' if r.running else r.problem,
                autoState=auto_status(server))


class Guarded:
    """The ledger, used from a background read: each call waits for the page's own requests to finish."""
    def __init__(self,trial,lock):
        self._trial,self._lock=trial,lock

    def __getattr__(self,name):
        attr=getattr(self._trial,name)
        if not callable(attr):
            return attr
        def call(*args,**kw):
            with self._lock:
                return attr(*args,**kw)
        return call


def read_inbox(server,tenant,client,ocr,pdf,session=None,mailbox=''):
    """Read everything new since the last read, from the inbox and all its subfolders,
    and record one outcome per email. Once a week the read also looks back over the last 7 days."""
    t=Guarded(server.trial,server.lock)
    messages=[]
    reports=[]
    state={'batch':None,'listed':[],'info':None,'retries':[],'known':{}}
    since=t.read_from(mailbox)
    cap=graph_reader.CAP
    rescan=t.rescan_from(mailbox)
    rescan_at=None
    if rescan and since and rescan<since:
        since,cap=rescan,RESCAN_CAP
        rescan_at=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())
    def progress(text):
        server.progress=text
        if '没有找到' in text:
            messages.append(text)
    def on_listed(ids,info):
        state['listed'],state['info']=ids,info
        state['batch']=t.begin_batch(ids,mailbox=mailbox)
        # 读取窗口有重叠（15 分钟，或每周回扫的 7 天）：之前已导入的邮件直接记为已导入，不再下载。
        state['known']=t.known_imports(ids,mailbox=mailbox)
        for eid,mid in state['known'].items():
            t.record_item(state['batch'],eid,'imported','此前已导入，未重复下载',mid=mid)
    def on_skip(eid,reason,outcome='skipped'):
        t.record_item(state['batch'],eid,outcome,reason)
        messages.append(reason)
    def on_retry(attempt,wait,reason):
        state['retries'].append(f'第 {attempt} 次自动重试（等待 {wait} 秒）：{reason}')
    stopped=''
    signin=False
    mails=graph_reader.fetch(tenant,client,mailbox,50,progress,since=since,cap=cap,
                             on_listed=on_listed,on_skip=on_skip,on_retry=on_retry,session=session,
                             already=lambda eid:eid in state['known'],
                             attempted=lambda ids:t.attempted_sources(ids,mailbox=mailbox),subfolders=True)
    try:
        for eid, data in mails:
            if server.stopping:
                stopped='程序正在退出，本批未读完，下次会接着读取。'
                messages.append(stopped)
                break
            try:
                report=t.import_mail(data,source='graph:'+eid,ocr=ocr,auto=pdf)
            except Problem as exc:
                t.record_item(state['batch'],eid,'failed',str(exc))
                messages.append(str(exc))
            except Exception:
                # One bad message must not end the batch or vanish without a record.
                reason='本机处理出错，未完成分析，需人工核对。'
                t.record_item(state['batch'],eid,'failed',reason)
                messages.append(reason)
            else:
                t.record_item(state['batch'],eid,'imported',mid=report['mid'])
                reports.append(report)
    except graph_reader.GraphError as exc:
        stopped=str(exc)
        messages.append(stopped)
        signin=isinstance(exc,graph_reader.SignInNeeded)
    finally:
        mails.close()
        server.progress=''
    reconcile=None
    if state['batch'] is not None:
        for line in state['retries']:
            t.log(f"batch-{state['batch']}",'自动重试',line)
        reconcile=t.finish_batch(state['batch'],state['listed'],stopped,info=state['info'],since=since,
                                 mailbox=mailbox,rescan_at=rescan_at)
        messages.extend(reconcile['notes'])
    else:
        for line in state['retries']:
            t.log('batch-list','自动重试',line)
    return dict(reports=reports,notes=messages,reconcile=reconcile,signin=signin)


class Auto:
    """Timed reads while the app is open. The sign-in lives only in memory."""
    def __init__(self,session,every,ocr,pdf,mailbox=''):
        self.session,self.every,self.ocr,self.pdf,self.mailbox=session,every,ocr,pdf,mailbox
        # 系统时间：电脑睡眠醒来后立即补读一轮，12 小时上限也按实际时间计算。
        self.deadline=time.time()+AUTO_HOURS*3600
        self.next=time.time()+every*60
        self.runs=0
        self.last=None

    def record(self,result):
        self.runs+=1
        reports=result['reports']
        rec=result.get('reconcile')
        fresh=[r for r in reports if not r.get('repeated')]
        self.last=dict(at=time.strftime('%H:%M'),imported=len(fresh),
                       review=sum(1 for r in fresh if needs_review(r)),
                       ok=bool(rec and rec.get('ok')) and not result.get('signin'),notes=list(result['notes']))
        self.next=time.time()+self.every*60


def auto_status(server):
    a=server.auto
    if a is None:
        return dict(on=False,message=server.auto_paused,last=server.auto_last,runs=server.auto_runs)
    return dict(on=True,every=a.every,nextIn=max(0,int(a.next-time.time())),last=a.last,runs=server.auto_runs)


def auto_end(server,reason=''):
    a=server.auto
    if a is None:
        return
    a.session.close()
    server.auto=None
    server.auto_last=a.last
    server.auto_paused=reason
    server.trial.log('auto','定时读取',reason or '已停止，内存中的登录已清除')


def auto_read(server,a):
    """One read with the timed-read sign-in, recorded on the timed-read status."""
    try:
        result=read_inbox(server,'','',a.ocr,a.pdf,a.session,a.mailbox)
    except Exception:
        result=dict(reports=[],notes=['本机处理出错，本轮定时读取未完成，下一轮会再试。'],reconcile=None,signin=False)
    with server.lock:
        if server.auto is a:
            a.record(result)
            server.auto_runs+=1
            if result['signin']:
                auto_end(server,'续期登录未通过（组织可能要求重新验证），定时读取已暂停，请重新登录后再开启。')
    result.pop('signin')
    return result


def auto_round(server):
    """One scheduled read, run on the scheduler's thread. Skipped for a minute if a read is already running."""
    a=server.auto
    if a is None or server.stopping:
        return
    if time.time()>a.deadline:
        with server.lock:
            if server.auto is a:
                auto_end(server,f'已连续定时读取 {AUTO_HOURS} 小时，已自动停止并清除登录，请重新登录后再开启。')
        return
    if not begin_read(server,'auto'):
        a.next=time.time()+60
        return
    run_read(server,lambda:auto_read(server,a))


class Server(ThreadingHTTPServer):
    daemon_threads=True
    def __init__(self,trial,team=None,port=0):
        self.trial=trial
        self.team=team
        self.workspace=TeamWorkspace(trial,team) if team else None
        self.key=secrets.token_urlsafe(40)
        self.lock=threading.RLock()
        self.reader=Reader()
        self.stopping=False
        self.progress=''
        self.auto=None
        self.auto_last=None
        self.auto_paused=''
        self.auto_runs=0
        self.touched=time.monotonic()
        super().__init__(('127.0.0.1',port if team else 0),Local)
        self.host=f'127.0.0.1:{self.server_port}'
        self.origin='http://'+self.host
        if team:
            self.host,self.origin=team.host,team.origin

    def handle_error(self,request,client_address):
        pass


class Local(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def setup(self):
        self.request.settimeout(25)
        super().setup()

    def lang(self):
        return i18n.pick(self.headers.get('X-Lang','')) or 'en'

    def answer(self,data,code=200):
        markup=isinstance(data,bytes)
        if not markup:
            data=i18n.localize(data,self.lang())
        blob=data if markup else json.dumps(data,ensure_ascii=True).encode()
        self.send_response(code)
        self.send_header('Content-Type',('text/html' if markup else 'application/json')+'; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Security-Policy',"default-src 'none'; connect-src 'self'; img-src data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'")
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Content-Length',str(len(blob)))
        self.end_headers()
        self.wfile.write(blob)

    def download(self,name,data,*,ready=None,skipped=0):
        self.send_response(200)
        self.send_header('Content-Type','application/pdf' if ready is None else 'application/zip')
        if ready is not None:
            self.send_header('X-Copies-Ready',str(ready))
            self.send_header('X-Copies-Skipped',str(skipped))
        self.send_header('Content-Length',str(len(data)))
        self.send_header('Content-Disposition',"attachment; filename*=UTF-8''"+quote(name,safe=''))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.end_headers()
        self.wfile.write(data)

    def _check_session(self,user,key):
        # Recheck after the request body arrives, and between batch items.
        # A revocation invalidates old keys even if access was restored.
        s=self.server
        if s.stopping:
            raise Problem('已退出。')
        if s.team and (s.team.user(self.headers)!=user or
                       not hmac.compare_digest(key,s.team.key(user))):
            raise TeamError('session')

    def _call(self,raw,user,key):
        s=self.server
        with s.lock:
            self._check_session(user,key)
            try:
                if s.team:
                    if self.path=='/auto-status':
                        return auto_status(s)
                    s.trial.actor=s.team.audit_id(user)
                result=api(s,self.path,raw,self.headers)
            finally:
                s.trial.actor=''
            s.touched=time.monotonic()
            if s.team and s.team.role(self.headers)!=SUPERVISOR:
                result=hide_matches(result)
            return result

    def _copy_batch(self,arg,user,key):
        mids=arg['mids']
        supplied=arg.get('passwords',{})
        skip=arg.get('skip',[])
        if (set(arg)-{'mids','passwords','skip','prompt'} or not isinstance(mids,list)
                or not 1<=len(mids)<=20 or not isinstance(supplied,dict) or not isinstance(skip,list)
                or type(arg.get('prompt',False)) is not bool or len(skip)>len(mids)
                or not all(isinstance(m,str) and re.fullmatch('[0-9a-f]{64}',m) for m in mids)
                or any(m not in mids for m in [*supplied,*skip])):
            raise Problem('请每批选择 1 至 20 封邮件。')
        for values in supplied.values():
            check_passwords(values)
        mids=list(dict.fromkeys(mids))
        def item(mid,**options):
            body=dict(mid=mid,skip=mid in skip,passwords={} if mid in skip else supplied.get(mid,{}),**options)
            return self._call(json.dumps(body).encode(),user,key)
        if arg.get('prompt'):
            # Gather independent challenges before emitting or auditing any
            # completed download. No decrypted batch persists between requests.
            prompts=[]
            for mid in mids:
                if mid in skip:
                    continue
                try:
                    item(mid,probe=True)
                except CopyPassword as exc:
                    prompts.append(dict(mid=mid,**exc.challenge))
                except TeamError:
                    raise
                except Problem:
                    pass  # Record failures once in the final ZIP and audit.
            if prompts:
                with self.server.lock:
                    self._check_session(user,key)
                return self.answer(dict(error='PASSWORD_REQUIRED',challenges=prompts),409)
        # Reserve 64 KiB for ZIP headers and skip details. Keep each case
        # independent so a damaged message never yields an incomplete PDF.
        bundle=io.BytesIO()
        skips=[]
        ready=0
        with zipfile.ZipFile(bundle,'w') as archive:
            for mid in mids:
                budget=max(0,128*1024**2-65536-bundle.tell())
                try:
                    name,data=item(mid,budget=budget)
                except TeamError:
                    raise
                except Problem as exc:
                    skips.append(mid[:12]+'  '+i18n.tr(str(exc),'en'))
                    continue
                archive.writestr(name,data)
                ready+=1
                del data
            if skips:
                archive.writestr('skips.txt','\r\n'.join(skips)+'\r\n')
        with self.server.lock:
            self._check_session(user,key)
        return self.download('Review-Copies.zip',bundle.getvalue(),ready=ready,skipped=len(skips))

    def do_GET(self):
        if self.path=='/' and self.headers.get_all('Host')==[self.server.host]:
            team=self.server.team
            html=(HERE/'ui.html').read_bytes()
            drop=(HERE/'pilot'/'drop.js').read_bytes().replace(b'export ',b'')
            html=html.replace(b'/*__MAIL_DROP__*/',drop)
            if team:
                with self.server.lock:
                    user=team.user(self.headers)
                    token=team.key(user) if user else None
                if not token:
                    return self.answer({},403)
                html=html.replace(b"const gatewaySession='';",b"const gatewaySession='"+token.encode()+b"';")
            self.answer(html)
        else:
            self.answer({},404)

    def do_POST(self):
        s=self.server
        user=None
        key=self.headers.get('X-AP-Key','')
        expected=s.key
        if s.team:
            with s.lock:
                user=s.team.user(self.headers)
                role=s.team.role(self.headers)
                expected=s.team.key(user) if user else None
            if not user:
                return self.answer({},403)
        if (s.stopping or self.headers.get_all('Host')!=[s.host] or
                self.headers.get_all('Origin')!=[s.origin] or not key.isascii() or
                self.headers.get_all('X-AP-Key')!=[key] or not hmac.compare_digest(key,expected) or
                len(self.headers.get_all('Content-Length',[]))!=1 or self.headers.get('Transfer-Encoding')):
            return self.answer({'error':i18n.tr('会话不可用，请通过启动窗口重新打开。',self.lang())},403)
        try:
            if s.team and not s.team.allowed(role,self.path):
                with s.lock:
                    s.workspace.denied(s.team.audit_id(user),role,self.path)
                return self.answer(dict(error='TEAM_FORBIDDEN'),403)
            size=int(self.headers.get('Content-Length','-1'))
            if not 0<=size<=(MAX if self.path=='/import' else 1_400_000):
                raise Problem('请求或邮件超出限制。')
            raw=self.rfile.read(size)
            if len(raw)!=size:
                raise Problem('未读完整，已跳过。')
            if not s.team and self.path=='/auto-status':
                # 轮询状态不算操作，不会让闲置的程序一直开着。
                return self.answer(auto_status(s))
            if self.path=='/read-status':
                # 不等页面的其他请求，读取进行中也能随时查看进度。
                return self.answer(read_status(s))
            s.touched=time.monotonic()
            if self.path=='/progress':
                return self.answer(dict(text=s.progress))
            if self.path=='/express-copy':
                arg=json.loads(raw)
                if isinstance(arg,dict) and 'mids' in arg:
                    return self._copy_batch(arg,user,key)
            result=self._call(raw,user,key)
            if self.path=='/express-copy' and arg.get('probe') is True:
                return self.answer({})
            if self.path in ('/download','/express-copy'):
                return self.download(*result)
            self.answer(result)
        except CopyPassword as exc:
            self.answer(dict(error='PASSWORD_REQUIRED',challenges=[dict(mid=arg['mid'],**exc.challenge)]),409)
        except TeamError as exc:
            self.answer(dict(error=str(exc)),exc.status)
        except Problem as exc:
            self.answer(dict(error=str(exc)),400)
        except (BrokenPipeError,ConnectionResetError):
            return
        except Exception:
            self.answer(dict(error='操作未完成，请检查文件是否完整、磁盘空间与目录权限。'),400)


def hide_matches(value):
    # Do not mutate the shared report, or the supervisor would lose the matching names.
    if isinstance(value,dict):
        return {k:hide_matches(v) for k,v in value.items() if k!='matches'}
    if isinstance(value,list):
        return [hide_matches(item) for item in value]
    return value


def serve(t,launch=True,team=None,port=0):
    with Server(t,team,port) as s:
        if team:
            print(f'Auto Download v{VERSION} · team / 团队 · 127.0.0.1:{s.server_port} · Ctrl+C',flush=True)
            try:
                s.serve_forever(poll_interval=.25)
            finally:
                s.stopping=True
                with s.lock:
                    pass
            return
        link=s.origin+'/#'+s.key
        say('应付账款 · 本地只读试用。退出请点网页的退出按钮或按 Ctrl+C。')
        say('仅在本机使用，请勿转发此链接。')
        print('Auto Download v'+VERSION,flush=True)
        print(link,flush=True)
        def expire():
            while not s.stopping:
                time.sleep(30)
                if time.monotonic()-s.touched>3600 and not s.reader.running and s.auto is None:
                    s.stopping=True
                    s.shutdown()
        threading.Thread(target=expire,daemon=True).start()
        def schedule():
            while not s.stopping:
                time.sleep(5)
                a=s.auto
                if a is not None and time.time()>=min(a.next,a.deadline):
                    auto_round(s)
        threading.Thread(target=schedule,daemon=True).start()
        if launch:
            threading.Timer(.4,lambda:webbrowser.open(link)).start()
        try:
            s.serve_forever(poll_interval=.25)
        finally:
            s.stopping=True
            # 让正在进行的读取先记下本批结果（最多等 2 分钟），再关闭台账。
            if s.reader.lock.acquire(timeout=120):
                s.reader.lock.release()
            with s.lock:
                if s.auto is not None:
                    auto_end(s,'程序已退出，定时读取已停止，内存中的登录已清除。')


def main():
    global CLI_LANG
    parser=argparse.ArgumentParser(description='本地应付账款只读试用。默认打开浏览器，邮件数据只在本机处理。 / '
                                   'Local read-only AP trial. Opens the browser by default; email data stays on this computer.')
    parser.add_argument('--out',type=Path,default=OUT,help='PDF 输出目录 / PDF output folder')
    parser.add_argument('--state',type=Path,default=HERE/'.state',help='本机台账目录 / local ledger folder')
    parser.add_argument('--no-browser',action='store_true',help='只显示本机地址 / only print the local address')
    parser.add_argument('--sample',action='store_true',help='本地样本验收，不打开网页 / run the fictional samples without the web page')
    parser.add_argument('--version',action='version',version='Auto Download '+VERSION)
    parser.add_argument('--lang',choices=i18n.LANGS,help='控制台语言，默认英文 / console language, defaults to English')
    parser.add_argument('--team-config',type=Path,help='Private identity gateway configuration / 内网身份网关配置')
    parser.add_argument('--team-port',type=int,default=8765,help='Team loopback port / 团队服务本机端口')
    args=parser.parse_args()
    team=None
    if args.team_config:
        if args.sample or not 1024<=args.team_port<=65535:
            parser.error('Use team mode without --sample and with a port from 1024 to 65535.')
        try:
            team=Team(args.team_config)
        except ValueError:
            parser.error('Invalid private gateway configuration / 请检查团队配置与文件权限')
    CLI_LANG=args.lang or CLI_LANG
    os.umask(0o077)
    with acquire(args.state):
        t=Trial(args.out,args.state)
        try:
            if args.sample:
                for sample in all_examples():
                    r=t.import_mail(sample.read_bytes(),'example',has_ocr(),True)
                    review,repeat=('待核','重复') if CLI_LANG=='zh' else ('to review','repeated')
                    print(sample.name,','.join(r['labels']),'PDF',len(r['filesMade']),review,int(r['needsReview']),repeat,r['repeated'])
            else:
                serve(t,not args.no_browser,team,args.team_port)
        finally:
            t.close()


if __name__=='__main__':
    try:
        main()
    except Problem as exc:
        say(str(exc))
        sys.exit(2)
    except KeyboardInterrupt:
        say('已退出。')
