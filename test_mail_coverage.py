"""Every email the mailbox lists must end with a recorded outcome. Offline: Graph is faked."""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

import app
import graph_reader
import store

RAW = Path(__file__).with_name('example.eml').read_bytes()


def mail(n):
    return RAW.replace(b'Message-ID: <', b'Message-ID: <n%d.' % n, 1)


class FakeServer:
    progress = ''
    auto = None
    auto_runs = 0
    auto_last = None
    auto_paused = ''
    stopping = False

    def __init__(self, trial):
        self.trial = trial
        self.lock = threading.RLock()
        self.reader = app.Reader()


BODY = json.dumps(dict(intent='READ_PERSONAL_INBOX_SINCE_LAST', auto=False,
                       tenant='12345678-1111-2222-3333-0123456789ab',
                       client='11111111-2222-3333-4444-555555555555')).encode()


class MailCoverageTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.trial = store.Trial(Path(tmp.name) / 'out', Path(tmp.name) / 'state')
        self.addCleanup(self.trial.close)
        self.server = FakeServer(self.trial)

    def run_batch(self, ids, skip=(), crash=(), stop_after=None, newest='2026-12-15T00:00:00Z',
                  complete=True, retries=0, exit_after=None):
        self.since_seen = []
        self.caps = []
        def fake_fetch(tenant, client, mailbox, limit, progress, *, since=None, on_listed=None,
                       on_skip=None, on_retry=None, session=None, already=None, attempted=None,
                       cap=None, subfolders=False):
            self.since_seen.append(since)
            self.caps.append(cap)
            self.assertTrue(subfolders)  # the inbox and all its subfolders
            for n in range(retries):
                on_retry(n + 1, 2 ** (n + 1), '邮件服务暂时限流，请稍后手动重试。')
            on_listed(list(ids), {'complete': complete, 'newest': newest})
            for n, eid in enumerate(ids):
                if exit_after is not None and n == exit_after:
                    self.server.stopping = True
                if stop_after is not None and n == stop_after:
                    raise graph_reader.GraphError('邮件服务暂时限流，请稍后手动重试。')
                if eid in skip:
                    on_skip(eid, '原信大于 32 MiB，已跳过，需人工核对。', 'skipped')
                    continue
                if already and already(eid):
                    continue
                yield eid, (b'' if eid in crash else mail(int(eid.strip('m'))))
        real = self.trial.import_mail
        def import_mail(raw, **kw):
            if not raw:
                raise OSError('disk full')
            return real(raw, **kw)
        with patch.object(graph_reader, 'fetch', fake_fetch), \
             patch.object(self.trial, 'import_mail', side_effect=import_mail):
            started = app.api(self.server, '/graph', BODY, {})
            self.assertTrue(started['started'])
            self.server.reader.thread.join(30)
            status = app.read_status(self.server)
            self.assertEqual(status['message'], '')
            return status['outcome']

    def test_skip_crash_and_stop_each_get_an_outcome(self):
        r = self.run_batch(['m1', 'm2', 'm3', 'm4', 'm5'], skip={'m2'}, crash={'m3'}, stop_after=4)
        c = r['reconcile']
        self.assertEqual((c['listed'], c['recorded']), (5, 5))
        self.assertEqual((c['imported'], c['skipped'], c['failed'], c['not_read']), (2, 1, 1, 1))
        self.assertTrue(c['stopped'])
        self.assertFalse(c['ok'])
        self.assertEqual(len(r['reports']), 2)  # the crash on m3 did not end the batch
        self.assertTrue(any('本批未读完' in n for n in r['notes']))
        actions = [e['action'] for e in self.trial.history()['events']]
        self.assertIn('邮箱对账', actions)

    def test_overlap_does_not_download_known_mail_again(self):
        first = self.run_batch(['m1', 'm2'])
        self.assertEqual(len(first['reports']), 2)
        second = self.run_batch(['m2', 'm3'], newest='2026-12-15T00:05:00Z')
        self.assertEqual(len(second['reports']), 1)  # only m3 was downloaded and analysed
        c = second['reconcile']
        self.assertEqual((c['listed'], c['recorded'], c['imported']), (2, 2, 2))
        self.assertTrue(c['ok'])
        reasons = [r['reason'] for r in self.trial.db.execute(
            'SELECT reason FROM graph_items WHERE batch=(SELECT max(batch) FROM graph_batches)')]
        self.assertIn('此前已导入，未重复下载', reasons)

    def test_clean_batch_reconciles(self):
        c = self.run_batch(['m1', 'm2'])['reconcile']
        self.assertTrue(c['ok'])
        self.assertEqual((c['listed'], c['recorded'], c['imported']), (2, 2, 2))

    def test_skipped_is_accounted_for_but_does_not_reconcile_cleanly(self):
        c = self.run_batch(['m1'], skip={'m1'})['reconcile']
        self.assertTrue(c['advanced'])
        self.assertFalse(c['ok'])
        self.assertTrue(any('人工核对' in n for n in c['notes']))

    def test_more_exceptions_than_cap_do_not_block_new_mail(self):
        self.run_batch(['m1', 'm2', 'm3'], skip={'m1', 'm2'}, crash={'m3'})
        rows = [{'id': 'm%d' % i, 'receivedDateTime': '2026-12-15T00:00:00Z'} for i in range(1, 6)]
        with patch.object(graph_reader, 'CAP', 2), \
             patch.object(graph_reader, '_folders', return_value=['inbox']), \
             patch.object(graph_reader, '_items', return_value=iter(rows)), \
             patch.object(graph_reader, '_get') as read, \
             patch.object(graph_reader, '_read', side_effect=[mail(4), mail(5)]):
            result = app.read_inbox(self.server, '', '', False, False, session=Mock(shared=False))
        self.assertEqual([c.args[0].split('/')[-2] for c in read.call_args_list], ['m4', 'm5'])
        c = result['reconcile']
        self.assertEqual((c['listed'], c['imported'], c['deferred']), (2, 2, 3))
        self.assertFalse(c['ok'])
        self.assertTrue(any('另有 3 封' in n for n in c['notes']))
        self.assertTrue(any('另有 3 封' in e['info'] for e in self.trial.history()['events']))
        self.assertEqual(self.trial.attempted_sources(['m1', 'm2', 'm3', 'm4', 'm5']),
                         dict(m1='skipped', m2='skipped', m3='failed', m4='imported', m5='imported'))

    def test_coverage_is_scoped_and_incomplete_imports_remain_unseen(self):
        self.run_batch(['m1'])
        other = 'ap@example.com'
        self.assertTrue(self.trial.known_imports(['m1']))
        self.assertFalse(self.trial.known_imports(['m1'], mailbox=other))
        ids = ['m1', 'm2', 'm3']
        batch = self.trial.begin_batch(ids, mailbox=other)
        self.trial.record_item(batch, 'm1', 'skipped')
        self.trial.record_item(batch, 'm2', 'imported', mid='missing-summary')
        self.trial.finish_batch(batch, ids, stopped='stopped', mailbox=other)
        self.assertEqual(self.trial.attempted_sources(ids, mailbox=other.upper()), {'m1': 'skipped'})
        self.assertEqual(self.trial.attempted_sources(ids), {'m1': 'imported'})
        self.assertFalse(any('example' in key for key, in self.trial.db.execute(
            'SELECT scope FROM graph_batch_scope')))

    def test_legacy_unscoped_import_is_preserved_without_guessing_the_mailbox(self):
        self.run_batch(['m1'])
        with self.trial.db:
            self.trial.db.execute('DELETE FROM graph_batch_scope')
        self.assertFalse(self.trial.known_imports(['m1']))
        self.assertFalse(self.trial.known_imports(['m1'], mailbox='ap@example.com'))
        self.assertEqual(self.trial.db.execute('SELECT count(*) FROM graph_items').fetchone()[0], 1)

    def test_watermark_moves_only_after_a_complete_batch(self):
        self.assertTrue(self.run_batch(['m1'], newest='2026-12-15T00:00:00Z')['reconcile']['advanced'])
        self.assertEqual(self.trial.watermark(), '2026-12-15T00:00:00Z')
        r = self.run_batch(['m2', 'm3'], newest='2026-12-15T01:00:00Z', stop_after=1)
        self.assertEqual(self.since_seen, ['2026-12-14T23:45:00Z'])  # 15-minute overlap
        self.assertFalse(r['reconcile']['advanced'])
        self.assertEqual(self.trial.watermark(), '2026-12-15T00:00:00Z')  # stopped batch is read again
        self.assertTrue(any('没有前移' in n for n in r['notes']))

    def test_capped_read_is_flagged_and_continues_next_time(self):
        self.run_batch(['m1'], newest='2026-12-15T00:00:00Z')
        r = self.run_batch(['m2', 'm3'], newest='2026-12-15T02:00:00Z', complete=False)
        c = r['reconcile']
        self.assertTrue(c['capped'])
        self.assertFalse(c['ok'])  # banner turns red
        self.assertEqual(self.trial.watermark(), '2026-12-15T02:00:00Z')  # next read starts after what was read
        self.assertTrue(any('超过单次上限' in n for n in r['notes']))

    def test_weekly_look_back_covers_the_last_seven_days(self):
        # Keep the simulated messages within the actual scan window regardless of the test date.
        first = datetime.now(timezone.utc) - timedelta(minutes=30)
        def stamp(minutes):
            return (first + timedelta(minutes=minutes)).strftime('%Y-%m-%dT%H:%M:%SZ')
        self.run_batch(['m1'], newest=stamp(0))
        self.run_batch(['m2'], newest=stamp(10))
        self.assertEqual(self.caps, [1000])  # not due yet: the week starts at the first full read
        week_ago = (datetime.now(timezone.utc) - timedelta(days=8)).strftime('%Y-%m-%dT%H:%M:%SZ')
        self.trial._set_state('rescan', week_ago)
        r = self.run_batch(['m1', 'm4'], newest=stamp(20))
        since = datetime.strptime(self.since_seen[0], '%Y-%m-%dT%H:%M:%SZ')
        self.assertLess(abs(datetime.now(timezone.utc).replace(tzinfo=None) - since - timedelta(days=7)),
                        timedelta(minutes=1))
        self.assertEqual(self.caps, [app.RESCAN_CAP])
        self.assertEqual(len(r['reports']), 1)  # m1 was already imported, only m4 is new
        self.assertTrue(r['reconcile']['ok'] and r['reconcile']['rescan'])
        self.assertTrue(any('回扫' in n for n in r['notes']))
        self.run_batch(['m5'], newest=stamp(30))
        self.assertEqual(self.since_seen, [stamp(5)])  # back to normal for another week
        self.assertEqual(self.trial.watermark(), stamp(30))

    def test_each_mailbox_keeps_its_own_position(self):
        self.run_batch(['m1'], newest='2026-12-15T00:00:00Z')
        self.assertIsNone(self.trial.watermark('ap@example.com'))
        self.trial._set_state(self.trial._key('watermark', 'ap@example.com'), '2026-12-01T00:00:00Z')
        self.assertEqual(self.trial.read_from('ap@example.com'), '2026-11-30T23:45:00Z')
        self.assertEqual(self.trial.read_from(), '2026-12-14T23:45:00Z')
        keys = [k for (k,) in self.trial.db.execute('SELECT key FROM mailbox_state')]
        self.assertFalse(any('example' in k for k in keys))  # the address itself is not a key

    def test_capped_weekly_scan_pins_its_start_until_complete(self):
        t = self.trial
        t._set_state('watermark', '2026-12-15T00:00:00Z')
        previous = '2026-12-05T00:00:00Z'
        t._set_state('rescan', previous)
        start = '2026-12-08T00:00:00Z'
        check_at = datetime(2026, 12, 16)
        for complete in (False, True):
            batch = t.begin_batch([])
            c = t.finish_batch(batch, [], info={'complete': complete, 'newest': None},
                               since=start, rescan_at='2026-12-15T00:00:00Z')
            if not complete:
                self.assertTrue(c['capped'])
                self.assertEqual(t._state('rescan'), previous)
                self.assertEqual(t.rescan_from(now=check_at), start)
                self.assertTrue(any('下次将继续回扫' in n for n in c['notes']))
        self.assertIsNone(t.rescan_from(now=check_at))
        self.assertEqual(t._state('rescan'), '2026-12-15T00:00:00Z')

    def test_closing_the_app_mid_read_records_the_rest(self):
        r = self.run_batch(['m1', 'm2', 'm3'], exit_after=1)
        c = r['reconcile']
        self.assertEqual((c['listed'], c['recorded'], c['imported'], c['not_read']), (3, 3, 1, 2))
        self.assertFalse(c['advanced'])

    def test_retries_are_logged(self):
        self.run_batch(['m1'], retries=2)
        info = [e['info'] for e in self.trial.history()['events'] if e['action'] == '自动重试']
        self.assertEqual(len(info), 2)

    def test_full_batch_without_overlap_flags_possible_gap(self):
        first = self.trial.begin_batch(['a%d' % i for i in range(50)])
        for i in range(50):
            self.trial.record_item(first, 'a%d' % i, 'skipped', 'test')
        self.assertTrue(self.trial.finish_batch(first, ['a%d' % i for i in range(50)])['older'])
        fresh = ['b%d' % i for i in range(50)]
        second = self.trial.begin_batch(fresh)
        for x in fresh:
            self.trial.record_item(second, x, 'skipped', 'test')
        self.assertTrue(self.trial.finish_batch(second, fresh)['gap'])
        overlapping = ['c%d' % i for i in range(49)] + ['b0']
        third = self.trial.begin_batch(overlapping)
        for x in overlapping:
            self.trial.record_item(third, x, 'skipped', 'test')
        self.assertFalse(self.trial.finish_batch(third, overlapping)['gap'])

    def test_imported_mail_without_ledger_summary_is_a_mismatch(self):
        batch = self.trial.begin_batch(['x'])
        self.trial.record_item(batch, 'x', 'imported', mid='not-in-ledger')
        c = self.trial.finish_batch(batch, ['x'])
        self.assertEqual(c['unrecorded'], 1)
        self.assertFalse(c['ok'])
        self.assertTrue(any('对账不一致' in n for n in c['notes']))


if __name__ == '__main__':
    unittest.main()
