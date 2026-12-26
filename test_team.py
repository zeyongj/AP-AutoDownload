"""Offline authorization tests using generated secrets, fictional IDs and no network."""
from email.message import Message
import json
import os
from pathlib import Path
import secrets
import tempfile
import unittest

from team import Team


class TeamTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.cfg = Path(tmp.name) / 'team.json'
        self.raw = dict(origin='https://ap.example.invalid',
                        gatewayKey=secrets.token_urlsafe(32),
                        users={'staff-001': 'scanner', 'staff-002': 'supervisor'})
        self.write()
        self.team = Team(self.cfg)

    def write(self, **changes):
        self.cfg.write_text(json.dumps(dict(self.raw, **changes)), encoding='utf8')
        self.cfg.chmod(0o600)

    def headers(self, user='staff-001'):
        headers = Message()
        headers['X-AP-User'] = user
        headers['X-AP-Gateway'] = self.raw['gatewayKey']
        return headers

    def test_exact_origin_and_nonstandard_https_port(self):
        self.assertEqual(self.team.origin, self.raw['origin'])
        self.assertEqual(self.team.host, 'ap.example.invalid')
        for value, expected in [('AP.example.invalid:443', 'ap.example.invalid'),
                                ('ap.example.invalid:8443', 'ap.example.invalid:8443'),
                                ('[::1]:1234', '[::1]:1234')]:
            self.write(origin='https://' + value)
            team = Team(self.cfg)
            self.assertEqual(team.host, expected)
            self.assertEqual(team.origin, 'https://' + expected)

    def test_invalid_origin(self):
        for origin in ['http://ap', 'https://', 'https://u@ap', 'https://ap/',
                       'https://ap/files', 'https://ap?', 'https://ap#', 'https://ap:0',
                       'https://ap:65536', 'https://ap:', 'https://ap\n', 'https://.bad',
                       'https://bad..host', 'https://ap:abc', 'https://foo[::1]', None]:
            self.write(origin=origin)
            with self.subTest(origin=origin), self.assertRaises(ValueError):
                Team(self.cfg)

    def test_invalid_configuration_and_secret_redaction(self):
        for bad in [dict(users={}), dict(users={'staff': 'admin'}), dict(users={'': 'scanner'}),
                    dict(users={'user name': 'scanner'}), dict(users={'user': []}),
                    dict(gatewayKey='x'*50), dict(gatewayKey=secrets.token_urlsafe(30)),
                    dict(gatewayKey=secrets.token_urlsafe(34)+'+'), dict(unknown='value')]:
            self.write(**bad)
            with self.assertRaises(ValueError) as error:
                Team(self.cfg)
            self.assertNotIn(self.raw['gatewayKey'], str(error.exception))
        for bad_text in ['{', 'null', '{"users": {}, "users": {}}',
                         json.dumps(self.raw).replace('"staff-001":', '"staff-001":"supervisor","staff-001":')]:
            self.cfg.write_text(bad_text, encoding='utf8')
            with self.assertRaises(ValueError):
                Team(self.cfg)
        self.cfg.unlink()
        with self.assertRaises(ValueError):
            Team(self.cfg)

    @unittest.skipUnless(os.name == 'posix', 'POSIX configuration permissions')
    def test_config_requires_private_permissions_and_regular_file(self):
        self.cfg.chmod(0o640)
        with self.assertRaises(ValueError):
            Team(self.cfg)
        self.cfg.chmod(0o600)
        link = self.cfg.with_suffix('.link')
        link.symlink_to(self.cfg)
        with self.assertRaises(ValueError):
            Team(link)

    def test_prior_role_names_are_normalized_only_at_config_load(self):
        for first, second in [('entry', 'reviewer'), ('scanner', 'reviewer'), ('entry', 'supervisor')]:
            self.write(users={'staff-001': first, 'staff-002': second})
            before = self.cfg.read_bytes()
            team = Team(self.cfg)
            self.assertEqual(self.cfg.read_bytes(), before)
            self.assertEqual(team.role(self.headers()), 'scanner')
            self.assertEqual(team.role(self.headers('staff-002')), 'supervisor')
            for user in self.raw['users']:
                self.assertEqual(team.audit_id(user), self.team.audit_id(user))

    def test_role_requires_both_verified_headers(self):
        self.assertEqual(self.team.user(self.headers()), 'staff-001')
        self.assertEqual(self.team.role(self.headers()), 'scanner')
        self.assertEqual(self.team.role(self.headers('staff-002')), 'supervisor')
        for name in ('STAFF-001', 'staff-001 ', 'staff-003', 'staff-001,staff-002'):
            self.assertIsNone(self.team.user(self.headers(name)))
        for header in ['X-AP-Gateway', 'X-AP-User']:
            headers = self.headers()
            del headers[header]
            self.assertIsNone(self.team.role(headers))
            headers = self.headers()
            headers[header.lower()] = headers[header]
            self.assertIsNone(self.team.role(headers))
        for key in (None, self.team.key('staff-002'), 'é', self.raw['gatewayKey']+' '):
            self.assertIsNone(self.team.role({'X-AP-Gateway': key, 'X-AP-User': 'staff-001'}))

    def test_route_matrix_fails_closed(self):
        shared = 'team-status queue queue-action info import history dashboard outputs page pdf-page download express-copy hold reopen auto-status claim-check'
        review = 'audit release-hold roster roster-add roster-remove claim-publish publish'
        denied = 'sample graph read-status auto-start auto-stop progress open stop express-preference unknown'
        for role in ('scanner', 'supervisor', 'entry', 'reviewer', None, 'admin'):
            for route in shared.split():
                self.assertEqual(self.team.allowed(role, '/'+route), role in ('scanner','supervisor'))
            for route in review.split():
                self.assertEqual(self.team.allowed(role, '/'+route), role == 'supervisor')
            for route in denied.split():
                self.assertFalse(self.team.allowed(role, '/'+route))
            for path in (None, '/', '/info?', '//info', '/info/', '/INFO', '/info#fragment'):
                self.assertFalse(self.team.allowed(role, path))

    def test_distinct_session_and_audit_domains(self):
        a, b = self.raw['users']
        other = Team(self.cfg)
        self.assertEqual(self.team.key(a), self.team.key(a))
        self.assertNotEqual(self.team.key(a), self.team.key(b))
        self.assertNotEqual(self.team.key(a), self.team.audit_id(a))
        self.assertNotEqual(self.team.key(a), other.key(a))
        self.assertEqual(self.team.audit_id(a), other.audit_id(a))
        self.assertNotEqual(self.team.audit_id(a), self.team.audit_id(b))
        self.write(gatewayKey=secrets.token_urlsafe(32))
        self.assertNotEqual(Team(self.cfg).audit_id(a), self.team.audit_id(a))
        for method in (self.team.key, self.team.audit_id):
            with self.assertRaises(ValueError):
                method('not-listed')


if __name__ == '__main__':
    unittest.main()
