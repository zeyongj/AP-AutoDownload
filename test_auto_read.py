"""Timed reads while the app is open. Offline: sign-in and Graph are faked."""
import json
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

import app
import graph_reader
import store

RAW = Path(__file__).with_name('example.eml').read_bytes()


def mail(n):
    return RAW.replace(b'Message-ID: <', b'Message-ID: <auto%d.' % n, 1)


class FakeSession:
    made = []

    gate = None

    def __init__(self, tenant, client, progress, *, renew=False, shared=False):
        if FakeSession.gate:
            FakeSession.gate.wait(5)  # the browser sign-in is still open
        self.renew = renew
        self.shared = shared
        self.closed = False
        FakeSession.made.append(self)

    def close(self):
        self.closed = True


class Server:
    progress = ''
    stopping = False

    def __init__(self, trial):
        self.trial = trial
        self.auto = None
        self.auto_last = None
        self.auto_paused = ''
        self.auto_runs = 0
        self.lock = threading.RLock()
        self.reader = app.Reader()


TENANT = '12345678-1111-2222-3333-0123456789ab'
CLIENT = '11111111-2222-3333-4444-555555555555'
START = dict(intent='AUTO_READ_PERSONAL_INBOX_WHILE_OPEN', tenant=TENANT, client=CLIENT, every=30, auto=False)


class AutoReadTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.trial = store.Trial(Path(tmp.name) / 'out', Path(tmp.name) / 'state')
        self.addCleanup(self.trial.close)
        self.server = Server(self.trial)
        FakeSession.made = []
        FakeSession.gate = None
        self.sessions_seen = []
        self.mailboxes = []
        self.mail = iter(range(1, 100))
        self.fail_with = None
        def fake_fetch(tenant, client, mailbox, limit, progress, *, since=None, on_listed=None,
                       on_skip=None, on_retry=None, session=None, already=None, **kw):
            self.sessions_seen.append(session)
            self.mailboxes.append(mailbox)
            if self.fail_with:
                on_listed([], {'complete': True, 'newest': None})
                raise self.fail_with
            n = next(self.mail)
            on_listed(['m%d' % n], {'complete': True, 'newest': '2026-12-15T00:%02d:00Z' % n})
            yield 'm%d' % n, mail(n)
        for target in (patch.object(graph_reader, 'fetch', fake_fetch),
                       patch.object(graph_reader, 'Session', FakeSession)):
            target.start()
            self.addCleanup(target.stop)

    def call(self, path, arg):
        r = app.api(self.server, path, json.dumps(arg).encode(), {})
        if isinstance(r, dict) and r.get('started'):
            # Reads run in the background; wait for this one and return what the page would get.
            self.server.reader.thread.join(10)
            status = app.read_status(self.server)
            if status['message']:
                raise store.Problem(status['message'])
            return status['outcome']
        return r

    def test_start_signs_in_once_with_renewal_and_reads_right_away(self):
        r = self.call('/auto-start', START)
        self.assertEqual(len(FakeSession.made), 1)
        self.assertTrue(FakeSession.made[0].renew)
        self.assertEqual(len(r['reports']), 1)
        self.assertEqual(r['autoState']['on'], True)
        self.assertEqual(r['autoState']['every'], 30)
        self.assertEqual(r['autoState']['last']['imported'], 1)
        self.assertNotIn('signin', r)
        self.assertIs(self.sessions_seen[0], FakeSession.made[0])
        actions = [e['action'] for e in self.trial.history()['events']]
        self.assertIn('定时读取', actions)

    def test_start_needs_confirmation_and_a_known_interval(self):
        with self.assertRaises(store.Problem):
            self.call('/auto-start', dict(START, intent='READ_PERSONAL_INBOX_SINCE_LAST'))
        with self.assertRaises(store.Problem):
            self.call('/auto-start', dict(START, every=7))
        self.call('/auto-start', START)
        with self.assertRaises(store.Problem):
            self.call('/auto-start', START)
        self.assertEqual(len(FakeSession.made), 1)

    def test_five_and_ten_minute_intervals(self):
        for every in (5, 10):
            r = self.call('/auto-start', dict(START, every=every))
            self.assertEqual(r['autoState']['every'], every)
            self.call('/auto-stop', {})

    def test_last_read_counts_only_new_mail(self):
        self.call('/auto-start', START)
        self.mail = iter([1])  # the same email again, e.g. re-sent
        app.auto_round(self.server)
        self.assertEqual(app.auto_status(self.server)['last']['imported'], 0)

    def test_rounds_reuse_the_in_memory_sign_in(self):
        self.call('/auto-start', START)
        app.auto_round(self.server)
        r = self.call('/graph', dict(intent='READ_PERSONAL_INBOX_SINCE_LAST'))  # "Read now"
        self.assertEqual(len(FakeSession.made), 1)
        self.assertEqual(len(self.sessions_seen), 3)
        self.assertTrue(all(s is FakeSession.made[0] for s in self.sessions_seen))
        self.assertEqual(len(r['reports']), 1)
        self.assertEqual(app.auto_status(self.server)['runs'], 3)

    def test_failed_renewal_pauses_and_clears_the_sign_in(self):
        self.call('/auto-start', START)
        self.fail_with = graph_reader.SignInNeeded('续期登录未通过（组织可能要求重新验证），自动读取已暂停，请重新登录。')
        app.auto_round(self.server)
        status = app.auto_status(self.server)
        self.assertFalse(status['on'])
        self.assertIn('重新登录', status['message'])
        self.assertTrue(FakeSession.made[0].closed)
        self.assertFalse(status['last']['ok'])

    def test_network_trouble_keeps_reading_on_schedule(self):
        self.call('/auto-start', START)
        self.fail_with = graph_reader.GraphError('连接失败或响应不完整，请检查网络和本机证书设置。')
        app.auto_round(self.server)
        status = app.auto_status(self.server)
        self.assertTrue(status['on'])
        self.assertFalse(status['last']['ok'])
        self.assertFalse(FakeSession.made[0].closed)

    def test_stops_after_twelve_hours(self):
        self.call('/auto-start', START)
        self.server.auto.deadline = time.time() - 1
        app.auto_round(self.server)
        self.assertEqual(len(self.sessions_seen), 1)  # no further read
        status = app.auto_status(self.server)
        self.assertFalse(status['on'])
        self.assertIn('12', status['message'])
        self.assertTrue(FakeSession.made[0].closed)

    def test_stop_clears_the_sign_in(self):
        self.call('/auto-start', START)
        status = self.call('/auto-stop', {})
        self.assertFalse(status['on'])
        self.assertEqual(status['message'], '')
        self.assertTrue(FakeSession.made[0].closed)
        app.auto_round(self.server)
        self.assertEqual(len(self.sessions_seen), 1)
        # a manual read after stopping signs in again
        self.call('/graph', dict(intent='READ_PERSONAL_INBOX_SINCE_LAST', tenant=TENANT, client=CLIENT))
        self.assertIsNone(self.sessions_seen[-1])

    def test_page_stays_usable_while_signing_in_and_reading(self):
        FakeSession.gate = threading.Event()
        started = app.api(self.server, '/auto-start', json.dumps(START).encode(), {})
        self.assertTrue(started['started'])  # answered at once, not after the sign-in
        self.assertTrue(app.read_status(self.server)['running'])
        app.api(self.server, '/info', b'{}', {})  # other requests are not blocked meanwhile
        app.api(self.server, '/history', b'{}', {})
        with self.assertRaisesRegex(store.Problem, '正在读取'):
            app.api(self.server, '/graph', json.dumps(dict(START, intent='READ_PERSONAL_INBOX_SINCE_LAST')).encode(), {})
        FakeSession.gate.set()
        self.server.reader.thread.join(10)
        status = app.read_status(self.server)
        self.assertFalse(status['running'])
        self.assertEqual(len(status['outcome']['reports']), 1)
        self.assertTrue(status['autoState']['on'])

    def test_scheduled_round_waits_while_another_read_runs(self):
        self.call('/auto-start', START)
        self.assertTrue(app.begin_read(self.server, 'read'))  # e.g. "Read now" still running
        before = time.time()
        app.auto_round(self.server)
        self.assertEqual(len(self.sessions_seen), 1)  # no second read at the same time
        self.assertGreaterEqual(self.server.auto.next, before + 55)  # tries again in about a minute
        app.run_read(self.server, lambda: None)
        app.auto_round(self.server)
        self.assertEqual(len(self.sessions_seen), 2)

    def test_shared_mailbox_is_a_local_setting(self):
        self.call('/auto-start', dict(START, mailbox=' AP@Example.com '))
        self.assertTrue(FakeSession.made[0].shared)
        self.assertEqual(self.mailboxes, ['ap@example.com'])
        self.assertEqual(self.trial.settings(), dict(tenant=TENANT, client=CLIENT, mailbox='ap@example.com'))
        info = app.api(self.server, '/info', b'{}', {})
        self.assertEqual(info['settings']['mailbox'], 'ap@example.com')
        self.call('/auto-stop', {})
        with self.assertRaises(store.Problem):
            self.call('/auto-start', dict(START, mailbox='ap@example.com/../other'))
        self.assertEqual(len(FakeSession.made), 1)  # refused before any sign-in


if __name__ == '__main__':
    unittest.main()
