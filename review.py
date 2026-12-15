"""Local review policy for requests, payroll referrals and verified evidence."""
import hashlib
import json
import re
from datetime import date
import secrets
from claims import reconcile
from payroll import Payroll


class Problem(Exception):
    pass


def fingerprint(value):
    raw = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'))
    return hashlib.sha256(raw.encode()).hexdigest()


def ready(c):
    return (not c['issues'] and all(c.get(k) for k in ('buyer','payee','date','number'))
            and set(c['checks'].values()) == {'pass'} and len(c['formPages']) == 1)


def manual_evidence(raw, claim, pages):
    """Keep the type and original page inventory authoritative. Never trust client verdicts."""
    if not isinstance(raw, dict):
        raise Problem('无效输入。')
    if len(claim['formPages']) > 1 or len(pages) < 2:
        raise Problem('需提供一张明确的申请表和对应收据。')
    c = {'kind': claim['kind']}
    for key in ('buyer','payee','date','number','currency','total'):
        value = raw.get(key)
        if not isinstance(value, str) or not value.strip() or len(value)>150:
            raise Problem('请填齐申请编号、付款单位、收款人、日期、币种和总额。')
        c[key] = value.strip()
    if not all(any(ch.isalnum() for ch in c[k]) for k in ('number','buyer','payee')):
        raise Problem('请填齐申请编号、付款单位、收款人、日期、币种和总额。')
    try:
        if date.fromisoformat(c['date']).isoformat() != c['date']:
            raise ValueError
    except ValueError:
        raise Problem('日期格式应为 YYYY-MM-DD。') from None
    c['currency'] = c['currency'].upper()
    c['expected'] = raw.get('expected')
    if type(c['expected']) is not int or not 1 <= c['expected'] <= 500:
        raise Problem('请核对表单收据数量和逐笔明细。')
    form = raw.get('form')
    ids = {p['id'] for p in pages}
    if (type(form) is not int or form not in ids or
            (claim['formPages'] and [form] != claim['formPages'])):
        raise Problem('请核对申请表页码。')
    c['formPages'] = [form]
    covered = {form}
    for side in ('lines','receipts'):
        rows = raw.get(side)
        if not isinstance(rows, list) or len(rows)>500:
            raise Problem('请核对表单收据数量和逐笔明细。')
        c[side] = []
        for item in rows:
            if not isinstance(item,dict) or not all(
                    isinstance(item.get(k), str) and 0<len(item[k].strip())<=64
                    for k in ('ref','amount')):
                raise Problem('请核对表单收据数量和逐笔明细。')
            row = {k:item[k].strip() for k in ('ref','amount')}
            if side == 'receipts':
                page = item.get('page')
                if type(page) is not int or page not in ids or page == form:
                    raise Problem('收据页码必须指向本邮件的收据原页。')
                covered.add(page)
                row['page'] = page
            c[side].append(row)
    if covered != ids:
        c['flags'] = ['UNREADABLE']
    return reconcile(c)


