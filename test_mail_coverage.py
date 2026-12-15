"""Every email the mailbox lists must end with a recorded outcome. Offline: Graph is faked."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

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

    def __init__(self, trial):
        self.trial = trial


class MailCoverageTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.trial = store.Trial(Path(tmp.name) / 'out', Path(tmp.name) / 'state')
        self.addCleanup(self.trial.close)
        self.server = FakeServer(self.trial)

    def run_batch(self, ids, skip=(), crash=(), stop_after=None, newest='2026-12-15T00:00:00Z',
                  complete=True, retries=0):
        self.since_seen = []
        def fake_fetch(tenant, client, mailbox, limit, progress, *, since=None, on_listed=None,
                       on_skip=None, on_retry=None, session=None, already=None):
            self.since_seen.append(since)
            for n in range(retries):
                on_retry(n + 1, 2 ** (n + 1), '邮件服务暂时限流，请稍后手动重试。')
            on_listed(list(ids), {'complete': complete, 'newest': newest})
            for n, eid in enumerate(ids):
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
            return app.api(self.server, '/graph', b'{"intent":"READ_PERSONAL_INBOX_SINCE_LAST","auto":false}', {})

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
