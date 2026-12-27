"""Private-team workflow. The host serializes requests under Server.lock.

A task is a follow-up obligation, never a posting or payment authorization.
Keep source text in the live session only. Queue ownership and audit references
use the authenticated gateway pseudonym, never a browser-supplied identity.
"""
import hashlib
import json
import re

from team_scanners import ACTIONS, ADMIN, ScannerDirectory, TeamError
from team import SUPERVISOR
from store import CopyPassword


_EDIT = {'hold', 'reopen', 'claim-check', 'claim-publish', 'publish', 'release-hold'}
_TRACK = _EDIT | {'import', 'roster', 'roster-add', 'roster-remove', 'page', 'pdf-page', 'download', 'express-copy'}
_QUEUE = {'claim', 'release', 'assign', 'resolve', 'reopen'}
_RESOLUTIONS = {'duplicate', 'not_required', 'handled_elsewhere', 'verified'}
_RESULTS = {'ok', 'denied', 'conflict', 'failed'}
_SHA = re.compile('[0-9a-f]{64}')


def _paging(arg, maximum):
    offset, limit = arg.get('offset', 0), arg.get('limit', 25)
    search = arg.get('search', '')
    if (type(offset) is not int or not 0 <= offset <= 10**9 or type(limit) is not int
            or not 1 <= limit <= maximum or not isinstance(search, str) or len(search) > 200):
        raise TeamError('invalid')
    return offset, limit, search.strip().casefold()


