"""The image-only training message must never publish from inferred OCR text."""
import base64
from io import BytesIO
import unittest

from pypdf import PdfReader

from pilot.bridge import parse_eml, plan
from pilot.screen import held
from tools.build_ocr_sample import example
from tools.create_scanner import issue


class BrowserOCR(unittest.TestCase):
    def test_image_only_fixture_and_manual_review(self):
        mail = parse_eml(example())
        src, = mail['attachments']
        page, = PdfReader(BytesIO(base64.b64decode(src['base64']))).pages
        self.assertFalse(page.extract_text().strip())
        scan = dict(id=1, page=1, part=src['part'], file=src['file'], sha=src['sha'],
                    text='INVOICE TEST-7235\nInvoice total CAD 25.00', ocr=True,
                    ocrUsed=True, ocrConfidence=98)
        result = plan(mail, [scan])
        self.assertEqual(result['reason'], 'scan')
        self.assertIn('INVOICE', result['labels'])
        self.assertFalse(result['plans'])
        self.assertTrue(held(mail, [dict(scan, text='Riley Sunpetal')], issue(['Sunpetal, Riley'])['screen']))
        blocked = plan(mail, [dict(scan, text='Please use our new bank account for this payment.')])
        self.assertEqual(blocked['reason'], 'bank')
        self.assertFalse(blocked['plans'])
