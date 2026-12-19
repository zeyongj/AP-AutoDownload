"""Private Scanner directory and attribution for the single-writer team server."""
from review import Problem
from team import SCANNER, SUPERVISOR

ADMIN = {'/scanners': 'scanners', '/scanner-add': 'scanner_add', '/scanner-access': 'scanner_access'}
ACTIONS = set(ADMIN.values()) | {'scanner_revoke', 'scanner_restore', 'scanner_export'}


class TeamError(Problem):
    """Stable machine codes for localized UI messages, without raw request content."""

    def __init__(self, reason):
        self.reason = reason
        self.status = 403 if reason in ('forbidden', 'session') else 400 if reason == 'invalid' else 409
        self.result = {403: 'denied', 400: 'failed', 409: 'conflict'}[self.status]
        super().__init__('TEAM_' + reason.upper())


class ScannerDirectory:
    def __init__(self, workspace, team):
        self.workspace = workspace
        db = self.db = workspace.db
        # Connection-local hooks commit attribution in the same transaction as the
        # evidence. Local mode, unattended recovery and old data have no new owner.
        db.create_function('team_actor', 0, lambda: workspace.trial.actor)
        db.executescript("""
            CREATE TABLE IF NOT EXISTS team_scanners(
                id TEXT PRIMARY KEY, source TEXT NOT NULL CHECK(source IN ('added','config')),
                enabled INTEGER NOT NULL DEFAULT 1 CHECK(enabled IN (0,1)),
                version INTEGER NOT NULL DEFAULT 1 CHECK(version>0));
            CREATE TABLE IF NOT EXISTS team_imports(
                mid TEXT PRIMARY KEY REFERENCES mail(mail_id), actor TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS team_import_actor ON team_imports(actor);
            CREATE TABLE IF NOT EXISTS team_files(
                key TEXT PRIMARY KEY, actor TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS team_file_actor ON team_files(actor);
            CREATE TABLE IF NOT EXISTS team_activity(
                actor TEXT PRIMARY KEY, duplicates INTEGER NOT NULL DEFAULT 0,
                downloads INTEGER NOT NULL DEFAULT 0, updated TEXT NOT NULL);
            CREATE TEMP TRIGGER IF NOT EXISTS team_new_mail AFTER INSERT ON main.mail
              WHEN team_actor()!='' BEGIN
                INSERT INTO team_imports VALUES(NEW.mail_id,team_actor());
              END;
            CREATE TEMP TRIGGER IF NOT EXISTS team_new_file AFTER INSERT ON main.outputs
              WHEN team_actor()!='' BEGIN
                INSERT OR REPLACE INTO team_files VALUES(NEW.key,team_actor());
              END;
        """)
        if team:
            with db:
                # A gateway-managed account takes precedence over a previous
                # dynamic grant. Deleting it from config must not revive that grant.
                for uid, role in team.configured.items():
                    if role == SCANNER:
                        db.execute("""INSERT INTO team_scanners(id,source) VALUES(?,'config')
                            ON CONFLICT(id) DO UPDATE SET source='config'""", (uid,))
                    else:
                        db.execute("UPDATE team_scanners SET source='config' WHERE id=?", (uid,))
            team.load_scanners(self._rows())

    def _rows(self):
        return self.db.execute('SELECT * FROM team_scanners ORDER BY id COLLATE NOCASE,id')

    def record(self, actor, *, duplicate=False, downloaded=False):
        self.db.execute("""
            INSERT INTO team_activity VALUES(?,?,?,CURRENT_TIMESTAMP)
            ON CONFLICT(actor) DO UPDATE SET
                duplicates=duplicates+excluded.duplicates,
                downloads=downloads+excluded.downloads,updated=excluded.updated
        """, (actor, int(duplicate), int(downloaded)))

    def snapshot(self, team):
        imports = {r['actor']: r for r in self.db.execute("""
            SELECT i.actor,count(*) emails,count(t.mid) review FROM team_imports i
            LEFT JOIN team_tasks t ON t.mid=i.mid AND t.status!='resolved' GROUP BY i.actor
        """)}
        files = {r['actor']: r for r in self.db.execute("""
            SELECT f.actor,count(*) pdfs,sum(o.n) pages,count(x.key) express
            FROM team_files f JOIN outputs o ON o.key=f.key
            JOIN jobs j ON j.business_key=f.key AND j.phase='DONE'
            LEFT JOIN express_copies x ON x.key=f.key GROUP BY f.actor
        """)}
        claims = dict(self.db.execute("""
            SELECT owner,count(*) FROM team_tasks WHERE status='claimed' GROUP BY owner
        """))
        activity = {r['actor']: r for r in self.db.execute('SELECT * FROM team_activity')}
        rows = []
        for r in self._rows():
            uid = r['id']
            if team.configured.get(uid) != SCANNER and r['source'] != 'added':
                continue
            actor = team.audit_id(uid)
            row = dict(r, enabled=bool(r['enabled']), actor=actor, claimed=claims.get(actor, 0))
            for group, keys in ((imports, ('emails', 'review')), (files, ('pdfs', 'pages', 'express')),
                                (activity, ('downloads', 'duplicates', 'updated'))):
                for key in keys:
                    row[key] = group[actor][key] if actor in group else ('' if key == 'updated' else 0)
            rows.append(row)
        return dict(scanners=rows, revision=self.workspace._revision())

    def _add(self, team, arg):
        uid = arg.get('id')
        if arg.keys() != {'id'} or not team.valid_id(uid):
            raise TeamError('invalid')
        if (any(name.lower() == uid.lower() for name in team.configured)
                or self.db.execute('SELECT 1 FROM team_scanners WHERE id=? COLLATE NOCASE', (uid,)).fetchone()):
            raise TeamError('exists')
        self.db.execute("INSERT INTO team_scanners(id,source) VALUES(?,'added')", (uid,))
        return team.scanner_actor(uid)

    def _change(self, team, arg, actor):
        uid, enabled, version = arg.get('id'), arg.get('enabled'), arg.get('version')
        if (arg.keys() != {'id', 'enabled', 'version'} or not team.valid_id(uid)
                or type(enabled) is not bool or type(version) is not int or not 1 <= version < 2**63-1):
            raise TeamError('invalid')
        if team.configured.get(uid) == SUPERVISOR:
            raise TeamError('forbidden')
        changed = self.db.execute("""
            UPDATE team_scanners SET enabled=?,version=version+1
            WHERE id=? AND version=? AND enabled!=? AND (source='added' OR ?)
        """, (enabled, uid, version, enabled, team.configured.get(uid) == SCANNER))
        if changed.rowcount != 1:
            raise TeamError('stale')
        target = team.audit_id(uid)
        if not enabled:
            # Keep manual/payroll holds, decision history and archived evidence intact.
            for task in self.db.execute("""
                    SELECT mid FROM team_tasks WHERE owner=? AND status='claimed'
                    """, (target,)).fetchall():
                self.db.execute("""
                    UPDATE team_tasks SET owner='',status='open',version=version+1,
                        updated=CURRENT_TIMESTAMP WHERE mid=?""", (task['mid'],))
                self.workspace._event(actor, SUPERVISOR, 'queue-release', 'ok', task['mid'],
                                      'scanner_revoke', target)
                self.workspace.trial._drafts.pop(task['mid'], None)
        return target

    def run(self, team, actor, role, path, arg):
        if role != SUPERVISOR:
            raise TeamError('forbidden')
        action = ADMIN[path]
        try:
            with self.db:
                if path == '/scanners':
                    if not arg.keys() <= {'export'} or type(arg.get('export', False)) is not bool:
                        raise TeamError('invalid')
                    if arg.get('export'):
                        self.workspace._event(actor, role, 'scanner_export', 'ok')
                else:
                    if path == '/scanner-add':
                        target = self._add(team, arg)
                    else:
                        if type(arg.get('enabled')) is bool:
                            action = 'scanner_restore' if arg['enabled'] else 'scanner_revoke'
                        target = self._change(team, arg, actor)
                    self.workspace._event(actor, role, action, 'ok', target=target)
        except TeamError as exc:
            with self.db:
                self.workspace._event(actor, role, action, exc.result, reason=exc.reason)
            raise
        if path != '/scanners':
            team.load_scanners(self._rows())
        return self.snapshot(team)
