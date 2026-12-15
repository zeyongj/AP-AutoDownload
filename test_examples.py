"""Acceptance checks for the fictional Auto Download mailbox.

All PDFs and SQLite files created during a test stay in a temporary directory.
No test contacts a mail provider, loads user data or calls an OCR service.
"""
from contextlib import closing
from email import policy
from email.parser import BytesParser
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import wave

from app import examples
from documents import analyze_mail
from store import Trial
from tools.build_examples import build


class FictionalMailboxTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Derive scenario order from the file names, not a calendar or locale.
        cls.mail = {1 if p.name == 'example.eml' else int(p.stem.split('-')[0]): p.read_bytes()
                    for p in examples()}
        with TemporaryDirectory() as tmp:
            cls.reports = {n: analyze_mail(raw, Path(tmp)/str(n), use_ocr=False)
                           for n, raw in cls.mail.items()}

    def test_scenarios_have_unique_ids_and_reserved_domains(self):
        self.assertEqual(set(self.mail), set(range(1, 21)))
        seen = set()
        for raw in self.mail.values():
            msg = BytesParser(policy=policy.default).parsebytes(raw)
            self.assertNotIn(msg['Message-ID'], seen)
            seen.add(msg['Message-ID'])
            for name in ('From', 'To'):
                for address in msg[name].addresses:
                    self.assertTrue(address.domain.endswith(('.invalid', '.example')))

    def test_generated_examples_are_reproducible(self):
        first = build()
        self.assertEqual(len(first), 14)
        self.assertEqual(first, build())
        for filename, generated in first.items():
            with self.subTest(filename=filename):
                self.assertEqual((Path(__file__).parent/'examples'/filename).read_bytes(), generated)

    def test_order_before_invoice_and_same_number_across_suppliers(self):
        a, = self.reports[7]['invoices']
        b, = self.reports[8]['invoices']
        self.assertEqual((a['pages'], a['support']), ([2], [1]))
        self.assertEqual((a['number'], b['number']), ('000817', '000817'))
        self.assertNotEqual(a['vendor'], b['vendor'])
        self.assertEqual((a['currency'], a['amount']), ('CAD', '1050.00'))
        self.assertEqual((b['currency'], b['amount']), ('EUR', '450.00'))

    def test_two_identically_named_parts_yield_distinct_invoices(self):
        report = self.reports[9]
        self.assertEqual(len(set(report['files'])), 2)
        self.assertEqual([(i['number'], i['currency'], i['amount'], i['pages'])
                          for i in report['invoices']],
                         [('HE-301', 'USD', '320.00', [1]), ('HE-302', 'USD', '280.00', [2])])

    def test_resend_and_revision_preserve_original(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp)/'out'
            with closing(Trial(out, Path(tmp)/'state')) as trial:
                reports = []
                for n in (10, 11, 12):
                    reports.append(trial.import_mail(self.mail[n], 'example', ocr=False, auto=True))
                    file, = out.glob('*.pdf')
                    if n == 10:
                        original = file.read_bytes()
                    self.assertEqual(file.read_bytes(), original)
                self.assertEqual(trial.history()['mail'], 3)
                self.assertEqual(trial.history()['files'], 1)
                self.assertIn('INQUIRY', reports[1]['labels'])
                self.assertTrue(reports[1]['invoices'][0].get('result'))
                self.assertTrue(reports[2]['errors'])
                self.assertEqual([r['invoices'][0]['amount'] for r in reports],
                                 ['367.50', '367.50', '399.00'])

    def test_review_gates_for_bank_body_support_currency_and_missing_page(self):
        for n in (13, 14, 15, 17, 19):
            with self.subTest(n=n):
                invoices = self.reports[n]['invoices']
                self.assertTrue(invoices)
                self.assertTrue(all(i['warnings'] for i in invoices))
        self.assertIn('收款', ' '.join(self.reports[13]['warnings']))
        body, = self.reports[14]['invoices']
        self.assertEqual((body['pages'], body['currency'], body['amount']), ([], 'CNY', '688.00'))
        self.assertEqual([i['support'] for i in self.reports[15]['invoices']], [[], []])
        self.assertFalse(self.reports[17]['invoices'][0]['currency'])

    def test_statement_lines_and_credits_are_not_new_invoices(self):
        mixed = self.reports[16]
        self.assertEqual(set(mixed['labels']), {'INVOICE', 'STATEMENT'})
        invoice, = mixed['invoices']
        self.assertEqual((invoice['number'], invoice['pages'], invoice['support']), ('AM-0063', [2], []))
        self.assertIn('CREDIT', self.reports[18]['labels'])
        self.assertFalse(self.reports[18]['invoices'])

    def test_synthetic_voicemail_is_classified_without_transcription(self):
        self.assertIn('VOICE', self.reports[20]['labels'])
        self.assertFalse(self.reports[20]['invoices'])
        msg = BytesParser(policy=policy.default).parsebytes(self.mail[20])
        tone, = msg.iter_attachments()
        with wave.open(BytesIO(tone.get_payload(decode=True))) as sound:
            self.assertEqual((sound.getframerate(), sound.getnframes()), (8000, 2000))


if __name__ == '__main__':
    unittest.main()
