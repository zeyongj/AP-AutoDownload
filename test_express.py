"""Express copies preserve source pages and never record a positive accounting verdict."""
from email.message import EmailMessage
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from pypdf import PdfReader
from reportlab.pdfgen import canvas

import app
from documents import analyze_mail
from store import Problem, Trial
import test_team_http


def pdf(*sizes):
    stream = io.BytesIO()
    page = canvas.Canvas(stream, invariant=True)
    for size in sizes:
        page.setPageSize(size)
        page.rect(25, 25, 80, 80, fill=1)  # A textless scan must not invoke OCR.
        page.showPage()
    page.save()
    return stream.getvalue()


def request(*attachments, subject='Petty cash', body='Fictional example body.'):
    msg = EmailMessage()
    msg['Subject'] = subject
    msg['From'] = 'training@example.invalid'
    msg.set_content(body)
    for filename, data in attachments:
        msg.add_attachment(data, maintype='application', subtype='pdf', filename=filename)
    return msg.as_bytes()


class ExpressTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.home = Path(temporary.name)
        self.trial = Trial(self.home / 'out', self.home / 'db')
        self.addCleanup(lambda: self.trial.close())

    def test_all_three_types_preserve_unverified_status_and_integrity(self):
        for sample, kind in zip(app.claim_examples()[3:],
                                ('PETTY_CASH', 'EMPLOYEE_REIMBURSEMENT', 'CHEQUE_REQUEST')):
            raw = sample.read_bytes()
            report = self.trial.import_mail(raw, express=True)
            self.assertEqual(report['expressKind'], kind)
            self.assertIsNone(report['claim'])
            item, = report['filesMade']
            self.assertEqual(item['express'], kind)
            name, data = self.trial.verified_output(item['id'])
            self.assertTrue(name.startswith('EXPRESS_UNVERIFIED_'))
            pages = PdfReader(io.BytesIO(data)).pages
            self.assertEqual(len(pages), len(report['pages']) + 1)
            self.assertIn('SOURCE EMAIL', pages[-1].extract_text())
            for page in pages:
                self.assertIn('EXPRESS - UNVERIFIED', page.extract_text())
                self.assertIn('NOT APPROVED FOR PAYMENT', page.extract_text())
            again = self.trial.import_mail(raw, express=True)
            self.assertEqual(again['filesMade'], [item])
            self.assertTrue(again['repeated'])
        self.assertEqual(self.trial.db.execute('SELECT count(*) FROM claim_audit').fetchone()[0], 0)
        self.trial.close()
        self.trial = Trial(self.home / 'out', self.home / 'db')
        stats = self.trial.dashboard()
        self.assertEqual((stats['mail'], stats['files'], stats['express']), (3, 3, 3))
        self.assertEqual(stats['claims']['requests'], 0)
        self.assertEqual(self.trial.import_mail(raw, express=True)['filesMade'], [item])
        (self.trial.out / name).write_bytes(b'altered')
        with self.assertRaises(Problem):
            self.trial.verified_output(item['id'])
        self.assertTrue(self.trial.get(report['mid'])['needsReview'])

    def test_scans_use_original_attachment_order_and_skip_financial_checks(self):
        raw = request(('petty_cash.pdf', pdf((612, 792), (792, 612))),
                      ('scan.pdf', pdf((612, 612))), subject='Receipts')
        with patch('documents.ocr_text') as ocr, patch('documents.analyze_claim') as reconcile:
            result = analyze_mail(raw, self.home / 'parse', True, express=True)
            self.assertFalse(ocr.called or reconcile.called)
            self.assertEqual(result['expressKind'], 'PETTY_CASH')
        item, = self.trial.import_mail(raw, express=True)['filesMade']
        _, data = self.trial.verified_output(item['id'])
        pages = PdfReader(io.BytesIO(data)).pages
        self.assertEqual(len(pages), 4)
        self.assertIn('Fictional example body.', pages[-1].extract_text())
        # Portrait, landscape and square match MIME order, allowing for the 20-point footer.
        for page, ratio in zip(pages, (612 / 792, 792 / 612, 1)):
            self.assertAlmostEqual(float(page.mediabox.width) / (float(page.mediabox.height) - 20),
                                   ratio, places=2)

    def test_block_incomplete_packages_and_bank_warnings(self):
        for raw in (request(), request(('damaged.pdf', b'%PDF-bad')),
                    request(('good.pdf', pdf((612, 792))), ('bad.pdf', b'broken')),
                    request(('ok.pdf', pdf((612, 792))), body='Please update our bank account.')):
            report = self.trial.import_mail(raw, express=True)
            self.assertTrue(report['warnings'])
            self.assertTrue(report['needsReview'])
            self.assertFalse(report['filesMade'])

    def test_later_review_separate_from_copy_and_cannot_bypass_holds(self):
        raw = app.claim_examples()[1].read_bytes()
        self.trial.edit_roster('add', {'names': ['Starvale, Morgan']})
        report = self.trial.import_mail(raw, express=True)
        self.assertTrue(report['payrollHold'])
        self.assertFalse(report['filesMade'])
        self.trial.edit_roster('remove', {'name': 'Starvale, Morgan'})
        self.assertFalse(self.trial.import_mail(raw, express=True)['filesMade'])
        mid = report['mid']
        self.trial.release_payroll(mid, dict(reference='REF-123', confirmed=True))
        self.assertFalse(self.trial.generated(mid, include_express=True))
        item, = self.trial.import_mail(raw, express=True)['filesMade']
        self.assertTrue(item['express'])
        reviewed = self.trial.reopen(mid, ocr=False)
        self.assertTrue(reviewed['needsReview'])
        self.assertEqual(self.trial.dashboard()['claims']['pending'], 1)
        self.assertFalse(self.trial.generated(mid))
        data = dict(reviewed['claim'], form=1)
        token = self.trial.check_claim(mid, dict(data=data))['token']
        self.trial.publish_claim(mid, dict(token=token, confirmed=True))
        self.assertEqual(len(self.trial.generated(mid)), 1)
        self.assertEqual(len(self.trial.get(mid)['filesMade']), 2)
        self.assertFalse(self.trial.get(mid)['needsReview'])
        self.assertEqual(self.trial.dashboard()['express'], 1)

    def test_pending_standard_request_stays_pending_after_explicit_express_import(self):
        raw = app.claim_examples()[-1].read_bytes()
        report = self.trial.import_mail(raw)
        self.assertFalse(report['filesMade'])
        report = self.trial.import_mail(raw, express=True)
        self.assertTrue(report['needsReview'])
        self.assertFalse(report['repeated'])
        self.assertEqual(len(report['filesMade']), 1)
        self.assertEqual(self.trial.dashboard()['claims']['mismatches'], 1)
        self.assertEqual(self.trial.dashboard()['claims']['pending'], 1)

    def test_other_modes_unchanged(self):
        report = self.trial.import_mail(app.examples()[0].read_bytes(), express=True)
        self.assertEqual(len(report['filesMade']), 2)
        self.assertFalse(any(item['express'] for item in report['filesMade']))
        for n, kwargs in enumerate([dict(auto=False), dict(source='graph:synthetic'), dict(source='example')]):
            report = self.trial.import_mail(app.claim_examples()[3+n].read_bytes(), express=True, **kwargs)
            self.assertFalse(report['filesMade'])
            self.assertTrue(report['claim'])
        self.assertEqual(self.trial.dashboard()['express'], 0)

    def test_scanner_can_download_but_cannot_release_or_publish(self):
        server = test_team_http.TeamHTTPTests()
        self.addCleanup(server.doCleanups)
        server.setUp()
        headers = {'X-Express': '1'}
        raw = app.claim_examples()[-1].read_bytes()
        result = server.api('/import', payload=raw, override=headers)
        item, = result['filesMade']
        self.assertTrue(item['express'])
        self.assertEqual(server.api('/dashboard', 'lead')['express'], 1)
        _, pdf_bytes = server.request('/download', payload={'id': item['id']})
        self.assertTrue(pdf_bytes.startswith(b'%PDF-'))
        for path in ('/release-hold', '/publish', '/claim-publish'):
            server.api(path, payload={}, override=headers, status=403)
        server.api('/roster-add', 'lead', {'names': ['Starvale, Morgan']})
        held = server.api('/import', payload=app.claim_examples()[1].read_bytes(), override=headers)
        self.assertTrue(held['payrollHold'])
        self.assertNotIn('matches', held)
        self.assertFalse(held['filesMade'])


if __name__ == '__main__':
    unittest.main()
