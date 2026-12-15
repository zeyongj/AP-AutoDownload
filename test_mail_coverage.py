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

    def __init__(self, trial):
        self.trial = trial


class MailCoverageTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.trial = store.Trial(Path(tmp.name) / 'out', Path(tmp.name) / 'state')
        self.addCleanup(self.trial.close)
        self.server = FakeServer(self.trial)

    def run_batch(self, ids, skip=(), crash=(), stop_after=None):
        def fake_fetch(tenant, client, mailbox, limit, progress, *, on_listed=None, on_skip=None):
            on_listed(list(ids))
            for n, eid in enumerate(ids):
                if stop_after is not None and n == stop_after:
                    raise graph_reader.GraphError('邮件服务暂时限流，请稍后手动重试。')
                if eid in skip:
                    on_skip(eid, '原信大于 32 MiB，已跳过，需人工核对。')
                    continue
                yield eid, (b'' if eid in crash else mail(int(eid.strip('m'))))
        real = self.trial.import_mail
        def import_mail(raw, **kw):
            if not raw:
                raise OSError('disk full')
            return real(raw, **kw)
        with patch.object(graph_reader, 'fetch', fake_fetch), \
             patch.object(self.trial, 'import_mail', side_effect=import_mail):
            return app.api(self.server, '/graph', b'{"intent":"READ_PERSONAL_INBOX_50","auto":false}', {})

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

    def test_clean_batch_reconciles(self):
        c = self.run_batch(['m1', 'm2'])['reconcile']
        self.assertTrue(c['ok'])
        self.assertEqual((c['listed'], c['recorded'], c['imported']), (2, 2, 2))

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