class ReviewPolicy:
    def setup_review(self):
        self.payroll = Payroll(self.db)
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS payroll_cases(
                mid TEXT PRIMARY KEY REFERENCES mail(mail_id),
                match_hash TEXT NOT NULL, held INTEGER NOT NULL DEFAULT 1,
                changed TEXT DEFAULT CURRENT_TIMESTAMP);
            CREATE TABLE IF NOT EXISTS payroll_releases(
                mid TEXT NOT NULL, match_hash TEXT NOT NULL, reference TEXT NOT NULL,
                created TEXT DEFAULT CURRENT_TIMESTAMP);
            CREATE TABLE IF NOT EXISTS claim_cases(
                mid TEXT PRIMARY KEY REFERENCES mail(mail_id), kind TEXT NOT NULL,
                coverage TEXT NOT NULL, amounts TEXT NOT NULL, totals TEXT NOT NULL,
                status TEXT NOT NULL, evidence TEXT NOT NULL, updated TEXT DEFAULT CURRENT_TIMESTAMP);
            CREATE TABLE IF NOT EXISTS claim_audit(
                mid TEXT NOT NULL, action TEXT NOT NULL, evidence TEXT NOT NULL,
                checks TEXT NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP);
        """)
        self._drafts = {}

    def review_totals(self):
        counts = self.db.execute("""SELECT count(*) requests,
            count(CASE WHEN status='review' THEN 1 END) pending,
            count(CASE WHEN 'fail' IN (coverage, amounts, totals) THEN 1 END) mismatches,
            (SELECT count(*) FROM payroll_cases WHERE held=1) payroll
            FROM claim_cases""").fetchone()
        return dict(counts)

    def register_claim(self, r, c, action):
        checks = c['checks']
        state = 'filed' if self.generated(r['mid']) or r.get('claimLinked') else 'review'
        evidence = fingerprint(c)
        with self.db:
            # Drafts and re-reading the original must never replace an archived decision.
            if action != 'manual-check' and not (action == 'analysis' and state == 'filed'):
                self.db.execute("""INSERT OR REPLACE INTO claim_cases
                (mid,kind,coverage,amounts,totals,status,evidence) VALUES (?,?,?,?,?,?,?)""",
                (r['mid'],c['kind'],checks['included'],checks['amounts'],checks['total'],state,evidence))
            self.db.execute("""INSERT INTO claim_audit(mid,action,evidence,checks) VALUES (?,?,?,?)""",
                            (r['mid'],action,evidence,json.dumps(checks)))

    def payroll_held(self, mid):
        return bool(self.db.execute('SELECT 1 FROM payroll_cases WHERE mid=? AND held=1',(mid,)).fetchone())

    def check_names(self, r, extra=''):
        mid = r['mid']
        claim = r.get('claim') or {}
        sources = [*r['headers'].values(),r['body'],*r['files'],extra]
        report = self.path(mid)/'report.json'
        if not r.get('prior') and not r.get('fatal') and report.is_file():
            # Extracted text stays with the temporary message and is never returned by /info.
            sources.extend(json.loads(report.read_text('utf8')).get('screenText',[]))
        hits = self.payroll.match(claim.get('payee',''),sources)
        if r.get('exampleHold'):
            hits = sorted(set(hits+['Starvale, Morgan']))
        old = self.db.execute('SELECT * FROM payroll_cases WHERE mid=?',(mid,)).fetchone()
        if hits:
            key = fingerprint(sorted(hits))
            if not old or old['match_hash'] != key:
                with self.db:
                    self.db.execute('INSERT OR REPLACE INTO payroll_cases(mid,match_hash) VALUES (?,?)',
                                    (mid,key))
                self._drafts.pop(mid,None)
                self.log(mid,'薪资复核暂缓','请联系薪资管理员核实。')
        # A list edit, different OCR or removing a name never releases an existing hold.
        r['payrollHold'] = self.payroll_held(mid)
        r['matches'] = hits if r['payrollHold'] else []
        return r['payrollHold']

    def edit_roster(self, op, arg):
        try:
            if op == 'add':
                names = arg.get('names')
                if not isinstance(names,list) or len(names)>2000:
                    raise ValueError
                current = self.payroll.add(names)
            else:
                current = self.payroll.remove(arg.get('name'))
        except ValueError:
            raise Problem('名单格式无效。请每行输入一人，姓和名用逗号分隔。') from None
        self.log('payroll','更新薪资复核名单',str(len(current)))
        for r in self.live.values():
            if not r.get('prior'):
                self.check_names(r)
        return current

    def release_payroll(self, mid, arg):
        r = self.get(mid)
        ref = arg.get('reference')
        if (not self.payroll_held(mid) or r.get('prior') or r.get('fatal') or
                arg.get('confirmed') is not True or not isinstance(ref,str)
                or not re.fullmatch(r'[\w./-]{3,80}',ref.strip())):
            raise Problem('请先重新分析原信，确认已与薪资管理员核实并填写核对编号。')
        with self.db:
            self.db.execute("""INSERT INTO payroll_releases(mid,match_hash,reference)
                SELECT mid,match_hash,? FROM payroll_cases WHERE mid=? AND held=1""",(ref.strip(),mid))
            self.db.execute('UPDATE payroll_cases SET held=0, changed=CURRENT_TIMESTAMP WHERE mid=?',(mid,))
        r.update(payrollHold=False,matches=[])
        self._drafts.pop(mid,None)
        self.log(mid,'薪资复核已记录','仍需核对原件，未自动生成。')
        return self.get(mid)

    def check_claim(self, mid, arg):
        r = self.get(mid)
        self._drafts.pop(mid,None)
        if not r.get('claim') or r.get('claimLinked') or r.get('prior') or r.get('fatal') or self.generated(mid):
            raise Problem('请先完成原件分析。')
        c = manual_evidence(arg.get('data'),r['claim'],r['pages'])
        self.check_names(r,c['payee'])
        # A corrected transcription cannot make a definite source discrepancy disappear.
        original = r['claim']
        if (ready(c) and 'fail' in original['checks'].values()
                and not set(original['issues']).intersection({'OCR','AMBIGUOUS','UNREADABLE','INVALID','NO_FORM'})):
            raise Problem('原件存在明确差异，请索取更正后的申请表或收据并重新导入。')
        token = secrets.token_urlsafe(32)
        if ready(c) and not r['payrollHold']:
            self._drafts[mid] = (token,c)
        self.register_claim(r,c,'manual-check')
        return dict(claim=c,token=token if mid in self._drafts else '',report=self.get(mid))

    def publish_claim(self, mid, arg=None):
        manual = arg is not None
        r = self.get(mid)
        c = r.get('claim')
        if not c or r.get('prior') or r.get('fatal'):
            raise Problem('请先完成原件分析。')
        if manual:
            draft = self._drafts.get(mid)
            if not draft or arg.get('token')!=draft[0] or arg.get('confirmed') is not True:
                raise Problem('请重新核对三项检查并确认原件。')
            c = draft[1]
        elif r['warnings']:
            raise Problem('请重新核对三项检查并确认原件。')
        if self.check_names(r,c['payee']):
            raise Problem('请联系薪资管理员核实。')
        if not ready(c) or len({p['part'] for p in r['pages']})!=len(r['files']):
            raise Problem('请重新核对三项检查并确认原件。')
        form = c['formPages']
        data = dict(number=c['number'],vendor=c['kind'].replace('_','-'),buyer=c['buyer'],
                    date=c['date'],currency=c['currency'],amount=c['total'],pages=form,
                    support=[p['id'] for p in r['pages'] if p['id'] not in form],confirm=manual)
        result = self._publish(mid,data,manual,claim=c)
        r['claim'] = c
        r['claimLinked'] = not bool(self.generated(mid))
        r['errors'] = []
        self._drafts.pop(mid,None)
        self.register_claim(r,c,'manual-archive' if manual else 'auto-archive')
        self.log(mid,'申请归档已核对',c['kind'])
        return result
