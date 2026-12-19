"""Exercise the real loopback HTTP handler, with synthetic mail and a temporary ledger."""
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
import json
from pathlib import Path
import re
import secrets
import sqlite3
import tempfile
from threading import Thread
import unittest
from urllib.parse import quote

import app
from store import Trial
from team import Team


class TeamHTTPTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        self.gateway = secrets.token_urlsafe(32)
        config = root / 'team.json'
        config.write_text(json.dumps({
            'origin': 'https://ap.example.invalid', 'gatewayKey': self.gateway,
            'users': {'clerk': 'scanner', 'peer': 'scanner', 'lead': 'supervisor'},
        }), encoding='utf-8')
        config.chmod(0o600)
        self.team = Team(config)
        self.trial = Trial(root / 'out', root / 'state')
        self.addCleanup(self.trial.close)
        self.server = app.Server(self.trial, self.team)
        self.addCleanup(self.server.server_close)
        thread = Thread(target=self.server.serve_forever, kwargs={'poll_interval': 0.02}, daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(self.server.shutdown)

    def request(self, path, user='clerk', payload=None, *, override=None, status=200, method='POST'):
        headers = {'Host': self.team.host, 'X-AP-Gateway': self.gateway, 'X-AP-User': user}
        body = None
        if method == 'POST':
            headers.update({'Origin': self.team.origin, 'X-AP-Key': self.team.key(user)})
            if isinstance(payload, bytes):
                body = payload
                headers.update({'Content-Type': 'message/rfc822', 'X-Auto': '1', 'X-OCR': '0'})
            else:
                body = json.dumps(payload or {}).encode()
                headers['Content-Type'] = 'application/json'
        headers.update(override or {})
        conn = HTTPConnection('127.0.0.1', self.server.server_port, timeout=30)
        try:
            conn.request(method, path, body=body,
                         headers={k: v for k, v in headers.items() if v is not None})
            response = conn.getresponse()
            data = response.read()
            if isinstance(status, tuple):
                self.assertIn(response.status, status, (method, path, user))
            else:
                self.assertEqual(response.status, status, (method, path, user))
            self.assertEqual(response.headers['Cache-Control'], 'no-store')
            return response.headers, data
        finally:
            conn.close()

    def api(self, *args, **kwargs):
        headers, data = self.request(*args, **kwargs)
        self.assertEqual(headers.get_content_type(), 'application/json')
        return json.loads(data)

    def test_get_requires_gateway_and_injects_only_the_current_users_key(self):
        for override in ({'X-AP-Gateway': None, 'X-AP-User': None},
                         {'X-AP-Gateway': 'wrong'}, {'X-AP-User': 'unknown'},
                         {'x-ap-user': 'lead'}, {'x-ap-gateway': self.gateway}):
            self.api('/', method='GET', override=override, status=403)
        self.api('/', method='GET', override={'Host': 'wrong.invalid'}, status=404)
        self.api('/download', method='GET', status=404)
        for user, other in (('clerk', 'lead'), ('lead', 'clerk')):
            headers, html = self.request('/', user, method='GET')
            self.assertEqual(headers.get_content_type(), 'text/html')
            keys = re.findall(rb"const gatewaySession='([a-f0-9]{64})';", html)
            self.assertEqual(keys, [self.team.key(user).encode()])
            self.assertFalse(self.team.key(other).encode() in html)
            self.assertFalse(self.gateway.encode() in html)
            self.api('/info', user, override={'X-AP-Key': keys[0].decode()})

    def test_legacy_config_returns_current_roles_and_enforces_current_permissions(self):
        cfg = self.trial.state / 'legacy.json'
        cfg.write_text(json.dumps({
            'origin': self.team.origin, 'gatewayKey': self.gateway,
            'users': {'clerk': 'entry', 'lead': 'reviewer'},
        }), encoding='utf-8')
        cfg.chmod(0o600)
        self.team = self.server.team = Team(cfg)
        self.assertEqual(self.api('/info')['role'], 'scanner')
        self.assertEqual(self.api('/info', 'lead')['role'], 'supervisor')
        self.api('/roster', status=403)
        self.assertEqual(self.api('/roster', 'lead'), {'names': []})

    def test_gateway_origin_session_and_role_are_all_required(self):
        for override in ({'Host': 'wrong.invalid'}, {'Origin': None}, {'Origin': 'https://other.invalid'},
                         {'X-AP-User': 'lead'}, {'X-AP-User': None}, {'X-AP-Gateway': None},
                         {'X-AP-Key': None}, {'X-AP-Key': self.team.key('lead')},
                         {'x-ap-key': self.team.key('clerk')}, {'x-ap-user': 'lead'}):
            self.api('/info', override=override, status=403)
        for path in ('/roster', '/roster-add', '/roster-remove', '/release-hold', '/claim-publish', '/publish'):
            with self.subTest(path=path):
                self.api(path, payload={'role': 'supervisor'}, override={'X-AP-Role': 'supervisor'}, status=403)
        for user in ('clerk', 'lead'):
            for path in ('/graph', '/auto-start', '/stop', '/open', '/sample'):
                with self.subTest(user=user, path=path):
                    self.api(path, user, status=403)

    def test_payroll_hold_is_shared_without_exposing_the_roster(self):
        names = ['Starvale, Morgan', 'Sampleton, Fictional']
        roster = self.api('/roster-add', 'lead', {'names': names})
        self.assertCountEqual(roster['names'], names)
        report = self.api('/import', 'clerk', app.claim_examples()[1].read_bytes())
        self.assertTrue(report['payrollHold'])
        self.assertEqual(report['filesMade'], [])
        self.assertNotIn('matches', report)
        for path in ('/info', '/history', '/dashboard', '/outputs'):
            data = self.api(path)
            self.assertNotIn('"matches"', json.dumps(data))
            self.assertNotIn('Sampleton', json.dumps(data))
        clerk = self.api('/info')
        self.assertEqual(clerk['role'], 'scanner')
        self.assertEqual(clerk['out'], '')
        self.assertEqual(clerk['settings'], {})
        self.assertTrue(clerk['session'][0]['payrollHold'])
        lead = self.api('/info', 'lead')
        self.assertEqual(lead['role'], 'supervisor')
        self.assertEqual(lead['session'][0]['matches'], names[:1])
        release = {'mid': report['mid'], 'confirmed': True, 'reference': 'REF-TEST'}
        self.api('/release-hold', 'clerk', release, status=403)
        self.assertTrue(self.api('/info', 'lead')['session'][0]['payrollHold'])
        self.api('/release-hold', 'lead', release)
        current = self.api('/info')['session'][0]
        self.assertFalse(current['payrollHold'])
        self.assertEqual(current['filesMade'], [])

    def test_new_hold_blocks_existing_output_until_explicit_supervisor_release(self):
        report = self.api('/import', 'clerk', app.claim_examples()[1].read_bytes())
        key = {'id': report['filesMade'][0]['id']}
        _, original = self.request('/download', 'clerk', key)
        name = 'Starvale, Morgan'
        self.api('/roster-add', 'lead', {'names': [name]})
        self.assertEqual(self.api('/outputs')['items'][0]['review'], 'PAYROLL')
        self.assertEqual(self.api('/dashboard')['claims']['payroll'], 1)
        self.api('/download', 'clerk', key, status=400)
        self.api('/pdf-page', 'lead', dict(key, page=1), status=400)
        self.api('/roster-remove', 'lead', {'name': name})
        self.api('/download', 'lead', key, status=400)
        release = {'mid': report['mid'], 'confirmed': True}
        self.api('/release-hold', 'lead', release, status=400)
        self.api('/release-hold', 'lead', dict(release, reference='REF-TEST'))
        self.assertEqual(self.api('/dashboard')['claims']['payroll'], 0)
        self.assertEqual(self.request('/download', 'clerk', key)[1], original)
        events = self.api('/history')['events']
        for user in ('clerk', 'lead'):
            actor = '[' + self.team.audit_id(user) + ']'
            self.assertTrue(any(e['info'].startswith(actor) for e in events))

    def test_shared_totals_and_verified_download(self):
        report = self.api('/import', 'clerk', app.claim_examples()[0].read_bytes())
        self.assertEqual(len(report['filesMade']), 1)
        row = report['filesMade'][0]
        stats = self.api('/dashboard', 'lead')
        self.assertEqual(stats, self.api('/dashboard', 'clerk'))
        self.assertEqual((stats['mail'], stats['files'], stats['pages']), (1, 1, 4))
        file = self.trial.out / row['name']
        key = {'id': row['id']}
        self.api('/download', payload=key, override={'X-AP-Gateway': None}, status=403)
        self.api('/download', payload={'id': '../invoice.pdf'}, status=400)
        for user in ('lead', 'clerk'):
            self.assertEqual(self.api('/outputs', user)['items'][0]['id'], row['id'])
            headers, data = self.request('/download', user, key)
            self.assertEqual(headers.get_content_type(), 'application/pdf')
            self.assertEqual(headers['Content-Disposition'], "attachment; filename*=UTF-8''" + quote(file.name, safe=''))
            self.assertEqual(headers['X-Content-Type-Options'], 'nosniff')
            self.assertTrue(data.startswith(b'%PDF-'))
            self.assertEqual(data, file.read_bytes())
        file.write_bytes(b'changed after publication')
        self.api('/download', 'clerk', key, status=400)
        self.api('/pdf-page', 'lead', dict(key, page=1), status=400)
        self.assertEqual(self.api('/dashboard')['held'], 1)

    def change(self, row, op, user='lead', status=200, **fields):
        return self.api('/queue-action', user, dict(mid=row['mid'], version=row['version'],
                                                   action=op, **fields), status=status)

    def restart(self):
        # Recreate the persistent state and server session without any original emails.
        with self.server.lock:
            new=Trial(self.trial.out, self.trial.state)
            self.addCleanup(new.close)
            self.server.trial=self.trial=new
            self.team=self.server.team=Team(new.state.parent/'team.json')
            self.server.workspace=app.TeamWorkspace(new,self.team)

    def test_concurrent_claims_one_winner_and_release_assignment_guard(self):
        report=self.api('/import', payload=app.claim_examples()[3].read_bytes())
        self.assertTrue(report['needsReview'])
        queue=self.api('/queue')
        self.assertEqual(queue['total'],1)
        self.assertFalse(queue['members'])
        task=queue['items'][0]
        self.assertEqual(task['mid'],report['mid'])
        self.assertEqual(task['version'],report['teamVersion'])
        self.assertTrue(task['available'])
        self.assertEqual(task['reason'],'claim')
        with ThreadPoolExecutor(max_workers=2) as pool:
            replies=list(pool.map(lambda user:self.change(task,'claim',user,(200,409)),['clerk','peer']))
        self.assertEqual(sum('error' in r for r in replies),1)
        self.assertIn({'error':'TEAM_STALE'},replies)
        claimed=next(r for r in replies if 'owner' in r)
        owner='clerk' if claimed['owner']==self.team.audit_id('clerk') else 'peer'
        other='clerk' if owner=='peer' else 'peer'
        mine=self.api('/queue',owner,{'status':'mine'})
        self.assertEqual(mine['counts']['mine'],1)
        self.assertEqual(self.api('/queue',other,{'status':'mine'})['items'],[])
        self.change(claimed,'release',other,409)
        self.change(claimed,'assign',other,403,target=self.team.audit_id(other))
        self.change(claimed,'assign',status=400,target='fake')
        self.change(claimed,'resolve',status=409,reason='verified')
        member=self.api('/queue','lead')['members']
        self.assertEqual({m['actor'] for m in member},
                         {self.team.audit_id(k) for k in ['lead','clerk','peer']})
        assigned=self.change(claimed,'assign',target=self.team.audit_id(other))
        self.assertEqual(assigned['owner'],self.team.audit_id(other))
        arg={'mid':task['mid'],'teamVersion':assigned['version']}
        self.assertEqual(self.api('/hold',owner,arg,status=409)['error'],'TEAM_ASSIGNED')
        self.api('/reopen',owner,arg,status=409)
        self.api('/hold',other,dict(arg,teamVersion=task['version']),status=409)
        self.api('/hold',other,{'mid':task['mid']},status=409)
        held=self.api('/hold',other,arg)
        self.assertGreater(held['teamVersion'],assigned['version'])
        self.assertEqual(held['teamVersion'],held['report']['teamVersion'])
        row=self.api('/queue',other,{'status':'held'})['items'][0]
        self.assertTrue(row['held'])
        self.change(row,'release')
        counts=self.api('/team-status')['counts']
        self.assertEqual((counts['open'],counts['active'],counts['held'],counts['claimed']),(1,1,1,0))
        audit=self.api('/audit','lead',{'result':'conflict'})
        self.assertTrue(any(e['reason']=='stale' for e in audit['items']))

    def test_manual_hold_reimport_reanalysis_and_resolution_after_restart(self):
        raw=app.examples()[1].read_bytes()
        report=self.api('/import',payload=raw,override={'X-Auto':'0'})
        mid=report['mid']
        initial=self.api('/team-status')
        self.api('/hold',payload={'mid':mid,'teamVersion':report['teamVersion']})
        queue=self.api('/queue')
        self.assertGreater(queue['revision'],initial['revision'])
        self.assertEqual(self.api('/dashboard')['team']['session']['total'],1)
        self.assertEqual(self.api('/team-status')['revision'],queue['revision'])
        self.restart()
        row=self.api('/queue')['items'][0]
        self.assertFalse(row['available'])
        self.assertEqual(row['subject'],'')
        self.assertEqual(row['reason'],'hold')
        self.assertTrue(row['held'])
        self.api('/import',payload=raw,override={'X-Express':'1'},status=409)
        repeat=self.api('/import',payload=raw)
        self.assertTrue(repeat['prior'])
        self.assertEqual(repeat['filesMade'],[])
        edited=self.api('/reopen',payload={'mid':mid,'teamVersion':repeat['teamVersion'],'auto':True})
        self.assertEqual(edited['filesMade'],[])
        row=self.api('/queue')['items'][0]
        self.assertTrue(row['available'])
        self.change(row,'resolve','clerk',403,reason='duplicate')
        self.change(row,'resolve',status=400)
        self.change(row,'resolve',status=400,reason='free form')
        self.change(row,'resolve',status=400,reason=['duplicate'])
        closed=self.change(row,'resolve',reason='not_required')
        self.assertEqual(closed['status'],'resolved')
        self.assertEqual(closed['resolution'],'not_required')
        self.assertFalse(closed['held'])
        self.api('/reopen',payload={'mid':mid,'teamVersion':closed['version']},status=409)
        self.assertEqual(self.api('/queue')['total'],0)
        self.change(closed,'reopen','peer',403)
        self.restart()
        self.assertEqual(self.api('/queue',payload={'status':'resolved'})['items'][0]['mid'],mid)
        self.assertEqual(self.change(closed,'reopen')['status'],'open')
        self.assertEqual(self.api('/dashboard')['files'],0)

    def test_manual_hold_prevents_express_retry_and_does_not_fabricate_approval(self):
        raw=app.claim_examples()[3].read_bytes()
        report=self.api('/import',payload=raw)
        self.assertTrue(report['needsReview'])
        mid=report['mid']
        self.api('/hold',payload={'mid':mid,'teamVersion':report['teamVersion']})
        self.api('/import','peer',raw,override={'X-Express':'1'},status=409)
        task=self.api('/queue')['items'][0]
        claimed=self.change(task,'claim','peer')
        self.api('/import','peer',raw,override={'X-Express':'1'},status=409)
        self.restart()
        again=self.api('/import','clerk',raw)
        self.assertTrue(again['prior'])
        self.assertEqual(again['teamVersion'],claimed['version'])
        self.api('/reopen','clerk',{'mid':mid,'teamVersion':claimed['version']},status=409)
        recheck=self.api('/reopen','peer',{'mid':mid,'teamVersion':claimed['version']})
        self.assertFalse(recheck['prior'])
        self.assertFalse(recheck['filesMade'])
        self.assertTrue(recheck['needsReview'])
        manual=self.api('/queue','peer',{'status':'mine'})['items'][0]
        free=self.change(manual,'release','peer')
        self.change(free,'resolve',reason='handled_elsewhere')
        dash=self.api('/dashboard')
        self.assertEqual(dash['team']['counts']['active'],0)
        self.assertEqual(dash['claims']['pending'],1)
        self.assertEqual(dash['files'],0)
        self.api('/import','clerk',raw,override={'X-Express':'1'},status=409)

    def test_payroll_and_damaged_evidence_cannot_be_closed_via_queue(self):
        raw=app.claim_examples()[1].read_bytes()
        report=self.api('/import',payload=raw)
        key=report['filesMade'][0]
        name='Starvale, Morgan'
        self.api('/roster-add','lead',{'names':[name,'Secret, Test']})
        self.assertEqual(self.api('/team-status')['counts']['held'],1)
        row=self.api('/queue')['items'][0]
        self.assertEqual(row['reason'],'payroll')
        self.assertEqual(self.change(row,'resolve',status=409,reason='verified')['error'],'TEAM_PAYROLL')
        self.api('/roster-remove','lead',{'name':name})
        self.assertTrue(self.api('/queue')['items'][0]['held'])
        self.api('/release-hold','lead',{'mid':row['mid'],'confirmed':True,'reference':'REF-TEST'})
        released=self.api('/queue')['items'][0]
        self.assertFalse(released['held'])
        self.change(released,'resolve',reason='verified')
        self.assertEqual(self.api('/queue')['total'],0)
        (self.trial.out/key['name']).unlink()
        self.restart()
        task=self.api('/queue')['items'][0]
        self.assertEqual(task['reason'],'error')
        self.assertEqual(self.change(task,'resolve',status=409,reason='verified')['error'],'TEAM_BLOCKED')
        self.api('/download',payload={'id':key['id']},status=400)
        self.assertEqual(self.api('/queue')['total'],1)
        text=json.dumps(self.api('/audit','lead'))
        for marker in ('REF-TEST','Secret','Starvale',key['name']):
            self.assertNotIn(marker,text)
        events=self.api('/history')['events']
        self.assertFalse(any(e['id']=='payroll' for e in events))
        self.assertTrue(all(not e['info'] or re.fullmatch(r'\[[0-9a-f]{32}\]',e['info']) for e in events))

    def test_audit_filter_export_and_no_poll_noise(self):
        report=self.api('/import',payload=app.claim_examples()[0].read_bytes())
        mid=report['mid']
        self.api('/import',payload=app.claim_examples()[0].read_bytes())
        self.api('/audit',status=403)
        self.api('/roster-add',payload={'names':['Secret, Test']},status=403)
        self.api('/download',payload={'id':'arbitrary'},status=400)
        self.request('/download',payload={'id':report['filesMade'][0]['id']})
        revision=self.api('/team-status')['revision']
        page=self.api('/audit','lead',{'limit':2})
        self.assertEqual(page['revision'],revision)
        self.assertEqual(len(page['items']),2)
        self.assertEqual(page['items'][0]['result'],'ok')
        self.assertEqual(page['items'][1]['result'],'failed')
        self.assertEqual(self.api('/audit','lead',{'result':'denied'})['total'],2)
        self.assertEqual(self.api('/audit','lead',{'action':'import'})['items'][0]['reason'],'repeat')
        self.assertEqual(self.api('/audit','lead',{'search':mid[:12]})['total'],3)
        self.assertEqual(self.api('/team-status')['revision'],revision)
        export=self.api('/audit','lead',{'export':True,'before':revision})
        self.assertEqual(export['total'],page['total'])
        self.assertEqual(self.api('/audit','lead',{'action':'audit-export'})['total'],1)
        self.assertEqual(self.api('/audit','lead',{'offset':2,'before':revision})['items'],export['items'][2:])
        for item in export['items']:
            self.assertRegex(item['created'],r'^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d$')
            self.assertEqual(item['actor'],self.team.audit_id('clerk'))
            self.assertEqual(item['role'],'scanner')
        text=json.dumps(export)
        for marker in ('Secret','clerk',self.gateway,self.team.key('clerk'),report['filesMade'][0]['name']):
            self.assertNotIn(marker,text)
        for bad in [{'offset':-1},{'limit':999},{'export':'1'},{'action':['invalid']},{'before':True}]:
            self.api('/audit','lead',bad,status=400)
        for bad in [{'status':'unknown'},{'search':True},{'offset':True},{'limit':0}]:
            self.api('/queue',payload=bad,status=400)
        with self.trial.db, self.assertRaises(sqlite3.IntegrityError):
            self.trial.db.execute('DELETE FROM team_audit')
        with self.trial.db, self.assertRaises(sqlite3.IntegrityError):
            self.trial.db.execute("UPDATE team_audit SET role='admin'")


    def scanners(self):
        return {r['id']:r for r in self.api('/scanners','lead')['scanners']}

    def access(self, uid, enabled, version, status=200):
        return self.api('/scanner-access','lead',
                        dict(id=uid,enabled=enabled,version=version),status=status)

    def test_scanner_provisioning_gateway_and_role_boundaries(self):
        self.api('/', 'new-09', method='GET', status=403)
        for path in ('/scanners','/scanner-add','/scanner-access'):
            self.api(path,'clerk',{'id':'ghost','role':'supervisor'},status=403)
        for bad in ({}, {'id':'foo','role':'supervisor'}, {'id':'=FAKE'}, {'id':'a\nb'},
                    {'id':'é'}, {'id':[]}, {'id':'x'*129}, {'id':True}, {'id':'a@example.invalid'}):
            self.api('/scanner-add','lead',bad,status=400)
        for uid in ('lead', 'clerk', 'CLERK'):
            self.api('/scanner-add','lead',{'id':uid},status=409)
        self.access('lead',False,1,403)
        self.access('unknown',True,1,409)
        self.access('peer',False,True,400)
        self.access('peer',0,1,400)
        self.access('peer',False,2**63,400)
        self.assertEqual(set(self.scanners()),{'clerk','peer'})
        self.api('/scanner-add','lead',{'id':'new-09'})
        self.assertEqual(self.scanners()['new-09']['source'],'added')
        self.api('/scanner-add','lead',{'id':'new-09'},status=409)
        self.api('/info','new-09',override={'X-AP-Gateway':None},status=403)
        self.assertEqual(self.api('/info','new-09')['role'],'scanner')
        self.api('/audit','new-09',status=403)
        self.api('/scanners','new-09',status=403)
        rev=self.api('/scanners','lead')['revision']
        self.assertEqual(self.api('/scanners','lead')['revision'],rev)
        self.api('/scanners','lead',{'export':True})
        audit=self.api('/audit','lead',{'limit':100})
        self.assertEqual(audit['items'][0]['action'],'scanner_export')
        self.assertNotIn('new-09',json.dumps(audit))
        self.assertNotIn('new-09',json.dumps(self.api('/queue','peer')))
        self.assertTrue(any(row['action']=='scanner_add' and row['target']==self.team.audit_id('new-09')
                            for row in audit['items']))

    def test_revoke_invalidates_only_this_session_and_releases_claim_not_hold(self):
        old=self.team.key('clerk')
        peer=self.team.key('peer')
        report=self.api('/import',payload=app.claim_examples()[3].read_bytes())
        self.api('/hold',payload={'mid':report['mid'],'teamVersion':report['teamVersion']})
        claim=self.change(self.api('/queue')['items'][0],'claim','clerk')
        self.assertEqual(self.scanners()['clerk']['claimed'],1)
        self.access('clerk',False,1)
        self.api('/',method='GET',status=403)
        for path in ('/info','/import','/queue','/download','/team-status','/auto-status'):
            self.api(path,override={'X-AP-Key':old},status=403)
        self.api('/info','peer',override={'X-AP-Key':peer})
        pending=self.api('/queue','lead')
        self.assertNotIn(self.team.audit_id('clerk'),[r['actor'] for r in pending['members']])
        case=pending['items'][0]
        self.assertEqual(case['status'],'open')
        self.assertEqual(case['version'],claim['version']+1)
        self.assertEqual(pending['counts']['held'],1)
        self.change(case,'assign',target=self.team.audit_id('clerk'),status=400)
        self.assertFalse(self.scanners()['clerk']['enabled'])
        self.access('clerk',True,1,409)
        self.access('clerk',True,2)
        self.api('/info',override={'X-AP-Key':old},status=403)
        self.assertNotEqual(old,self.team.key('clerk'))
        self.assertEqual(self.api('/info')['role'],'scanner')
        self.assertEqual(self.scanners()['clerk']['claimed'],0)
        self.assertEqual(self.scanners()['clerk']['review'],1)
        self.assertEqual(self.api('/audit','lead',{'action':'queue-release'})['items'][0]['target'],
                         self.team.audit_id('clerk'))

    def test_counts_follow_operators_without_recrediting_prior_evidence(self):
        raw=app.claim_examples()[0].read_bytes()
        report=self.api('/import','peer',raw)
        key={'id':report['filesMade'][0]['id']}
        self.api('/import','clerk',raw)
        self.request('/download','clerk',key)
        self.api('/download','clerk',{'id':'missing'},status=400)
        more=self.api('/import','clerk',app.claim_examples()[3].read_bytes(),override={'X-Express':'1'})
        self.assertEqual(len(more['filesMade']),1)
        work=self.scanners()
        self.assertEqual((work['peer']['emails'],work['peer']['pages'],work['peer']['pdfs']),(1,4,1))
        self.assertEqual(work['peer']['downloads'],0)
        self.assertEqual([work['clerk'][k] for k in ('emails','duplicates','pdfs','express','downloads')],[1]*5)
        self.assertEqual(sum(row['pages'] for row in work.values()),self.api('/dashboard')['pages'])
        self.restart()
        self.assertEqual(work,self.scanners())
        self.api('/import','peer',raw)
        self.assertEqual(self.scanners()['peer']['duplicates'],1)
        self.assertEqual(self.scanners()['peer']['emails'],1)
        self.assertEqual(self.scanners()['peer']['pdfs'],1)

    def test_restart_preserves_dynamic_and_disabled_accounts_but_honors_config_removal(self):
        self.api('/scanner-add','lead',{'id':'temp-123'})
        self.access('clerk',False,1)
        self.access('temp-123',False,1)
        config=self.trial.state.parent/'team.json'
        data=json.loads(config.read_text())
        del data['users']['peer']
        config.write_text(json.dumps(data))
        self.restart()
        self.assertEqual(set(self.scanners()),{'clerk','temp-123'})
        for uid in ('peer','clerk','temp-123'):
            self.api('/',uid,method='GET',status=403)
        self.access('temp-123',True,2)
        self.restart()
        self.assertEqual(self.api('/info','temp-123')['role'],'scanner')
        self.assertEqual(self.scanners()['temp-123']['version'],3)

    def test_competing_supervisors_and_stale_inflight_upload(self):
        import threading
        # Stop just after the upload passes its initial token check.
        body_waiting=threading.Event()
        original=self.team.allowed
        def allowed(role,path):
            if path=='/import':
                body_waiting.set()
            return original(role,path)
        self.team.allowed=allowed
        request=HTTPConnection('127.0.0.1',self.server.server_port,timeout=10)
        self.addCleanup(request.close)
        request.putrequest('POST','/import',skip_host=True)
        for name,value in {'Host':self.team.host,'Origin':self.team.origin,'X-AP-Gateway':self.gateway,
                           'X-AP-User':'clerk','X-AP-Key':self.team.key('clerk'),'Content-Length':'10'}.items():
            request.putheader(name,value)
        request.endheaders()
        self.assertTrue(body_waiting.wait(5))
        with ThreadPoolExecutor(max_workers=2) as pool:
            jobs=[pool.submit(self.access,'clerk',False,1,(200,409)) for _ in range(2)]
            self.assertEqual(sum('scanners' in job.result() for job in jobs),1)
        self.access('clerk',True,2)
        request.send(b'0'*10)
        self.assertEqual(request.getresponse().status,403)
        self.assertEqual(self.api('/dashboard')['mail'],0)


if __name__ == '__main__':
    unittest.main()
