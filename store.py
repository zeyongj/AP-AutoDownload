"""Single-writer local trial. No source or message text stored in SQLite."""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import unicodedata
from ledger import Ledger
from review import ReviewPolicy, Problem, fingerprint, ready
from analyze import BANK_NOTICE

HERE=Path(__file__).resolve().parent
MAX=32*1024**2

def digest(s):
    return hashlib.sha256(s if isinstance(s,bytes) else s.encode('utf8')).hexdigest()

def norm(s):
    return re.sub(r'\s+',' ',unicodedata.normalize('NFC',str(s))).strip().casefold()

LEGAL_SUFFIX={'ltd','limited','inc','incorporated','corp','corporation','co','company',
              'llc','llp','lp','plc','ulc'}

def vendor_norm(s):
    v=unicodedata.normalize('NFKC',str(s)).casefold().replace('&',' and ')
    v=re.sub(r'(有限责任公司|有限公司|公司)$','',v.strip())
    words=re.sub(r'[\W_]+',' ',v).split()
    while len(words)>1 and (words[-1] in LEGAL_SUFFIX or words[-1]=='and'):
        words.pop()
    if len(words)>1 and words[0]=='the':
        words.pop(0)
    return ''.join(words)

def number_norm(s):
    v=re.sub(r'[\W_]+','',unicodedata.normalize('NFKC',str(s)).upper())
    v=re.sub(r'^(?:INVOICE|INV|NUMBER|NO)+(?=\d)','',v)
    return v.lstrip('0') or v

def dup_values(fields):
    vendor=vendor_norm(fields['vendor'])
    out=[('number',vendor+'|'+number_norm(fields['number']))]
    if fields['amount'] and fields['date']:
        out.append(('amount','|'.join([vendor,norm(fields['property'] or fields['buyer']),
                    fields['amount'],fields['currency'],fields['date']])))
    return out

def slug(s,n):
    v=re.sub(r'[^\w.-]+','-',unicodedata.normalize('NFC',str(s))).strip('.-_')
    v=v.encode()[:n].decode('utf8','ignore').strip('.-_')
    return v or 'NA'

class CopyPassword(Problem):
    """Password request for one exact source. Never carries a password."""
    def __init__(self, challenge):
        super().__init__('无法完整读取受保护的附件，请提供获授权的打开密码。')
        name=re.split(r'[/\\]',str(challenge['name']))[-1]
        name=re.sub(r'[\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]', '', name)
        self.challenge=dict(sha=challenge['sha'],name=name[:164],wrong=bool(challenge['wrong']))


def check_passwords(values):
    if (not isinstance(values,dict) or len(values)>60
            or any(not isinstance(k,str) or not re.fullmatch('[a-f0-9]{64}',k)
                   or not isinstance(v,str) or not 1<=len(v)<=255 or '\x00' in v
                   for k,v in values.items())):
        raise Problem('无效输入。')
    return values


def invoke(path,op,**task):
    try:
        proc=subprocess.run([sys.executable,'-B',str(HERE/'worker.py'),str(path)],
                 input=json.dumps(dict(task,op=op)).encode(),stdout=subprocess.PIPE,
                 stderr=subprocess.DEVNULL,timeout=145,check=True)
        result=json.loads(proc.stdout)
    except subprocess.TimeoutExpired:
        raise Problem('转换超时，已暂停该任务。') from None
    except (OSError,ValueError,subprocess.CalledProcessError):
        raise Problem('解析进程中断，未发布文件。请核对原件及运行环境。') from None
    if result.get('challenge'):
        raise CopyPassword(result['challenge'])
    if result.get('error'):
        raise Problem(result['error'])
    return result

def info_for_record(report):
    return dict(labels=report['labels'],warnings=len(report['warnings']),n=len(report['invoices']),
                expressKind=report.get('expressKind'),
                bankAlert=any(BANK_NOTICE in text for text in report['warnings']))

def needs_review(report):
    """One definition for the review queue, dashboard, command line and timed reads."""
    made=report.get('filesMade',[])
    if report.get('errors') or any(f['review']=='WAIT' for f in made):
        return True
    if report.get('payrollHold'):
        return True
    if report.get('expressKind'):
        return not made or report.get('pendingCheck',False)
    # Express copies never close a separate accounting review.
    made=[f for f in made if not f.get('express')]
    if report.get('claim'):
        return not (made or report.get('claimLinked'))
    invoice_pages=[json.loads(f['inv_ids']) for f in made]
    if any(not (inv.get('accepted') or inv.get('result') or inv['pages'] in invoice_pages)
           for inv in report.get('invoices',[])):
        return True
    if not report.get('warnings'):
        return False
    pages=report.get('pages',[])
    used={n for f in made for k in ('inv_ids','support') for n in json.loads(f[k])}
    return not (report.get('manual') and pages and all(p['id'] in used for p in pages)
                and len(report['files'])==len({p['part'] for p in pages}))


