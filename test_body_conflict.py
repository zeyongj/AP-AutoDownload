"""Synthetic MIME alternatives tested through both filing paths."""
from email import policy
from email.parser import BytesParser
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from analyze import BANK_NOTICE
from documents import analyze_mail, BODY_CONFLICT
from test_express160 import thread_packet
from test_pilot_bridge import parse, plan, sample


def packet(label, value, *, number=10, plain=None, subject=None):
    msg = BytesParser(policy=policy.default).parsebytes(sample(number))
    if subject:
        msg.replace_header('Subject', subject)
    part = msg.get_body(preferencelist=('plain',))
    if plain:
        part.set_content(plain)
    part.add_alternative(f'<table><tr><th>{label}</th><td>{value}</td></tr></table>',
                         subtype='html')
    return msg.as_bytes()


class BodyConflictTests(unittest.TestCase):
    def check_both(self, raw, reason='conflict'):
        mail, pages = parse(raw)
        # The browser keeps drawing commands out of the planner request.
        mail['richText'] = '\n'.join(p['text'] for p in mail.pop('rich')['pages'])
        for express in (False, True):
            with self.subTest(express=express), TemporaryDirectory() as cache:
                result = plan(mail, pages, express)
                self.assertEqual(result['reason'], reason)
                self.assertEqual(bool(result['plans']), not reason)
                report = analyze_mail(raw, Path(cache), False, express)
                if reason:
                    self.assertIn(BANK_NOTICE if reason == 'bank' else BODY_CONFLICT, report['warnings'])
                    self.assertFalse(report.get('expressPlans'))
                else:
                    self.assertFalse(report['warnings'])
                    self.assertTrue(report.get('expressPlans') if express else
                                    report['invoices'] or report['claim'])

    def test_invoice_printed_alternate_subject_and_history(self):
        self.check_both(packet('Invoice Total', 'CAD 9,999.00'))
        self.check_both(packet('Invoice', 'AM-1000'))
        self.check_both(packet('Invoice Total', 'CAD 367.50', subject='Invoice AM-1000'))
        self.check_both(packet('Invoice Total', 'CAD 367.50', plain='Invoice AM-0058\nTotal: USD 367.50'))
        self.check_both(packet('Notes', 'See attachment',
                               plain='Invoice AM-0058\nVendor: Test Firm\nTotal: CAD 367.50'))
        self.check_both(packet('Invoice Total', 'CAD 367.50', plain='Invoice attached.\n> Invoice AM-1000'), '')
        self.check_both(packet('New', 'bank details'), 'bank')

    def test_claim_totals_and_classification(self):
        self.check_both(packet('Petty cash', 'See attached invoice'))
        self.check_both(packet('Employee reimbursement', 'See attached', number=21))
        self.check_both(packet('Total reimbursement amount', 'CAD 23.11', number=21))
        self.check_both(packet('Total reimbursement amount', 'CAD 23.10', number=21), '')

    def test_nested_payroll_screening_keeps_both_versions(self):
        msg = BytesParser(policy=policy.default).parsebytes(thread_packet('Plain Example'))
        wrapper = next(p for p in msg.walk() if p.get_content_type() == 'message/rfc822')
        inner = wrapper.get_payload(0).get_body(preferencelist=('plain',))
        inner.add_alternative('<table><tr><td>Rich Example</td></tr></table><img src="cid:logo">',
                              subtype='html')
        for express in (False, True):
            with self.subTest(express=express), TemporaryDirectory() as cache:
                report = analyze_mail(msg.as_bytes(), Path(cache), False, express)
                text = '\n'.join(report['screenText'])
                self.assertIn('Plain Example', text)
                self.assertIn('Rich Example', text)