class TeamWorkspace:
    def __init__(self, trial, team=None):
        self.trial = trial
        self.db = trial.db
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS team_tasks(
                mid TEXT PRIMARY KEY REFERENCES mail(mail_id),
                status TEXT NOT NULL DEFAULT 'open' CHECK(status IN ('open','claimed','resolved')),
                owner TEXT NOT NULL DEFAULT '',
                version INTEGER NOT NULL DEFAULT 1,
                reason TEXT NOT NULL,
                manual INTEGER NOT NULL DEFAULT 0,
                resolution TEXT NOT NULL DEFAULT '',
                created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                CHECK((status='claimed')=(owner!='')),
                CHECK((status='resolved')=(resolution!='')));
            CREATE INDEX IF NOT EXISTS team_task_state ON team_tasks(status,owner);
            CREATE TABLE IF NOT EXISTS team_audit(
                seq INTEGER PRIMARY KEY, created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                actor TEXT NOT NULL, role TEXT NOT NULL, action TEXT NOT NULL,
                result TEXT NOT NULL, reference TEXT NOT NULL, reason TEXT NOT NULL,
                target TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS team_audit_filter ON team_audit(action,result,seq);
            CREATE TRIGGER IF NOT EXISTS team_audit_no_update BEFORE UPDATE ON team_audit
              BEGIN SELECT RAISE(ABORT, 'Append only'); END;
            CREATE TRIGGER IF NOT EXISTS team_audit_no_delete BEFORE DELETE ON team_audit
              BEGIN SELECT RAISE(ABORT, 'Append only'); END;
        """)
        self.directory = ScannerDirectory(self, team)
        # Seed earlier unresolved evidence and old manual holds without storing
        # subjects. Never replace an existing decision on a normal restart.
        with self.db:
            self.db.execute("""
                INSERT OR IGNORE INTO team_tasks(mid, reason, manual, created)
                SELECT m.mail_id,
                    CASE WHEN p.held=1 THEN 'payroll' WHEN h.mid IS NOT NULL THEN 'hold'
                         WHEN d.mail_id IS NOT NULL THEN 'error' WHEN c.status='review' THEN 'claim'
                         ELSE 'review' END,
                    h.mid IS NOT NULL, m.received_utc
                FROM mail m
                LEFT JOIN summaries s ON s.mid=m.mail_id
                LEFT JOIN payroll_cases p ON p.mid=m.mail_id
                LEFT JOIN claim_cases c ON c.mid=m.mail_id
                LEFT JOIN (SELECT mail_id,count(*) n FROM (
                       SELECT mail_id,business_key FROM jobs WHERE phase='DONE'
                       UNION SELECT mail_id,business_key FROM decisions WHERE status='DUPLICATE'
                ) GROUP BY mail_id) f ON f.mail_id=m.mail_id
                LEFT JOIN (SELECT DISTINCT mail_id FROM decisions WHERE status IN ('WAIT','CONFLICT')) d
                     ON d.mail_id=m.mail_id
                LEFT JOIN (SELECT DISTINCT mid FROM activity WHERE action='人工暂缓') h ON h.mid=m.mail_id
                WHERE p.held=1 OR h.mid IS NOT NULL OR d.mail_id IS NOT NULL OR c.status='review'
                   OR (json_extract(s.info,'$.warnings')>0 AND coalesce(c.status,'')!='filed')
                   OR json_extract(s.info,'$.n')>coalesce(f.n,0)
            """)
            # Ledger.recover may discover a lost PDF belonging to a formerly
            # resolved item before its EML is reattached to this session.
            blockers=self.db.execute("""
                SELECT mail_id FROM decisions WHERE status IN ('WAIT','CONFLICT')
                UNION SELECT mid FROM payroll_cases WHERE held=1
            """)
            for mid in set(trial.live).union(row[0] for row in blockers):
                self._sync(mid)

    def _event(self, actor, role, action, result, mid='', reason='', target=''):
        # No subjects, names, filenames, raw exception text, or free-form notes.
        reference = mid[:12] if isinstance(mid, str) and _SHA.fullmatch(mid) else ''
        self.db.execute("""INSERT INTO team_audit(actor,role,action,result,reference,reason,target)
                           VALUES(?,?,?,?,?,?,?)""", (actor, role, action, result, reference, reason, target))

    def denied(self, actor, role, path):
        action = ADMIN.get(path, path.removeprefix('/'))
        if action in _TRACK | ACTIONS | {'audit'}:
            with self.db:
                self._event(actor, role, action, 'denied', reason='forbidden')

    def _revision(self):
        return self.db.execute('SELECT coalesce(max(seq),0) FROM team_audit').fetchone()[0]

    def status(self, actor):
        counts = dict(self.db.execute("""
            SELECT count(*) total, count(*) FILTER (WHERE status!='resolved') active,
                   count(*) FILTER (WHERE status='open') open,
                   count(*) FILTER (WHERE status='claimed') claimed,
                   count(*) FILTER (WHERE status='claimed' AND owner=?) mine,
                   count(*) FILTER (WHERE status!='resolved' AND (manual OR reason='payroll')) held,
                   count(*) FILTER (WHERE status='resolved') resolved FROM team_tasks
        """, (actor,)).fetchone())
        return dict(revision=self._revision(), actor=actor, counts=counts)

    def dashboard(self):
        # Dashboard totals are workspace-wide and identical for both roles.
        data = self.status('')
        del data['actor'], data['counts']['mine']
        session = dict(total=len(self.trial.live), withPdf=0, needsReview=0, linked=0, classified=0)
        for r in self.trial.live.values():
            linked = r.get('claimLinked') or any(i.get('result') for i in r['invoices'])
            key = ('needsReview' if r['needsReview'] else 'withPdf' if r['filesMade']
                   else 'linked' if linked else 'classified')
            session[key] += 1
        data['session'] = session
        return data

    def _task(self, mid):
        return self.db.execute('SELECT * FROM team_tasks WHERE mid=?', (mid,)).fetchone()

    def _report(self, report):
        task = self._task(report['mid'])
        return dict(report, teamVersion=task['version'] if task else 0,
                    copyCandidate=bool(task and task['status']!='resolved'))

    def _blocked(self, mid):
        return self.db.execute("""SELECT 1 FROM decisions WHERE mail_id=?
                                  AND status IN ('WAIT','CONFLICT') LIMIT 1""", (mid,)).fetchone()

    def _sync(self, mid, *, hold=False, changed=False):
        """Record new exceptions. Closing a task is always an explicit supervisor decision."""
        task = self._task(mid)
        report = self.trial.get(mid) if mid in self.trial.live else {}
        manual = bool(hold or (task and task['manual']))
        payroll = self.trial.payroll_held(mid)
        blocked = bool(self._blocked(mid))
        if not (task or manual or payroll or blocked or report.get('needsReview')):
            return ''
        if task and report.get('prior') and not (changed or payroll or blocked):
            # Reattaching a duplicate after restart supplies only summary data.
            # Do not let it change an existing owner's evidence or version.
            return task['reason']
        reason = ('payroll' if payroll else 'hold' if manual else 'error' if blocked or report.get('errors')
                  else 'claim' if report.get('claim') else 'review')
        if not task:
            self.db.execute('INSERT INTO team_tasks(mid,reason,manual) VALUES(?,?,?)', (mid, reason, manual))
        elif task['status'] == 'resolved':
            # A new integrity failure or payroll hit reactivates an old case.
            if payroll or blocked:
                self.db.execute("""UPDATE team_tasks SET status='open',resolution='',reason=?,
                                   version=version+1,updated=CURRENT_TIMESTAMP WHERE mid=?""", (reason, mid))
        elif changed or reason != task['reason'] or manual != task['manual']:
            self.db.execute("""UPDATE team_tasks SET reason=?,manual=?,version=version+1,
                               updated=CURRENT_TIMESTAMP WHERE mid=?""", (reason, manual, mid))
        return reason

    def _item(self, row):
        mid = row['mid']
        report = self.trial.live.get(mid)
        subject = report['headers'].get('Subject', '') if report and not report.get('prior') else ''
        return dict(mid=mid, subject=subject, available=bool(report), labels=json.loads(row['labels']),
                    owner=row['owner'], status=row['status'], reason=row['reason'], version=row['version'],
                    held=bool(row['manual'] or row['status']!='resolved' and row['reason']=='payroll'),
                    created=row['created'], updated=row['updated'], resolution=row['resolution'])

    _ITEMS = """SELECT q.*, coalesce(json_extract(s.info,'$.labels'),'[]') labels
                FROM team_tasks q LEFT JOIN summaries s ON s.mid=q.mid"""

    def queue(self, arg, actor, members):
        offset, limit, search = _paging(arg, 100)
        state = arg.get('status', 'active')
        conditions = {'active': "status!='resolved'", 'all': '1', 'open': "status='open'",
                      'claimed': "status='claimed'", 'mine': 'owner=?', 'resolved': "status='resolved'",
                      'held': "status!='resolved' AND (manual OR reason='payroll')"}
        if not isinstance(state, str) or state not in conditions:
            raise TeamError('invalid')
        args = (actor,) if state == 'mine' else ()
        clause = ' WHERE ' + conditions[state]
        sql = self._ITEMS + clause + " ORDER BY (reason='payroll') DESC,manual DESC,created,q.mid"
        if search:
            # Search only session subjects. They never become SQLite keys or logs.
            items, total = [], 0
            for row in self.db.execute(sql, args):
                item = self._item(row)
                if search in ' '.join([row['mid'], row['owner'], item['subject'], *item['labels']]).casefold():
                    if offset <= total < offset + limit:
                        items.append(item)
                    total += 1
        else:
            total = self.db.execute('SELECT count(*) FROM team_tasks'+clause,args).fetchone()[0]
            items = [self._item(row) for row in self.db.execute(sql+' LIMIT ? OFFSET ?',(*args,limit,offset))]
        return dict(self.status(actor), items=items, total=total, members=members, offset=offset)

    def _guard(self, mid, actor, arg, *, express=False):
        if not isinstance(mid, str) or not _SHA.fullmatch(mid):
            raise TeamError('invalid')
        task = self._task(mid)
        if 'teamVersion' in arg:
            version = arg['teamVersion']
            if type(version) is not int or version != (task['version'] if task else 0):
                raise TeamError('stale')
        if task:
            if task['status']=='resolved':
                raise TeamError('closed')
            if task['owner'] and task['owner'] != actor:
                raise TeamError('assigned')
            if express and (task['manual'] or task['owner']):
                raise TeamError('blocked')
            if task['owner'] and 'teamVersion' not in arg:
                raise TeamError('stale')

    def change(self, arg, actor, role, members):
        op, mid, version = arg.get('action'), arg.get('mid'), arg.get('version')
        if (not isinstance(op,str) or op not in _QUEUE or not isinstance(mid,str)
                or not _SHA.fullmatch(mid) or type(version) is not int):
            raise TeamError('invalid')
        task = self._task(mid)
        if not task:
            raise TeamError('unavailable')
        if task['version'] != version:
            raise TeamError('stale')
        status, owner = task['status'], task['owner']
        manual, resolution, target = task['manual'], '', ''
        if op in ('assign','resolve','reopen') and role != SUPERVISOR:
            raise TeamError('forbidden')
        if op == 'reopen':
            if status!='resolved':
                raise TeamError('stale')
            status='open'
        elif status=='resolved':
            raise TeamError('closed')
        elif op=='claim':
            if owner:
                raise TeamError('assigned')
            status, owner = 'claimed', actor
        elif op=='assign':
            target=arg.get('target')
            if target not in [m['actor'] for m in members] or target == owner:
                raise TeamError('invalid')
            status, owner = 'claimed', target
        elif op=='release':
            if not owner:
                raise TeamError('stale')
            if owner!=actor and role!=SUPERVISOR:
                raise TeamError('assigned')
            target, status, owner = owner, 'open', ''
        elif op=='resolve':
            if owner and owner!=actor:
                raise TeamError('assigned')
            if self.trial.payroll_held(mid):
                raise TeamError('payroll')
            if self._blocked(mid):
                raise TeamError('blocked')
            resolution = arg.get('reason')
            if not isinstance(resolution,str) or resolution not in _RESOLUTIONS:
                raise TeamError('invalid')
            status, owner, manual = 'resolved', '', 0
        with self.db:
            cursor = self.db.execute("""UPDATE team_tasks SET status=?,owner=?,manual=?,resolution=?,
                         updated=CURRENT_TIMESTAMP,version=version+1 WHERE mid=? AND version=?""",
                         (status,owner,manual,resolution,mid,version))
            if cursor.rowcount != 1:
                raise TeamError('stale')
            self.directory.record(actor)
            self._event(actor,role,'queue-'+op,'ok',mid,resolution,target)
        self.trial._drafts.pop(mid,None)
        return self._item(self.db.execute(self._ITEMS+' WHERE q.mid=?',(mid,)).fetchone())

    def audit(self, arg, actor, role):
        offset, limit, search = _paging(arg, 200)
        actions = sorted(_TRACK | ACTIONS | {'queue-'+k for k in _QUEUE} | {'audit','audit-export','queue-action'})
        action, result = arg.get('action',''), arg.get('result','')
        before = arg.get('before')
        if (not isinstance(action,str) or action and action not in actions
                or not isinstance(result,str) or result and result not in _RESULTS
                or before is not None and (type(before) is not int or not 0<=before<2**63)
                or type(arg.get('export',False)) is not bool):
            raise TeamError('invalid')
        if arg.get('export'):
            with self.db:
                self._event(actor,role,'audit-export','ok')
        clauses, values = [], []
        for field, value in [('action',action),('result',result)]:
            if value:
                clauses.append(field+'=?')
                values.append(value)
        if before is not None:
            clauses.append('seq<=?')
            values.append(before)
        if search:
            clauses.append("instr(lower(actor||' '||target||' '||reference||' '||role||' '||action||' '||reason),?)>0")
            values.append(search)
        where=' WHERE '+' AND '.join(clauses) if clauses else ''
        total=self.db.execute('SELECT count(*) FROM team_audit'+where,values).fetchone()[0]
        rows=self.db.execute('SELECT * FROM team_audit'+where+' ORDER BY seq DESC LIMIT ? OFFSET ?',
                             [*values,limit,offset])
        return dict(items=[dict(r) for r in rows],total=total,actions=actions,revision=self._revision(),offset=offset)

    def _reference(self, action, arg, raw):
        if action == 'import':
            return hashlib.sha256(raw).hexdigest()
        if action in ('download','pdf-page'):
            key=arg.get('id')
            if isinstance(key,str) and _SHA.fullmatch(key):
                row=self.db.execute('SELECT mid FROM outputs WHERE key=?',(key,)).fetchone()
                if row:
                    return row[0]
            return ''
        if action in ('roster','roster-add','roster-remove'):
            return ''
        mid=arg.get('mid')
        if isinstance(mid,str) and _SHA.fullmatch(mid) and self.db.execute(
                'SELECT 1 FROM mail WHERE mail_id=?',(mid,)).fetchone():
            return mid
        return ''

    def run(self, team, role, path, raw, headers, arg, handle):
        """Authorize a team edit before any side effect. Called under the shared writer lock."""
        actor = team.audit_id(team.user(headers))
        if path in ADMIN:
            return self.directory.run(team,actor,role,path,arg)
        if path=='/team-status':
            return self.status(actor)
        if path=='/audit':
            if role != SUPERVISOR:
                raise TeamError('forbidden')
            return self.audit(arg,actor,role)
        if path in ('/queue','/queue-action'):
            members=team.members() if role==SUPERVISOR else []
            if path=='/queue':
                return self.queue(arg,actor,members)
            op=arg.get('action')
            action='queue-'+op if isinstance(op,str) and op in _QUEUE else 'queue-action'
            try:
                return self.change(arg,actor,role,members)
            except TeamError as exc:
                with self.db:
                    self._event(actor,role,action,exc.result,self._reference(action,arg,raw),exc.reason)
                raise
        if path=='/history' and role!=SUPERVISOR:
            # Older activity details can contain paths, amounts and roster
            # counts. Preserve only the pseudonymous actor in scanner history.
            history=handle()
            history['events']=[dict(event,info=event['info'][:34]
                                    if re.match(r'^\[[a-f0-9]{32}\]',event['info']) else '')
                               for event in history['events'] if event['id']!='payroll']
            return history
        if path=='/info':
            info=handle()
            info['session']=[self._report(report) for report in info['session']]
            return dict(info,team=self.status(actor))
        if path=='/dashboard':
            return dict(handle(),team=self.dashboard())
        action=path.removeprefix('/')
        if action not in _TRACK:
            return handle()
        mid=self._reference(action,arg,raw)
        duplicate = action == 'import' and bool(self.db.execute(
            'SELECT 1 FROM mail WHERE mail_id=?', (mid,)).fetchone())
        try:
            if action in _EDIT:
                self._guard(mid,actor,arg)
            if action=='import' and headers.get('X-Express')=='1' and headers.get('X-Auto')=='1':
                self._guard(mid,actor,arg,express=True)
            if action=='express-copy':
                # Read-only, like /page. An existing claim remains with its
                # owner and a closed case cannot be reopened via a download.
                task=self._task(mid)
                result=self.trial.review_copy(mid,active=bool(task and task['status']!='resolved'),
                                              budget=arg.get('budget',128*1024**2),
                                              passwords=arg.get('passwords',{}),probe=arg.get('probe') is True,
                                              skip=arg.get('skip') is True)
            else:
                result=handle()
        except Exception as exc:
            # A ZIP preflight cannot export a document. The final call logs
            # each case once, even if the operator has to unlock several files.
            if action=='express-copy' and not isinstance(exc,TeamError):
                if arg.get('probe') is True or isinstance(exc,CopyPassword) and not exc.challenge['wrong']:
                    raise
            with self.db:
                if isinstance(exc,TeamError):
                    self._event(actor,role,action,exc.result,mid,exc.reason)
                else:
                    # A failed publish or download may itself reveal a new hold.
                    reason=self._sync(mid) if mid and action!='express-copy' else ''
                    self._event(actor,role,action,'failed',mid,reason or 'invalid')
            raise
        if action=='express-copy' and arg.get('probe') is True:
            return result
        with self.db:
            reason=''
            if action in ('roster-add','roster-remove'):
                for key in self.trial.live:
                    self._sync(key)
            if action=='import':
                reason=self._sync(mid)
                result=self._report(result)
                if result.get('repeated'):
                    reason='repeat'
                elif result.get('filesMade'):
                    reason='express' if result.get('expressKind') else 'generated'
            elif action in _EDIT:
                reason=self._sync(mid,hold=action=='hold',changed=True)
                report=self._report(self.trial.get(mid))
                if action=='reopen':
                    result=report
                else:
                    result.update(report=report,teamVersion=report['teamVersion'])
            if action!='express-copy':
                self.directory.record(actor, duplicate=duplicate, downloaded=action=='download')
            self._event(actor,role,action,'ok',mid,reason)
        return result