class Trial(ReviewPolicy):
    def __init__(self,out,state):
        self.out=Path(out).resolve()
        self.state=Path(state).resolve()
        self.state.mkdir(parents=True,exist_ok=True,mode=0o700)
        self.out.mkdir(parents=True,exist_ok=True,mode=0o700)
        self.cache=tempfile.TemporaryDirectory(prefix='auto-download-')
        self.live={}
        self.ledger=Ledger(self.state/'history.sqlite3')
        self.db=self.ledger.db
        self.actor=''
        self.db.executescript("""
          CREATE TABLE IF NOT EXISTS summaries(mid TEXT PRIMARY KEY, info TEXT NOT NULL);
          CREATE TABLE IF NOT EXISTS activity(
             seq INTEGER PRIMARY KEY, mid TEXT NOT NULL, action TEXT NOT NULL,
             info TEXT NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP);
          CREATE TABLE IF NOT EXISTS outputs(
             key TEXT PRIMARY KEY, mid TEXT NOT NULL, base TEXT NOT NULL, inv_ids TEXT NOT NULL,
             support TEXT NOT NULL, n INTEGER NOT NULL DEFAULT 0);
          CREATE TABLE IF NOT EXISTS express_copies(
             key TEXT PRIMARY KEY, mid TEXT NOT NULL, kind TEXT NOT NULL);
          CREATE TABLE IF NOT EXISTS claimed_pages(
             fingerprint TEXT PRIMARY KEY, business_key TEXT NOT NULL);
          CREATE TABLE IF NOT EXISTS seen_sources(
             source TEXT, mid TEXT, PRIMARY KEY(source,mid));
          CREATE TABLE IF NOT EXISTS dup_index(
             business_key TEXT NOT NULL, kind TEXT NOT NULL, value TEXT NOT NULL, name TEXT NOT NULL,
             PRIMARY KEY(kind,value,business_key));
          CREATE TABLE IF NOT EXISTS graph_batches(
             batch INTEGER PRIMARY KEY, listed INTEGER NOT NULL DEFAULT 0, stopped TEXT NOT NULL DEFAULT '',
             created TEXT DEFAULT CURRENT_TIMESTAMP);
          CREATE TABLE IF NOT EXISTS graph_items(
             batch INTEGER NOT NULL, source TEXT NOT NULL, outcome TEXT NOT NULL
                CHECK(outcome IN ('imported','skipped','failed','not_read')),
             reason TEXT NOT NULL DEFAULT '', mid TEXT NOT NULL DEFAULT '',
             PRIMARY KEY(batch,source));
          CREATE INDEX IF NOT EXISTS graph_source_batch ON graph_items(source,batch);
          CREATE TABLE IF NOT EXISTS graph_batch_scope(
             batch INTEGER PRIMARY KEY REFERENCES graph_batches(batch), scope TEXT NOT NULL);
          CREATE TABLE IF NOT EXISTS mailbox_state(key TEXT PRIMARY KEY, value TEXT NOT NULL);
        """)
        # v0.15 allowed one request copy per email. Keep those rows and their
        # archive keys, but let one email yield multiple distinct invoices.
        if any(row['origin']=='u' for row in self.db.execute("PRAGMA index_list('express_copies')")):
            with self.db:
                self.db.executescript("""
                  BEGIN IMMEDIATE;
                  ALTER TABLE express_copies RENAME TO legacy_express_copies;
                  CREATE TABLE express_copies(key TEXT PRIMARY KEY,mid TEXT NOT NULL,kind TEXT NOT NULL);
                  INSERT INTO express_copies SELECT key,mid,kind FROM legacy_express_copies;
                  DROP TABLE legacy_express_copies;
                  COMMIT;
                """)
        self.setup_review()
        self.ledger.recover()

    # Mailbox batches: every message the mail service lists gets exactly one recorded outcome.
    def begin_batch(self,listed,mailbox=''):
        with self.db:
            cur=self.db.execute('INSERT INTO graph_batches(listed) VALUES (?)',(len(listed),))
            self.db.execute('INSERT INTO graph_batch_scope VALUES (?,?)',
                            (cur.lastrowid,self._key('coverage',mailbox)))
        return cur.lastrowid

    def record_item(self,batch,source,outcome,reason='',mid=''):
        with self.db:
            self.db.execute('INSERT OR REPLACE INTO graph_items VALUES (?,?,?,?,?)',
                            (batch,digest('graph:'+source),outcome,reason,mid))

    OVERLAP=timedelta(minutes=15)

    def _prior_attempts(self,listed,mailbox):
        """Latest attempted outcome in this mailbox. Never infer the scope of pre-upgrade batches."""
        ids={digest('graph:'+source):source for source in listed}
        keys=list(ids)
        for start in range(0,len(keys),400):  # stay within SQLite's variable limit even on a large scan
            part=keys[start:start+400]
            placeholders=','.join('?' for _ in part)
            rows=self.db.execute(f"""
                SELECT i.source,i.outcome,i.mid FROM graph_items i JOIN (
                    SELECT g.source,max(g.batch) batch FROM graph_items g
                    JOIN graph_batch_scope b ON b.batch=g.batch
                    WHERE b.scope=? AND g.source IN ({placeholders}) AND g.outcome!='not_read'
                    GROUP BY g.source
                ) latest ON latest.source=i.source AND latest.batch=i.batch
                WHERE i.outcome!='imported' OR EXISTS (SELECT 1 FROM summaries s WHERE s.mid=i.mid)
            """,(self._key('coverage',mailbox),*part))
            for source,outcome,mid in rows:
                yield ids[source],outcome,mid

    def attempted_sources(self,listed,mailbox=''):
        """Unfinished reads and imports without a ledger summary must still get a new-mail slot."""
        return {src:outcome for src,outcome,_ in self._prior_attempts(listed,mailbox)}

    def known_imports(self,listed,mailbox=''):
        """Graph IDs with a valid import in the same mailbox: {id: mid}."""
        return {src:mid for src,outcome,mid in self._prior_attempts(listed,mailbox) if outcome=='imported'}

    RESCAN=timedelta(days=7)

    @staticmethod
    def _key(name,mailbox=''):
        # 每个邮箱各有自己的“已读到”位置。共享邮箱的地址只以摘要形式出现在本机台账里。
        return name if not mailbox else f'{name}:{digest(mailbox.lower())[:24]}'

    def _state(self,key):
        row=self.db.execute('SELECT value FROM mailbox_state WHERE key=?',(key,)).fetchone()
        return row[0] if row else None

    def _set_state(self,key,value):
        with self.db:
            self.db.execute('INSERT OR REPLACE INTO mailbox_state VALUES (?,?)',(key,value))

    def watermark(self,mailbox=''):
        return self._state(self._key('watermark',mailbox))

    def read_from(self,mailbox=''):
        """Lower bound for the next read: the watermark minus a small overlap, or None on the first read."""
        mark=self.watermark(mailbox)
        if not mark:
            return None
        start=datetime.strptime(mark,'%Y-%m-%dT%H:%M:%SZ')-self.OVERLAP
        return start.strftime('%Y-%m-%dT%H:%M:%SZ')

    def rescan_from(self,mailbox='',now=None):
        """Start of the weekly 7-day look-back, or None when it is not due.

        It is due once a week after the first read, so mail moved into a subfolder or dragged back
        into the inbox after it arrived is still found."""
        if not self.watermark(mailbox):
            return None
        pending=self._state(self._key('rescan_pending',mailbox))
        if pending:
            return pending  # Keep the original lower bound until the entire look-back is accounted for.
        now=now or datetime.now(timezone.utc).replace(tzinfo=None)
        last=self._state(self._key('rescan',mailbox))
        if last and now-datetime.strptime(last,'%Y-%m-%dT%H:%M:%SZ')<self.RESCAN:
            return None
        return (now-self.RESCAN).strftime('%Y-%m-%dT%H:%M:%SZ')

    def settings(self):
        """Settings kept only on this computer: tenant ID, client ID and the shared mailbox address."""
        try:
            value=json.loads(self._state('settings') or '{}')
        except ValueError:
            value={}
        return {k:value.get(k,'') if isinstance(value.get(k,''),str) else '' for k in ('tenant','client','mailbox')}

    def save_settings(self,**values):
        merged={**self.settings(),**{k:v for k,v in values.items() if k in ('tenant','client','mailbox')}}
        self._set_state('settings',json.dumps(merged))

    def finish_batch(self,batch,listed,stopped='',limit=50,info=None,since=None,mailbox='',rescan_at=None):
        """Fill in any listed message without an outcome, then reconcile counts and coverage.

        The watermark moves forward only when every listed email has a recorded outcome and
        reading did not stop, so an interrupted batch is read again next time."""
        info=info or {'complete':True,'newest':None}
        recorded={r[0] for r in self.db.execute('SELECT source FROM graph_items WHERE batch=?',(batch,))}
        for source in listed:
            if digest('graph:'+source) not in recorded:
                self.record_item(batch,source,'not_read',stopped or '读取中断，未取得原信。')
        with self.db:
            self.db.execute('UPDATE graph_batches SET stopped=? WHERE batch=?',(stopped,batch))
        rows=[dict(r) for r in self.db.execute('SELECT * FROM graph_items WHERE batch=?',(batch,))]
        counts={k:sum(r['outcome']==k for r in rows) for k in ('imported','skipped','failed','not_read')}
        unrecorded=sum(1 for r in rows if r['outcome']=='imported' and not self.db.execute(
            'SELECT 1 FROM summaries WHERE mid=?',(r['mid'],)).fetchone())
        sources={digest('graph:'+x) for x in listed}
        scope=self._key('coverage',mailbox)
        matched=self.db.execute("""SELECT 1 FROM graph_batches b JOIN graph_batch_scope s USING(batch)
                                   WHERE b.batch=? AND b.listed=? AND s.scope=?""",
                                (batch,len(listed),scope)).fetchone()
        consistent=bool(matched and len(rows)==len(listed) and sources=={r['source'] for r in rows})
        full=len(listed)>=limit
        window=since is not None
        earlier=not window and full and self.db.execute(
            'SELECT 1 FROM graph_batch_scope WHERE scope=? AND batch<? LIMIT 1',(scope,batch)).fetchone()
        overlap=earlier and self.db.execute("""
            SELECT 1 FROM graph_items i JOIN graph_items old ON old.source=i.source
            JOIN graph_batch_scope b ON b.batch=old.batch
            WHERE i.batch=? AND old.batch<? AND b.scope=? LIMIT 1
        """,(batch,batch,scope)).fetchone()
        result=dict(listed=len(listed),recorded=len(rows),**counts,unrecorded=unrecorded,
                    deferred=info.get('deferred',0),
                    stopped=bool(stopped),capped=bool(window and not info['complete']),
                    gap=bool(not window and full and earlier and not overlap),
                    older=bool(not window and full and not earlier))
        complete_record=(consistent and not unrecorded and not stopped and not counts['not_read'])
        # An explicit exception is accounted for but not a clean reconciliation. Do not let one
        # permanently unreadable message hold every later invoice behind the same watermark.
        result['ok']=(complete_record and not result['gap'] and not result['capped']
                      and not counts['failed'] and not counts['skipped'] and not result['deferred'])
        result['advanced']=False
        mark=self.watermark(mailbox)
        if complete_record and info.get('newest') and (not mark or info['newest']>mark):
            self._set_state(self._key('watermark',mailbox),info['newest'])
            result['advanced']=True
        result['watermark']=self.watermark(mailbox)
        # 每周回扫：本批完整记录后才算回扫完成，否则下次再回扫一次。
        result['rescan']=bool(rescan_at)
        if rescan_at and since and (not complete_record or result['capped']):
            self._set_state(self._key('rescan_pending',mailbox),since)
        elif complete_record and (rescan_at or self._state(self._key('rescan',mailbox)) is None):
            # 第一次完整读取后开始计算一周；之后每完成一次回扫重新计算。
            self._set_state(self._key('rescan',mailbox),rescan_at or
                            datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'))
            if rescan_at:
                self._set_state(self._key('rescan_pending',mailbox),'')
        notes=[f"对账：邮箱列出 {result['listed']} 封，已记录 {result['recorded']} 封"
               f"（导入 {counts['imported']}，跳过 {counts['skipped']}，失败 {counts['failed']}，未读完 {counts['not_read']}）。"]
        if not consistent or unrecorded:
            notes.append('对账不一致：有邮件没有对应的处理记录，请重新读取本批并核对。')
        if counts['skipped'] or counts['failed']:
            notes.append(f"有 {counts['skipped']+counts['failed']} 封未能处理，请在 Outlook 中人工核对。")
        if result['deferred']:
            notes.append(f"另有 {result['deferred']} 封此前失败或跳过的邮件未在本批重试，请在 Outlook 中核对。")
        if stopped:
            notes.append(f"本批未读完：{counts['not_read']} 封未取得原信，请稍后重新读取。")
        if rescan_at:
            notes.append('本轮另外回扫了过去 7 天的邮件（含子文件夹），已导入过的不会重复处理。')
        if result['capped'] and rescan_at:
            notes.append('过去 7 天的邮件超过回扫上限，下次将继续回扫未处理的邮件。')
        elif result['capped']:
            notes.append('上次之后的新邮件超过单次上限，本次已从最早的开始读到上限，请再读一次以继续读取其余邮件。')
        if not complete_record:
            if self.watermark(mailbox):
                notes.append('“已读到”的位置没有前移，下次会重新读取这一段。')
        if result['gap']:
            notes.append('本批 50 封都是上次之后的新邮件，两次读取之间可能还有更多邮件没有读到，请在 Outlook 中核对。')
        if result['older']:
            notes.append('首次读取只覆盖最近 50 封，更早的邮件未读取。之后每次会读取上次之后的全部新邮件。')
        result['notes']=notes
        for note in notes if not result['ok'] else notes[:1]:
            self.log(f'batch-{batch}','邮箱对账',note)
        return result

    def close(self):
        self.ledger.close()
        self.cache.cleanup()

    def log(self,mid,action,info=''):
        if self.actor:
            info=f'[{self.actor}] {info}'
        with self.db:
            self.db.execute('INSERT INTO activity(mid,action,info) VALUES (?,?,?)',(mid,action,info[:400]))

    def history(self):
        events=[dict(r) for r in self.db.execute('SELECT substr(mid,1,10) id,action,info,created FROM activity ORDER BY seq DESC LIMIT 250')]
        return dict(events=events,mail=self.db.execute('SELECT count(*) FROM mail').fetchone()[0],
                    files=self.db.execute("SELECT count(*) FROM jobs WHERE phase='DONE'").fetchone()[0])

    _FINISHED = """
        FROM outputs o JOIN jobs j ON j.business_key=o.key AND j.mail_id=o.mid
        LEFT JOIN decisions d ON d.business_key=o.key AND d.mail_id=o.mid
        LEFT JOIN express_copies x ON x.key=o.key
        WHERE j.phase='DONE'"""

    def dashboard(self):
        """Ledger totals count distinct source bytes and completed packages, never payment approvals."""
        counts=self.db.execute("""
            SELECT count(*) files,coalesce(sum(o.n),0) pages,
                   count(CASE WHEN d.status='WAIT' THEN 1 END) held,count(x.key) express
        """+self._FINISHED).fetchone()
        mail=self.db.execute('SELECT count(*) FROM mail').fetchone()[0]
        # A message can have several labels. Count each once per message.
        labels=self.db.execute("""
            SELECT l.value label,count(DISTINCT s.mid) n
            FROM summaries s,json_each(s.info,'$.labels') l
            GROUP BY l.value ORDER BY n DESC,label""")
        return dict(counts,mail=mail,claims=self.review_totals(),labels=[dict(r) for r in labels],
                    recent=self.outputs(limit=5)['items'])

    def outputs(self,search='',offset=0,limit=24):
        if not isinstance(search,str) or len(search)>200 or type(offset) is not int or not 0<=offset<=10**9:
            raise Problem('无效输入。')
        clause=self._FINISHED+" AND instr(lower(o.base),lower(?))>0"
        total=self.db.execute("SELECT count(*) "+clause,(search.strip(),)).fetchone()[0]
        rows=self.db.execute("""
            SELECT o.key id,o.base name,o.n pages,substr(o.mid,1,10) source,x.kind express,
                   CASE WHEN EXISTS(SELECT 1 FROM payroll_cases pc WHERE pc.mid=o.mid AND pc.held=1) THEN 'PAYROLL' ELSE coalesce(d.status,'') END review
            """+clause+" ORDER BY o.rowid DESC LIMIT ? OFFSET ?",(search.strip(),limit,offset))
        return dict(total=total,items=[dict(r) for r in rows],offset=offset)

    def verified_output(self,key,page=None):
        """Render a bounded, verified snapshot. The web client cannot supply a path."""
        if not isinstance(key,str) or not re.fullmatch(r'[a-f0-9]{64}',key):
            raise Problem('无效记录。')
        row=self.db.execute("SELECT o.mid,o.n,j.digest,j.target,d.status "+self._FINISHED+
                            " AND o.key=?",(key,)).fetchone()
        if not row or row['status']=='WAIT' or self.payroll_held(row['mid']):
            raise Problem('成品不可用，请核实原归档件。')
        if page is not None and (type(page) is not int or not 1<=page<=row['n']):
            raise Problem('预览页码无效。')
        target=Path(row['target'])
        try:
            if target.is_symlink() or not target.is_file():
                raise OSError
            with target.open('rb') as source:
                data=source.read(128*1024**2+1)
            if len(data)>128*1024**2 or digest(data)!=row['digest']:
                raise OSError
        except OSError:
            self.ledger.pause(row['mid'],key,'成品核验失败')
            self.log(row['mid'],'成品核验失败',target.name)
            raise Problem('成品不可用，请核实原归档件。') from None
        return target.name,data

    def pdf_page(self,key,page):
        if type(page) is not int:
            raise Problem('预览页码无效。')
        _,data=self.verified_output(key,page)
        with tempfile.TemporaryDirectory(dir=self.cache.name) as temp:
            folder=Path(temp)
            (folder/'verified.pdf').write_bytes(data)
            invoke(folder,'output',page=page)
            return (folder/'preview.jpg').read_bytes()

    def path(self,mid):
        if not re.fullmatch(r'[a-f0-9]{64}',mid):
            raise Problem('无效记录。')
        return Path(self.cache.name)/mid

    def generated(self,mid,include_express=False):
        return [dict(r) for r in self.db.execute("""
            SELECT o.key id,base name,inv_ids,support,n pages,j.phase,x.kind express,
               CASE WHEN EXISTS(SELECT 1 FROM payroll_cases pc WHERE pc.mid=o.mid AND pc.held=1) THEN 'PAYROLL' ELSE coalesce(d.status,'') END review
              FROM outputs o JOIN jobs j ON j.business_key=o.key
              LEFT JOIN decisions d ON d.business_key=o.key AND d.mail_id=o.mid
              LEFT JOIN express_copies x ON x.key=o.key
              WHERE o.mid=? AND j.phase='DONE' AND (? OR x.key IS NULL)
              ORDER BY o.rowid""",(mid,include_express))]

    def get(self,mid):
        if mid not in self.live:
            raise Problem('该记录已退出本次会话，请重新导入原邮件。')
        r=self.live[mid]
        r['payrollHold']=self.payroll_held(mid)
        r['filesMade']=self.generated(mid,include_express=True)
        if any(v['review']=='WAIT' for v in r['filesMade']):
            msg='成品已丢失或被外部修改，请核实原归档件。'
            if msg not in r['errors']:
                r['errors'].append(msg)
        r['needsReview']=needs_review(r)
        r['copyCandidate']=bool(r['needsReview'] or r.get('priorPending') or r.get('manualHold'))
        return r

    def review_copy(self,mid,*,active=None,budget=128*1024**2,passwords=None,probe=False,skip=False):
        """Export a transient packet. Never run the filing or review state machines."""
        if type(budget) is not int or not 0<=budget<=128*1024**2:
            raise Problem('无效输入。')
        if not isinstance(mid,str) or not re.fullmatch('[a-f0-9]{64}',mid):
            raise Problem('无效记录。')
        if skip:
            raise Problem('已跳过受保护的附件，整封邮件未生成副本。')
        passwords=check_passwords({} if passwords is None else passwords)
        current=self.get(mid)
        if not (current['copyCandidate'] if active is None else active):
            raise Problem('该记录目前不在待复核队列中。')
        if current['payrollHold']:
            raise Problem('请联系薪资管理员核实。')
        if current.get('bankAlert') or any(BANK_NOTICE in w for w in current['warnings']):
            raise Problem(BANK_NOTICE)
        if any(item['review']=='WAIT' for item in current['filesMade']):
            raise Problem('成品不可用，请核实原归档件。')
        try:
            source=self.path(mid)/'mail.eml'
            if source.is_symlink() or not source.is_file():
                raise Problem('原邮件不可用或已改变，请重新导入完全相同的原件。')
            with source.open('rb') as handle:
                raw=handle.read(MAX+1)
            if len(raw)>MAX or digest(raw)!=mid:
                raise Problem('原邮件不可用或已改变，请重新导入完全相同的原件。')
            with tempfile.TemporaryDirectory(dir=self.cache.name) as temp:
                folder=Path(temp)
                (folder/'mail.eml').write_bytes(raw)
                if probe:
                    return invoke(folder,'copy-check',passwords=passwords)
                invoke(folder,'review-copy',passwords=passwords)
                # Include nested documents and recheck the current private
                # list, even on a summary-only reattachment after restart.
                screen=json.loads((folder/'screen.json').read_text('utf8'))
                hits=self.payroll.match('',screen)
                if hits and not self.db.execute(
                        'SELECT 1 FROM payroll_cases WHERE mid=? AND held=0 AND match_hash=?',
                        (mid,fingerprint(sorted(hits)))).fetchone():
                    raise Problem('请联系薪资管理员核实。')
                packet=folder/'file.tmp'
                if packet.stat().st_size>budget:
                    raise Problem('已达批量下载大小上限，请分批下载。')
                data=packet.read_bytes()
        except (ValueError,OSError):
            raise Problem('本地解析或转换失败。请核对文件、页面、磁盘及权限。') from None
        self.log(mid,'下载极速核对副本')
        return 'REVIEW_COPY_'+mid[:12]+'.pdf',data

    def preview(self,mid,page):
        self.get(mid)
        path=self.path(mid)
        invoke(path,'preview',page=page)
        return (path/'preview.jpg').read_bytes()

    def import_mail(self,raw,source='eml',ocr=True,auto=True,force=False,express=False):
        if not raw or len(raw)>MAX:
            raise Problem('文件为空或超过 32 MiB，已跳过。')
        mid,fresh=self.ledger.ingest(raw)
        with self.db:
            self.db.execute('INSERT OR IGNORE INTO seen_sources VALUES (?,?)',(digest(source),mid))
        # Express applies only to explicit EML/MSG imports, never Graph, samples or Re-analyze.
        express=express is True and auto is True and source=='eml' and not force
        prior_review=False
        retry_express=False
        if express and not fresh and not self.payroll_held(mid) and not self.generated(mid,include_express=True):
            prior_review=bool(self.db.execute(
                "SELECT 1 FROM claim_cases WHERE mid=? AND status='review'",(mid,)).fetchone())
            released=bool(self.db.execute(
                "SELECT 1 FROM payroll_cases WHERE mid=? AND held=0",(mid,)).fetchone())
            saved=self.db.execute('SELECT info FROM summaries WHERE mid=?',(mid,)).fetchone()
            standard=json.loads(saved[0]) if saved else {}
            # One explicit Express attempt on an unfiled standard import.
            # Never retry a job or override an existing review decision.
            retry_express=bool(saved and not standard.get('expressAttempt') and
                               (prior_review or released or standard.get('warnings') or
                                'INVOICE' in standard.get('labels',[])))
            if retry_express:
                retry_express=not self.db.execute(
                    'SELECT 1 FROM jobs WHERE mail_id=? UNION ALL SELECT 1 FROM decisions WHERE mail_id=?',
                    (mid,mid)).fetchone()
        if mid in self.live and not force and not retry_express:
            r=self.get(mid)
            return dict(r,repeated=True)
        path=self.path(mid)
        path.mkdir(exist_ok=True,mode=0o700)
        if force:
            self.log(mid,'人工重新分析','保留现有文件，仅重新分析原信')
        if not fresh and not force and not retry_express:
            old=self.db.execute('SELECT info FROM summaries WHERE mid=?',(mid,)).fetchone()
            if old:
                stored=json.loads(old[0])
                # The original analysis summary predates any manual decision.
                if self.db.execute("SELECT 1 FROM claim_cases WHERE mid=? AND status='filed'",(mid,)).fetchone():
                    stored['warnings']=0
                (path/'mail.eml').write_bytes(raw)
                r=dict(mid=mid,headers={'Subject':'已登记的原信 · '+mid[:10]},body='',files=[],notes=['按原信摘要跳过重复分析。如需核对原页，可点“重新分析”。'],pages=[],
                       warnings=['先前有待核项，请重新分析后人工处理。'] if stored['warnings'] else [],
                       labels=stored['labels'],invoices=[],repeated=True,prior=True,errors=[],
                       expressKind=stored.get('expressKind'),pendingCheck=bool(stored['warnings']),
                       bankAlert=bool(stored.get('bankAlert')),
                       priorPending=stored.get('n',0)>len(self.generated(mid,include_express=True)))
                self.live[mid]=r
                return self.get(mid)
        (path/'mail.eml').write_bytes(raw)
        try:
            invoke(path,'read',ocr=ocr,express=express)
            r=json.loads((path/'report.json').read_text('utf-8'))
        except Problem as exc:
            r=dict(headers={'Subject':'未能解析 · '+mid[:10]},body='',files=[],notes=[],pages=[],
                   warnings=[str(exc)],labels=['UNKNOWN'],invoices=[],fatal=True)
        r.update(mid=mid,repeated=not fresh,errors=[],prior=False)
        r.pop('screenText',None)
        r.pop('rich',None)
        # The worker uses the attached correspondence and binary references
        # for rendering. Never include them in session or queue responses.
        r.pop('thread',None)
        r.pop('artwork',None)
        plans=r.pop('expressPlans',[])
        if r.get('expressKind'):
            r['pendingCheck']=prior_review
        self._drafts.pop(mid,None)
        self.live[mid]=r
        r['exampleHold']=source=='example' and (r.get('claim') or {}).get('number')=='ER-102'
        self.check_names(r)
        for v in r['invoices']:
            if not v.get('buyer'):
                v['warnings'].append('未确认购方法人，请核实后填写。')
        if 'UNKNOWN' in r['labels'] and not r['warnings']:
            r['warnings'].append('文种未确认，请核对内容。')
        if r.get('expressKind'):
            self.log(mid,'极速合并请求',r['expressKind'])
        else:
            self.log(mid,'已分析','、'.join(r['labels'])+' · '+str(len(r['invoices']))+' 张发票候选')
        if force:
            self._restore_links(r)
        claim=r.get('claim')
        if claim:
            self.register_claim(r,claim,'analysis')
        if express and r.get('expressKind') and not r.get('payrollHold') and not r['warnings']:
            try:
                self._express_copy(r,plans)
                r['repeated']=False  # An explicit retry created the first copy.
            except Problem as exc:
                r['errors'].append(str(exc))
        elif auto and not force and not retry_express and not r.get('fatal') and not r.get('payrollHold'):
            if claim and ready(claim) and not r['warnings']:
                try:
                    self.publish_claim(mid)
                except Problem as exc:
                    r['errors'].append(str(exc))
            for inv in r['invoices']:
                if r['warnings'] or inv['warnings'] or not inv['pages']:
                    continue
                try:
                    inv['result']=self.publish(mid,inv,False)
                except Problem as exc:
                    r['errors'].append(str(exc))
        status=info_for_record(r)
        status['expressAttempt']=bool(express and not r['payrollHold'])
        status['warnings']+=len(r['errors'])+sum(bool(i['warnings']) for i in r['invoices'])
        if (claim or r['payrollHold'] or r.get('expressKind')) and needs_review(self.get(mid)):
            status['warnings']=max(1,status['warnings'])
        with self.db:
            self.db.execute('INSERT OR REPLACE INTO summaries VALUES (?,?)',(mid,json.dumps(status)))
        if status['warnings']:
            self.log(mid,'等待复核',f"{status['warnings']} 项提示，未自动重试")
        return self.get(mid)

    def reopen(self,mid,ocr=True):
        self.get(mid)
        return self.import_mail((self.path(mid)/'mail.eml').read_bytes(),source='review',ocr=ocr,auto=False,force=True)

    @staticmethod
    def _identity(r,fields,inv,support,body):
        logical=[norm(fields[k]) for k in ('buyer','vendor','number')]
        key=digest(json.dumps(logical,ensure_ascii=False))
        evidence=digest(json.dumps([[(r['pages'][k-1]['sha'],r['pages'][k-1]['page']) for k in group]
                                  for group in (inv,support)]+[body,fields['amount'],fields['currency'],fields['date']]))
        return key,evidence

    def _restore_links(self,r):
        """Reanalysis can restore a confirmed duplicate, but cannot create or replace any file."""
        links={row['business_key']:row for row in self.db.execute("""
            SELECT j.* FROM jobs j JOIN decisions d USING(business_key)
            WHERE d.mail_id=? AND d.status='DUPLICATE' AND j.phase='DONE'""",(r['mid'],))}
        if not links:
            return
        if r.get('claim'):
            # The same source bytes already have a confirmed link. Verify its owner again.
            r['claimLinked']=any(not self.payroll_held(job['mail_id']) and self.ledger.verify(job)
                                 for job in links.values())
            return
        for inv in r['invoices']:
            if not inv['pages']:
                continue
            fields=dict(inv)
            try:
                if fields['date']:
                    fields['date']=date.fromisoformat(fields['date']).strftime('%Y%m%d')
                if fields['amount']:
                    fields['amount']=f"{Decimal(fields['amount']):.2f}"
            except (ValueError,ArithmeticError):
                continue
            key,proof=self._identity(r,fields,inv['pages'],inv['support'],'')
            job=links.get(key)
            if job and job['evidence_hash']==proof and self.ledger.verify(job):
                inv['result']='已关联现有文件 · '+Path(job['target']).name

    def publish(self,mid,d,manual=True):
        r=self.get(mid)
        if r.get('claim') or r.get('expressKind'):
            raise Problem('请通过申请复核流程核对收据。')
        if isinstance(d,dict) and self.check_names(r,str(d.get('vendor',''))):
            raise Problem('请联系薪资管理员核实。')
        return self._publish(mid,d,manual)

    def _publish(self,mid,d,manual,claim=None):
        r=self.get(mid)
        if r['payrollHold']:
            raise Problem('请联系薪资管理员核实。')
        if not isinstance(d,dict) or r.get('fatal') or r.get('prior'):
            raise Problem('请先完成原件分析。')
        keys=('number','vendor','buyer','date','amount','currency','property')
        if not all(isinstance(d.get(k,''),str) for k in keys):
            raise Problem('票据字段格式无效。')
        fields={k:d.get(k,'').strip() for k in keys}
        if not all(any(ch.isalnum() for ch in fields[k]) for k in ('number','vendor','buyer')):
            raise Problem('请核实购方、供应商和票号。')
        if any(len(v)>150 for v in fields.values()) or any(not fields[k] for k in ('number','vendor','buyer')):
            raise Problem('请核实并填写购方、供应商及票号，单项最长 150 字。')
        if fields['date']:
            try:
                fields['date']=date.fromisoformat(fields['date']).strftime('%Y%m%d')
            except ValueError:
                raise Problem('日期格式应为 YYYY-MM-DD。') from None
        if fields['amount']:
            if not re.fullmatch(r'-?\d{1,15}(?:\.\d{1,2})?',fields['amount']):
                raise Problem('金额应为数字，最多两位小数。')
            fields['amount']=f"{Decimal(fields['amount']):.2f}"
        fields['currency']=fields['currency'].upper()
        if fields['currency'] and not re.fullmatch('[A-Z]{3}',fields['currency']):
            raise Problem('币种请填三位字母代码，无法判断时留空。')
        inv,support,body=d.get('pages',[]),d.get('support',[]),str(d.get('body','')).strip()
        if not isinstance(inv,list) or not isinstance(support,list) or len(inv+support)>80:
            raise Problem('页码无效。')
        if not all(type(k) is int and 0<k<=len(r['pages']) for k in inv+support):
            raise Problem('页码必须来自此邮件的附件页。')
        if len(set(inv+support))!=len(inv+support) or bool(inv)==bool(body):
            raise Problem('发票页与正文发票须二选一，页码不得重复。')
        if any(r['pages'][k-1]['kind']=='INVOICE' for k in support):
            raise Problem('支持文件中含发票页，请核对后分开处理。')
        if manual and d.get('confirm') is not True:
            raise Problem('请确认票据字段和附件归属。')
        key,evidence=self._identity(r,fields,inv,support,body)
        if claim:
            evidence=fingerprint([evidence,norm(claim['payee']),claim['lines'],claim['receipts']])
        fingerprints=[digest(r['pages'][v-1]['sha']+'|'+str(r['pages'][v-1]['page'])) for v in inv]
        if body:
            fingerprints.append(digest('body|'+norm(body)))
        for fp in fingerprints:
            prior=self.db.execute('SELECT business_key FROM claimed_pages WHERE fingerprint=?',(fp,)).fetchone()
            if prior and prior[0]!=key:
                raise Problem('原始发票页或正文片段已有归档记录，不能更改票号重复发布。')
        for rec in self.db.execute("""SELECT o.key,o.inv_ids,o.support FROM outputs o JOIN jobs j
                       ON o.key=j.business_key WHERE o.mid=?
                       AND NOT EXISTS(SELECT 1 FROM express_copies x WHERE x.key=o.key)""",(mid,)):
            other=set(json.loads(rec['inv_ids']))
            other_support=set(json.loads(rec['support']))
            if (set(inv)&(other|other_support) or set(support)&other) and rec['key']!=key:
                raise Problem('所选发票页已参与其他归档任务，禁止重复使用。')
        name='_'.join([fields['date'] or 'NO-DATE',slug(fields['property'] or fields['buyer'],20),
              slug(fields['vendor'],26),slug(fields['number'],30),fields['currency'] or 'XXX',
              fields['amount'] or 'NA',key[:8],'R01.pdf'])
        target=self.out/name
        # Equal amounts on the same day for two different employees are common.
        # Keep names out of filenames and duplicate indexes.
        dups=dup_values(fields)
        if claim:
            identity=fingerprint(norm(claim['payee']))
            dups=[(k, v+'|'+identity if k=='amount' else v) for k,v in dups]
        for kind,value in dups:
            if kind=='number' and not claim:
                self._check_uncertain(number_norm(fields['number']))
            prior=self.db.execute("""SELECT x.name FROM dup_index x JOIN jobs j ON j.business_key=x.business_key
                       WHERE x.kind=? AND x.value=? AND x.business_key!=? AND j.phase='DONE'""",
                       (kind,value,key)).fetchone()
            if not prior:
                continue
            if manual and d.get('allowDuplicate') is True:
                self.log(mid,'人工确认非重复',prior[0])
                continue
            if kind=='number':
                raise Problem(f'疑似重复：同一供应商已有同票号的成品 {prior[0]}。如已核对不是重复，请勾选“已核对：这不是重复发票”后再生成。')
            raise Problem(f'疑似重复：同一供应商、同一物业已有同金额同日期的成品 {prior[0]}。如已核对不是重复，请勾选“已核对：这不是重复发票”后再生成。')
        return self._save_output(r,key,evidence,target,inv,support,body,
                                 fingerprints=fingerprints,dups=dups,manual=manual,fields=fields)

    def _check_uncertain(self,number,unknown=False):
        """A party-free Express scan cannot reliably disambiguate a reused number."""
        if not number:
            return
        prior=self.db.execute("""
            SELECT 1 FROM dup_index WHERE (kind='uncertain' AND value=?) OR
                (? AND kind='number' AND substr(value,instr(value,'|')+1)=?) LIMIT 1
        """,(number,unknown,number)).fetchone()
        if prior:
            raise Problem('同票号的证据有变化，已保留原版，请核对修订。')

    def _express_copy(self,r,plans):
        mid=r['mid']
        if (r.get('fatal') or r['warnings'] or self.payroll_held(mid) or not plans
                or self.generated(mid,include_express=True)):
            raise Problem('部分附件无法合并，已暂停极速出件。')
        if r['expressKind']!='INVOICE':
            # Expense requests remain single, unverified copies in MIME order.
            key=digest('express-v1|'+mid)
            target=self.out/f"EXPRESS_MODE_{r['expressKind']}_{mid[:16]}.pdf"
            return self._save_output(r,key,mid,target,plans[0]['ids'])

        # Validate the whole set against the central archive before writing the
        # first file. Reusing a quote is permitted, reusing an invoice is not.
        pending=[]
        pages=set()
        numbers=set()
        for index,item in enumerate(plans,1):
            inv=item['invoice']
            support=item['ids'][len(inv):]
            key=digest('express-invoice-v1|'+item['identity'])
            fingerprints=[digest(r['pages'][v-1]['sha']+'|'+str(r['pages'][v-1]['page'])) for v in inv]
            for fp in fingerprints:
                if fp in pages or self.db.execute('SELECT 1 FROM claimed_pages WHERE fingerprint=?',(fp,)).fetchone():
                    raise Problem('原始发票页或正文片段已有归档记录，不能更改票号重复发布。')
                pages.add(fp)
            dups=[]
            number=number_norm(item['number'])
            if number:
                unknown=not item['partiesKnown']
                self._check_uncertain(number,unknown)
                value=vendor_norm(item['vendor'])+'|'+number
                if number in numbers or self.db.execute(
                        "SELECT 1 FROM dup_index WHERE kind='number' AND value=?",(value,)).fetchone():
                    raise Problem('同票号的证据有变化，已保留原版，请核对修订。')
                numbers.add(number)
                dups.append(('number',value))
                if unknown:
                    dups.append(('uncertain',number))
            ref=slug(item['number'],30)
            target=self.out/f"EXPRESS_MODE_INVOICE_{ref}_{mid[:16]}_{index}.pdf"
            pending.append((key,item['evidence'],target,inv,support,fingerprints,dups))
        for key,evidence,target,inv,support,fingerprints,dups in pending:
            self._save_output(r,key,evidence,target,inv,support,fingerprints=fingerprints,dups=dups)

    def _save_output(self,r,key,evidence,target,inv,support=(),body='',*,
                     fingerprints=(),dups=(),manual=False,fields=None):
        mid,name=r['mid'],target.name
        if manual and self.ledger._hold(mid,key)=='WAIT':
            self.ledger.resume(mid,key)
        status=self.ledger.reserve(mid,key,evidence,target)
        if status=='DONE' or status=='DUPLICATE':
            job=self.ledger._job(key)
            if job['phase']!='DONE' or self.payroll_held(job['mail_id']) or self.ledger._hold(job['mail_id'],key)=='WAIT':
                raise Problem('原成品仍在等待核实，无法确认已归档。')
            original=Path(job['target']).name
            self.log(mid,'关联已有文件',original)
            return '已关联现有文件 · '+original
        if status!='READY':
            cause='同票号的证据有变化，已保留原版，请核对修订。' if status=='CONFLICT' else '路径冲突、成品缺失或暂存件存疑，请核实后单独重试。'
            self.log(mid,'暂停',cause)
            raise Problem(cause)
        path=self.path(mid)
        try:
            result=invoke(path,'build',invoice=inv,support=support,body=body)
            with self.db:
                self.db.executemany('INSERT OR IGNORE INTO claimed_pages VALUES (?,?)',
                                    [(fp,key) for fp in fingerprints])
                self.db.execute('INSERT OR REPLACE INTO outputs VALUES (?,?,?,?,?,?)',
                             (key,mid,name,json.dumps(inv),json.dumps(support),result['count']))
                if r.get('expressKind'):
                    self.db.execute('INSERT INTO express_copies VALUES (?,?,?)',(key,mid,r['expressKind']))
                # Index before staging. Recovery may finish a STAGED job after a process crash.
                # Readers join DONE jobs only. Replace stale values on an explicit retry.
                self.db.execute('DELETE FROM dup_index WHERE business_key=?',(key,))
                self.db.executemany('INSERT INTO dup_index VALUES (?,?,?,?)',
                                    [(key,kind,value,name) for kind,value in dups])
            self.ledger.publish(key,(path/'file.tmp').read_bytes())
            if r.get('expressKind'):
                self.log(mid,'极速合并未核验',name)
            else:
                self.log(mid,'人工确认生成' if manual else '自动生成试用件',name)
            if manual:
                # Preserve original warnings alongside the operator's resolution.
                for original in r['invoices']:
                    if original['pages']==inv and (inv or norm(original['number'])==norm(fields['number'])):
                        original['accepted']=True
                        original['result']='人工确认生成 · '+name
                r['manual']=True
            return '已生成 · '+name
        except Exception as exc:
            reason=str(exc) if isinstance(exc,Problem) else '本机发布失败，请检查目录权限、空间和命名冲突。'
            self.ledger.pause(mid,key,reason)
            self.log(mid,'暂停',reason)
            raise Problem(reason) from None
        finally:
            (path/'file.tmp').unlink(missing_ok=True)
