"""Offline checks for the six fictional claim messages and their PDF evidence."""
from email import policy
from email.parser import BytesParser
from pathlib import Path
import unittest

import pypdfium2 as pdfium

from app import examples
from claims import analyze_claim
from tools.build_claim_examples import build


def read_pdf(attachment):
    """Use the same page text layer as a real import, without OCR or a ledger."""
    pages = []
    with pdfium.PdfDocument(attachment.get_payload(decode=True)) as pdf:
        for n in range(len(pdf)):
            page = pdf[n]
            tp = page.get_textpage()
            try:
                pages.append(dict(id=n + 1, page=n + 1, part=1, file=attachment.get_filename(),
                                  text=tp.get_text_range(errors='replace'), ocr=False))
            finally:
                tp.close()
                page.close()
    return pages


class ClaimExamples(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.payloads = build()
        cls.messages = {}
        cls.claims = {}
        for filename in cls.payloads:
            n = int(filename.split('-', 1)[0])
            raw = (Path(__file__).parent / 'examples' / filename).read_bytes()
            msg = BytesParser(policy=policy.default).parsebytes(raw)
            cls.messages[n] = msg
            attachment, = msg.iter_attachments()
            cls.claims[n] = analyze_claim(msg['Subject'], msg.get_body(('plain',)).get_content(),
                                          read_pdf(attachment))

    def test_reproducible_eml_and_distinct_sample_ids(self):
        self.assertEqual(set(self.messages), set(range(21, 27)))
        self.assertEqual(build(), self.payloads)
        ids = {BytesParser(policy=policy.default).parsebytes(p.read_bytes())['Message-ID']
               for p in examples() if p.name not in self.payloads}
        for filename, expected in self.payloads.items():
            with self.subTest(filename=filename):
                self.assertEqual((Path(__file__).parent / 'examples' / filename).read_bytes(), expected)
                msg = self.messages[int(filename.split('-', 1)[0])]
                self.assertFalse(msg.defects)
                self.assertTrue(msg['Message-ID'])
                self.assertNotIn(msg['Message-ID'], ids)
                ids.add(msg['Message-ID'])
                for header in ('From', 'To'):
                    self.assertTrue(all(a.domain.endswith('.invalid') for a in msg[header].addresses))
                attachment, = msg.iter_attachments()
                self.assertEqual(attachment.get_content_type(), 'application/pdf')

    def test_three_balanced_claim_types(self):
        for n, kind, total in [(21, 'PETTY_CASH', '23.10'),
                               (22, 'EMPLOYEE_REIMBURSEMENT', '54.60'),
                               (23, 'CHEQUE_REQUEST', '59.85')]:
            with self.subTest(sample=n):
                claim = self.claims[n]
                self.assertEqual((claim['kind'], claim['currency']), (kind, 'CAD'))
                self.assertEqual(claim['formPages'], [1])
                self.assertEqual([r['page'] for r in claim['receipts']], [2, 3])
                self.assertEqual([claim[k] for k in ('total', 'formSum', 'receiptSum')], [total] * 3)
                self.assertEqual(claim['issues'], [])
                self.assertEqual(claim['checks'], {'included': 'pass', 'amounts': 'pass', 'total': 'pass'})
        # Policy review is separate from financial reconciliation.
        self.assertEqual(self.claims[22]['payee'], 'Morgan Starvale')

    def test_missing_receipt(self):
        claim = self.claims[24]
        self.assertEqual((claim['expected'], len(claim['receipts'])), (2, 1))
        self.assertIn('MISSING', claim['issues'])
        self.assertEqual(claim['checks']['included'], 'fail')

    def test_offsetting_discrepancies_do_not_pass_line_checks(self):
        claim = self.claims[25]
        self.assertEqual(claim['formSum'], claim['receiptSum'])
        self.assertIn('AMOUNT', claim['issues'])
        self.assertEqual(claim['checks'], {'included': 'pass', 'amounts': 'fail', 'total': 'pass'})

    def test_wrong_requested_total_with_correct_receipts(self):
        claim = self.claims[26]
        self.assertEqual((claim['total'], claim['formSum'], claim['receiptSum']), ('43.00', '42.00', '42.00'))
        self.assertIn('TOTAL', claim['issues'])
        self.assertEqual(claim['checks'], {'included': 'pass', 'amounts': 'pass', 'total': 'fail'})


if __name__ == '__main__':
    unittest.main()
