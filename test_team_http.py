"""Exercise the real loopback HTTP handler, with synthetic mail and a temporary ledger."""
from http.client import HTTPConnection
import json
from pathlib import Path
import re
import secrets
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
            'users': {'clerk': 'scanner', 'lead': 'supervisor'},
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


if __name__ == '__main__':
    unittest.main()
