"""Synthetic browser pilot coverage with no mailbox, identity gateway or disk writes."""
import base64
from email import policy
from email.message import EmailMessage
from email.parser import BytesParser
from io import BytesIO
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from pypdf import PdfReader
from pilot.bridge import parse_eml, plan

ROOT = Path(__file__).resolve().parent


def sample(n):
    path = ROOT / 'example.eml' if n == 1 else next((ROOT / 'examples').glob(f'{n}-*.eml'))
    return path.read_bytes()


def parse(raw):
    # Exercise the actual JSON boundary used by the browser worker. Only metadata
    # returns to the planner once the renderer has decoded the attachments.
    mail = json.loads(json.dumps(parse_eml(raw)))
    pages = []
    for a in mail['attachments']:
        pdf = PdfReader(BytesIO(base64.b64decode(a.pop('base64'))), strict=True)
        for n, page in enumerate(pdf.pages, 1):
            pages.append(dict(id=len(pages)+1, part=a['part'], file=a['file'], page=n,
                              text=page.extract_text(), ocr=False, sha=a['sha'], image=False))
    return mail, pages


def example(n):
    return parse(sample(n))


class PilotBridge(unittest.TestCase):
    def test_offline_mail_decoding_and_visible_text_only(self):
        msg = EmailMessage()
        msg['Subject'] = '员工报销'
        msg['From'] = 'From <sender@example.invalid>'
        msg.set_content('<style>unsafe</style><h1>报销</h1><script>secret</script>'
                        '<p>Office &amp; supplies</p><img alt="logo" src="https://example.invalid/logo">',
                        subtype='html')
        mail = parse_eml(msg.as_bytes())
        self.assertEqual(mail['kind'], 'EMPLOYEE_REIMBURSEMENT')
        self.assertEqual(mail['body'], '报销\nOffice & supplies\n[logo]')
        self.assertEqual(mail['headers']['Subject'], '员工报销')
        self.assertFalse(mail['attachments'])
        self.assertEqual(plan(mail, [], True)['reason'], 'missing')

    def test_only_current_context_triggers_express(self):
        msg = EmailMessage()
        msg['Subject'] = 'Re: Attached'
        msg.set_content('Forwarding this invoice.\n-----Original Message-----\nPetty cash')
        self.assertFalse(parse_eml(msg.as_bytes())['kind'])
        msg.set_content('Please process this cheque request.')
        self.assertEqual(parse_eml(msg.as_bytes())['kind'], 'CHEQUE_REQUEST')

    def test_invoice_split_and_support_even_with_express_selected(self):
        mail, pages = example(1)
        result = plan(mail, pages, True)
        self.assertEqual(result['status'], 'ready')
        self.assertEqual([(p['mode'], p['number'], p['ids']) for p in result['plans']],
                         [('invoice', 'NM-1048', [1, 2, 4, 5]), ('invoice', 'NM-1049', [3, 4])])
        self.assertEqual(plan(*example(7), False)['plans'][0]['ids'], [2, 1])
        self.assertEqual(plan(*example(16), False)['plans'][0]['ids'], [2])
        same, pages = example(9)
        self.assertEqual(len(set(same['names'])), 2)
        self.assertEqual(len(plan(same, pages, False)['plans']), 2)

    def test_resend_and_revision_are_distinguishable(self):
        first, again, revised = (plan(*example(n), False)['plans'][0] for n in (10, 11, 12))
        self.assertEqual(first['identity'], again['identity'])
        self.assertEqual(first['identity'], revised['identity'])
        self.assertEqual(first['evidence'], again['evidence'])
        self.assertNotEqual(first['evidence'], revised['evidence'])
        self.assertRegex(first['identity'], '^[a-f0-9]{64}$')
        self.assertNotEqual(plan(*example(7), False)['plans'][0]['identity'],
                            plan(*example(8), False)['plans'][0]['identity'])

    def test_non_requests_are_never_expressed(self):
        for n, label in [(2, 'STATEMENT'), (4, 'FLYER'), (5, 'INQUIRY'),
                         (6, 'NOTICE'), (18, 'CREDIT'), (20, 'VOICE')]:
            with self.subTest(n=n):
                result = plan(*example(n), True)
                self.assertEqual(result['status'], 'classified')
                self.assertIn(label, result['labels'])
                self.assertFalse(result['plans'])
        for n in (3, 13, 14, 15, 17, 19):
            with self.subTest(n=n):
                result = plan(*example(n), True)
                self.assertEqual(result['status'], 'review')
                self.assertFalse(result['plans'])

    def test_normal_claims_keep_three_independent_checks(self):
        for n in (21, 22, 23):
            result = plan(*example(n), False)
            self.assertEqual(set(result['checks'].values()), {'pass'})
            self.assertEqual(result['plans'][0]['mode'], 'reviewed')
        for n, check in [(24, 'included'), (25, 'amounts'), (26, 'total')]:
            result = plan(*example(n), False)
            self.assertEqual(result['status'], 'review')
            self.assertEqual(result['checks'][check], 'fail')
            self.assertFalse(result['plans'])

    def test_express_skips_reconciliation_and_preserves_mime_order(self):
        with patch('pilot.bridge.analyze_claim', side_effect=AssertionError('should not reconcile')):
            for n in range(21, 27):
                mail, pages = example(n)
                result = plan(mail, pages, True)
                self.assertIsNone(result['checks'])
                self.assertEqual(result['plans'][0]['mode'], 'express')
                self.assertEqual(result['plans'][0]['ids'], [p['id'] for p in pages])
            mail, pages = example(7)
            mail['kind'] = 'CHEQUE_REQUEST'
            self.assertEqual(plan(mail, pages, True)['plans'][0]['ids'], [1, 2])

    def test_ocr_is_evidence_for_review_never_auto_publication(self):
        for n in (1, 21, 22, 23):
            mail, pages = example(n)
            pages[0].update(ocrUsed=True, ocrConfidence=100)
            result = plan(mail, pages)
            self.assertEqual(result['reason'], 'scan')
            self.assertEqual(result['status'], 'review')
            self.assertFalse(result['plans'])
            if n != 1:
                self.assertEqual(set(result['checks'].values()), {'review'})
            pages[0].update(ocrUsed=False, ocrSkipped=True)
            self.assertFalse(plan(mail, pages)['plans'])

    def test_scan_and_filename_and_page_only_detection(self):
        msg = BytesParser(policy=policy.default).parsebytes(sample(21))
        msg.replace_header('Subject', 'Supplies')
        msg.get_body().set_content('Documents attached.')
        mail, pages = parse(msg.as_bytes())
        self.assertFalse(mail['kind'])
        self.assertEqual(plan(mail, pages, True)['plans'][0]['label'], 'PETTY_CASH')
        next(msg.iter_attachments()).set_param('filename', 'Petty_Cash.pdf', header='Content-Disposition')
        mail, pages = parse(msg.as_bytes())
        self.assertEqual(mail['kind'], 'PETTY_CASH')
        scans = [dict(p, text='', ocr=True) for p in pages]
        self.assertEqual(plan(mail, scans, False)['reason'], 'scan')
        self.assertEqual(plan(mail, scans, True)['plans'][0]['ids'], [1, 2, 3])

    def test_express_cannot_mask_missing_page_or_unsupported_parts(self):
        mail, pages = example(21)
        for damaged in [pages[1:], [pages[0], pages[2]], [dict(pages[0], sha='bad')], []]:
            result = plan(mail, damaged, True)
            self.assertEqual(result['reason'], 'missing')
            self.assertFalse(result['plans'])
        msg = BytesParser(policy=policy.default).parsebytes(sample(21))
        msg.add_attachment(b'not an image', maintype='application', subtype='zip', filename='other.zip')
        result = plan(*parse(msg.as_bytes()), True)
        self.assertEqual(result['reason'], 'unsupported')
        with self.assertRaisesRegex(ValueError, '^invalid$'):
            parse_eml(b'not mail')

    def test_bank_change_in_alternate_html_blocks_express(self):
        msg = BytesParser(policy=policy.default).parsebytes(sample(21))
        msg.get_body().add_alternative('<p>Updated bank details</p>', subtype='html')
        result = plan(*parse(msg.as_bytes()), True)
        self.assertEqual(result['reason'], 'bank')
        self.assertFalse(result['plans'])


if __name__ == '__main__':
    unittest.main()
