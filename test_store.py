"""Offline end-to-end checks of the trial's actual local inbox and PDF workflows."""
import hashlib
import io
import json
import os
from email import policy
from email.parser import BytesParser
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from pypdf import PdfReader
import store


class StoreTrialTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = Path(__file__).with_name('example.eml').read_bytes()

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.out = self.root / 'Trial invoices 试用'
        self.state = self.root / 'state'
        self.trial = store.Trial(self.out, self.state)
        self.addCleanup(lambda: self.trial.close())

    def restart(self):
        cache = Path(self.trial.cache.name)
        self.trial.close()
        self.assertFalse(cache.exists())
        self.trial = store.Trial(self.out, self.state)

    def read(self, raw=None, **kwargs):
        return self.trial.import_mail(self.raw if raw is None else raw, ocr=False, **kwargs)

    def snapshot(self):
        return {p.name: (p.stat().st_mtime_ns, hashlib.sha256(p.read_bytes()).hexdigest())
                for p in self.out.glob('*.pdf')}

    def test_two_pdfs_with_expected_page_maps_and_body(self):
        r = self.read()
        self.assertFalse(r['warnings'] or r['errors'])
        self.assertEqual(self.trial.history()['files'], 2)
        self.assertEqual(len(self.snapshot()), 2)
        expected = {'NM-1048': ([1,2], [4,5], 5), 'NM-1049': ([3], [4], 3)}
        self.assertEqual(len(r['filesMade']), len(expected))
        for item in r['filesMade']:
            key, = [k for k in expected if k in item['name']]
            ids, support, n = expected.pop(key)
            self.assertEqual((json.loads(item['inv_ids']), json.loads(item['support']), item['pages']),
                             (ids, support, n))
            doc = PdfReader(io.BytesIO((self.out/item['name']).read_bytes()), strict=True)
            self.assertEqual(len(doc.pages), n)
            self.assertNotIn('SOURCE EMAIL', doc.pages[0].extract_text())
            rendered = doc.pages[-1].extract_text()
            for line in r['body'].splitlines():
                if line.strip():
                    self.assertIn(line.strip(), rendered)
            self.assertIn(r['headers']['Subject'], rendered)
            self.assertIn(r['headers']['From'], rendered)
        self.assertFalse(expected)
        self.assertFalse(list(self.out.glob('*.part')))

    def test_reimport_in_session_and_restart_no_rebuild(self):
        first = self.read(source='mock-source-1')
        for path in self.out.glob('*.pdf'):
            os.utime(path,(1600000000,1600000000))
        stable = self.snapshot()
        self.assertEqual(len(stable), 2)
        with patch.object(store, 'invoke', side_effect=AssertionError('Unexpected read or build')):
            again = self.read(source='mock-source-2')
            self.assertTrue(again['repeated'])
            self.assertEqual(first['mid'], again['mid'])
            self.restart()
            saved = self.read()
            self.assertTrue(saved['repeated'])
            self.assertTrue(saved['prior'])
            self.assertEqual(len(saved['filesMade']), 2)
        self.assertEqual(self.trial.history()['mail'], 1)
        self.assertEqual(self.snapshot(), stable)
        reread = self.trial.reopen(saved['mid'], ocr=False)
        self.assertEqual(len(reread['invoices']), 2)
        self.assertEqual(self.snapshot(), stable)

    def test_changed_cover_letter_is_new_mail_not_new_invoices(self):
        first = self.read()
        old = self.snapshot()
        m = BytesParser(policy=policy.default).parsebytes(self.raw)
        m.replace_header('Subject', 'Payment status')
        m.replace_header('Message-ID', '<new-message@northline.example>')
        m.get_body().set_content('When can we expect payment? Resending our two invoices.')
        followup = self.read(m.as_bytes(policy=policy.SMTP), source='second')
        self.assertNotEqual(first['mid'], followup['mid'])
        self.assertIn('INQUIRY', followup['labels'])
        self.assertEqual(len(followup['invoices']), 2)
        self.assertEqual(self.trial.history()['mail'], 2)
        self.assertEqual(self.trial.history()['files'], 2)
        self.assertTrue(all('关联' in i.get('result', '') for i in followup['invoices']))
        self.assertEqual(self.snapshot(), old)

    def test_only_analysis_then_explicit_one_invoice(self):
        r = self.read(auto=False)
        self.assertFalse(self.snapshot())
        self.assertEqual(self.trial.history()['files'], 0)
        i = r['invoices'][0]
        with self.assertRaises(store.Problem):
            self.trial.publish(r['mid'], i)
        self.assertFalse(self.snapshot())
        approved = dict(i, confirm=True)
        self.trial.publish(r['mid'], approved)
        one = self.snapshot()
        self.assertEqual(len(one), 1)
        self.assertIn('NM-1048', next(iter(one)))
        self.trial.publish(r['mid'], approved)
        self.assertEqual(self.snapshot(), one)
        self.assertEqual(len(self.trial.get(r['mid'])['filesMade']), 1)

    def test_cannot_rename_same_pages_or_reuse_as_support(self):
        r = self.read(auto=False)
        a,b = r['invoices']
        self.trial.publish(r['mid'], dict(a, confirm=True))
        before = self.snapshot()
        for change in (dict(a, number='wrong-key'), dict(b, pages=[2,3]), dict(b, support=[1]),
                       dict(b, pages=[5], support=[]), dict(b, pages=[3,3]), dict(b, support=[3])):
            with self.subTest(change=change), self.assertRaises(store.Problem):
                self.trial.publish(r['mid'], dict(change, confirm=True))
        self.assertEqual(self.snapshot(), before)
        # Explicitly shared supporting pages remain legal for the other invoice.
        self.trial.publish(r['mid'], dict(b, confirm=True))
        self.assertEqual(len(self.snapshot()), 2)

    def test_missing_ticket_number_not_accepted(self):
        r = self.read(auto=False)
        i = r['invoices'][0]
        for number in ['', '   ', None, ['not', 'text'], '---']:
            with self.subTest(number=number), self.assertRaises(store.Problem):
                self.trial.publish(r['mid'], dict(i, number=number, confirm=True))
        self.assertFalse(self.snapshot())

    def test_invalid_manual_fields_or_pages_never_publish(self):
        r = self.read(auto=False)
        i = r['invoices'][0]
        for invalid in (dict(vendor=''),dict(buyer=''),dict(date='2025-02-30'),
                        dict(amount='NaN'),dict(currency='CAD$'),dict(pages=[0]),
                        dict(pages=[True]),dict(pages=[80]),dict(support=[-1]),
                        dict(pages=[]),dict(pages=[1],body='fabricated')):
            with self.subTest(invalid=invalid), self.assertRaises(store.Problem):
                self.trial.publish(r['mid'], dict(i,confirm=True,**invalid))
        self.assertFalse(self.snapshot())

    def test_same_ticket_different_amount_preserves_original(self):
        r = self.read(auto=False)
        one = dict(r['invoices'][0],confirm=True)
        self.trial.publish(r['mid'],one)
        stable = self.snapshot()
        with self.assertRaises(store.Problem):
            self.trial.publish(r['mid'],dict(one, amount='102.05'))
        self.assertEqual(self.snapshot(), stable)
        self.assertEqual(self.trial.ledger.issues()[0]['status'], 'CONFLICT')

    def test_reexported_pdf_with_spelling_variants_is_held_as_duplicate(self):
        first = self.read(auto=True)
        self.assertEqual(len(list(self.out.glob('*.pdf'))), 2)
        msg = BytesParser(policy=policy.default).parsebytes(self.raw)
        msg.replace_header('Message-ID', '<re-export@example.invalid>')
        for part in msg.iter_attachments():
            if part.get_content_type() == 'application/pdf':
                part.set_content(part.get_payload(decode=True) + b'\n%re-exported\n', 'application', 'pdf',
                                 filename=part.get_filename())
        r = self.read(msg.as_bytes(), auto=False)
        self.assertNotEqual(r['mid'], first['mid'])
        stable = self.snapshot()
        one = dict(r['invoices'][0], vendor=r['invoices'][0]['vendor'] + ' Ltd.', confirm=True)
        two = dict(r['invoices'][1], number=r['invoices'][1]['number'].replace('-', ''), confirm=True)
        for variant in (one, two):
            with self.assertRaisesRegex(store.Problem, '疑似重复'):
                self.trial.publish(r['mid'], variant)
        self.assertEqual(self.snapshot(), stable)
        self.assertIn('已生成', self.trial.publish(r['mid'], dict(two, allowDuplicate=True)))
        self.assertEqual(len(list(self.out.glob('*.pdf'))), 3)
        self.assertIn('人工确认非重复', [e['action'] for e in self.trial.history()['events']])

    def test_exceptions_and_history_do_not_expose_payload(self):
        secret = 'private-sensitive-value@example.invalid'
        err = subprocess.CalledProcessError(1, secret, output=secret, stderr=secret)
        with patch.object(store.subprocess, 'run', side_effect=err):
            result = self.read(source=secret)
        self.assertTrue(result['fatal'])
        self.assertTrue(result['warnings'])
        self.assertNotIn(secret, json.dumps(result))
        self.assertNotIn(secret, json.dumps(self.trial.history()))
        self.assertFalse(self.snapshot())
        self.restart()
        self.assertNotIn(secret.encode(), (self.state/'history.sqlite3').read_bytes())
        with patch.object(store, 'invoke', side_effect=AssertionError('Auto retry forbidden')):
            saved = self.read()
        self.assertTrue(saved['warnings'])
        self.assertFalse(self.snapshot())

    def test_headerless_message_is_paused_and_logged(self):
        bad = self.read(b'not a valid email\n\nconfidential payload')
        self.assertTrue(bad['fatal'])
        self.assertNotIn('confidential payload', json.dumps(bad))
        self.assertFalse(self.snapshot())
        self.assertEqual(self.trial.history()['mail'], 1)
        self.assertTrue(self.trial.history()['events'])

    def test_interrupted_build_retains_anonymous_failure_and_waits(self):
        r = self.read(auto=False)
        candidate = dict(r['invoices'][1],confirm=True)
        secret = 'sensitive filesystem details'
        with patch.object(store,'invoke',side_effect=OSError(secret)), self.assertRaises(store.Problem) as exc:
            self.trial.publish(r['mid'],candidate)
        self.assertNotIn(secret,str(exc.exception))
        self.assertNotIn(secret,json.dumps(self.trial.history()))
        self.assertFalse(self.snapshot())
        self.assertEqual(self.trial.ledger.issues()[0]['status'],'WAIT')
        self.restart()
        pending = self.read()
        self.assertFalse(self.snapshot())
        self.assertTrue(pending['repeated'])
        loaded = self.trial.reopen(r['mid'],ocr=False)
        self.assertFalse(self.snapshot())
        self.trial.publish(loaded['mid'], candidate)
        self.assertEqual(len(self.snapshot()),1)

    def test_real_preview_and_cache_cleanup(self):
        r = self.read(auto=False)
        preview = self.trial.preview(r['mid'],1)
        self.assertTrue(preview.startswith(b'\xff\xd8'))
        self.assertTrue((self.trial.path(r['mid'])/'mail.eml').exists())
        self.restart()
        with self.assertRaises(store.Problem):
            self.trial.get(r['mid'])
        self.assertFalse(self.snapshot())

    def test_untrusted_source_is_hashed_not_used_as_a_filename(self):
        secret='../../not-a-real-mailbox-path@example.invalid'
        r = self.read(source=secret,auto=False)
        self.assertEqual(r['mid'],hashlib.sha256(self.raw).hexdigest())
        self.assertNotIn(secret,json.dumps(self.trial.history()))
        with self.assertRaises(store.Problem):
            self.trial.path('../file')
        self.restart()
        db=(self.state/'history.sqlite3').read_bytes()
        self.assertNotIn(secret.encode(),db)
        self.assertNotIn(r['headers']['Subject'].encode(),db)
        self.assertNotIn(r['body'].encode(),db)


if __name__=='__main__':
    unittest.main()
