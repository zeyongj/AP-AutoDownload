"""Fictional receipts only. All checks run offline and in memory."""
import json
import unittest

from claims import analyze_claim, reconcile


FORM = """PETTY CASH
Request #: PC-100
Payee: Beryl Wren
Buyer: Fiction Property
Date: 2026-12-11
Receipt count: 2
Receipt R-01 CAD 10.50
Receipt R-02 CAD 12.25
Total reimbursement: CAD 22.75"""
A = "Receipt #R-01\nSubtotal CAD 10.00\nGST CAD 0.50\nTotal CAD 10.50"
B = "RECEIPT #R-02\nTotal CAD 12.25"
ALL = dict.fromkeys(('included', 'amounts', 'total'), 'pass')
UNKNOWN = dict.fromkeys(ALL, 'review')


def review(*texts, subject='', body='', ocr=False):
    return analyze_claim(subject, body, [
        dict(id=n, page=n, text=t, part=1, file='example.pdf', ocr=ocr)
        for n, t in enumerate(texts, 1)])


class Evidence(unittest.TestCase):
    def test_kinds_and_exact_evidence_in_different_order(self):
        for title in ('PETTY CASH', 'EMPLOYEE REIMBURSEMENT', 'CHEQUE REQUEST'):
            with self.subTest(title=title):
                c = review(B, FORM.replace('PETTY CASH', title), A)
                self.assertEqual(c['kind'], title.replace(' ', '_'))
                self.assertEqual((c['number'], c['payee'], c['buyer'], c['date']),
                                 ('PC-100', 'Beryl Wren', 'Fiction Property', '2026-12-11'))
                self.assertEqual(c['formPages'], [2])
                self.assertEqual(c['receipts'][1], {'page': 3, 'ref': 'R-01', 'amount': '10.50'})
                self.assertEqual(c['formSum'], '22.75')
                self.assertEqual(c['receiptSum'], '22.75')
                self.assertEqual(c['issues'], [])
                self.assertEqual(c['checks'], ALL)
                self.assertEqual(json.loads(json.dumps(c)), c)

    def test_no_claim_in_ordinary_invoice_or_quoted_conversation(self):
        self.assertIsNone(review('INVOICE 352\nTotal CAD 150.00', body='Hello\n> Petty Cash request'))
        self.assertIsNone(review('PAYMENT RECEIPT\nTotal CAD 150.00', subject='Payment was sent by cheque'))

    def test_known_missing_reference(self):
        missing = review(FORM, A)
        self.assertEqual(missing['checks']['included'], 'fail')
        self.assertIn('MISSING', missing['issues'])
        self.assertNotEqual(missing['checks']['total'], 'pass')
        extra = review(FORM, A, B, B.replace('R-02', 'R-03'))
        self.assertIn('EXTRA', extra['issues'])
        self.assertEqual(extra['checks']['included'], 'fail')

    def test_duplicate_page_is_never_an_additional_receipt(self):
        c = review(FORM, A, A)
        self.assertIn('DUPLICATE', c['issues'])
        self.assertEqual(c['checks']['included'], 'fail')
        self.assertNotIn('pass', c['checks'].values())

    def test_subtotal_cannot_replace_total(self):
        c = review(FORM, 'Receipt #R-01\nSubtotal CAD 10.50\nTotal taxes CAD 0.00', B)
        self.assertNotEqual(c['checks']['amounts'], 'pass')
        self.assertFalse(c['receiptSum'])

    def test_swapped_values_cannot_cancel_each_other(self):
        c = review(FORM, A.replace('10.50', '12.25'), B.replace('12.25', '10.50'))
        self.assertEqual(c['checks'], dict(ALL, amounts='fail'))
        self.assertIn('AMOUNT', c['issues'])

    def test_arithmetic_failure_with_all_receipts_included(self):
        c = review(FORM.replace('22.75', '22.76'), A, B)
        self.assertEqual(c['checks'], dict(ALL, total='fail'))
        self.assertIn('TOTAL', c['issues'])

    def test_explicit_receipt_count_cannot_be_overridden_by_matching_sums(self):
        c = review(FORM.replace('count: 2', 'count: 3'), A, B)
        self.assertIn('COUNT', c['issues'])
        self.assertEqual(c['checks']['included'], 'fail')

    def test_independent_fails_for_undeclared_substitution(self):
        c = review(FORM, A.replace('#R-01', '#R-11'), B)
        self.assertIn('MISSING', c['issues'])
        self.assertIn('EXTRA', c['issues'])
        self.assertEqual(c['checks']['included'], 'fail')
        self.assertNotEqual(c['checks']['amounts'], 'pass')

    def test_scan_is_review_only_and_multiple_totals_are_hints(self):
        form = 'Cheque payable to:\nPetty Cash form\nBeryl Wren\nAmount\nTotal to pay'
        c = review(form, 'Total\n$13.75\nTOTAL CAD 25.00', ocr=True, subject='RE: Petty cash')
        self.assertEqual(c['kind'], 'PETTY_CASH')
        self.assertEqual(c['payee'], 'Beryl Wren')
        self.assertEqual(c['checks'], UNKNOWN)
        self.assertFalse(c['receiptSum'])
        self.assertEqual(c['hints'], [dict(page=2, amount='13.75'), dict(page=2, amount='25.00')])
        self.assertEqual(review(FORM, A, B, ocr=True)['checks'], UNKNOWN)

    def test_no_or_multiple_request_forms(self):
        c = review('', subject='RE: Petty Cash')
        self.assertEqual(c['checks'], UNKNOWN)
        self.assertIn('NO_FORM', c['issues'])
        c = review(FORM, FORM, A, B)
        self.assertEqual(c['checks'], UNKNOWN)
        self.assertIn('MULTIPLE_FORMS', c['issues'])

    def test_no_implicit_claim_approval_for_cheque_only(self):
        c = review('Cheque Request\nPayee: Beryl Wren\nTotal CAD 410.00')
        self.assertEqual(c['checks'], UNKNOWN)
        self.assertIn('NO_RECEIPTS', c['issues'])

    def test_currency_missing_or_conflicting(self):
        for c in (review(FORM, A.replace('CAD', 'USD'), B),
                  review(FORM, A, B.replace('CAD', '$')),
                  review(*(text.replace('CAD', '$') for text in (FORM, A, B)))):
            self.assertIn('CURRENCY', c['issues'])
            self.assertNotEqual(c['checks']['amounts'], 'pass')
            self.assertFalse(c['formSum'] or c['receiptSum'])

    def test_explicit_page_unit_can_qualify_bare_dollars(self):
        c = review(FORM, A, 'Currency: CAD\n' + B.replace('CAD', '$'))
        self.assertEqual(c['checks'], ALL)

    def test_table_headings_are_not_references(self):
        c = review(FORM.replace('R-01', 'No.'), A.replace('R-01', 'No.'), B)
        self.assertIn('REFERENCE', c['issues'])
        self.assertNotIn('pass', c['checks'].values())

    def test_manual_recalculation_requires_evidence_and_uses_exact_decimals(self):
        c = review(FORM, A, B)
        c['lines'][0]['amount'] = c['receipts'][0]['amount'] = '0.1'
        c['lines'][1]['amount'] = c['receipts'][1]['amount'] = '0.2'
        c['total'] = '0.30'
        self.assertEqual(reconcile(c)['checks'], ALL)
        for bad in ('0.301', '0.1 CR', '-0.10', 'NaN', '1e3', '0', 0.1, None):
            c['receipts'][0]['amount'] = bad
            self.assertNotEqual(reconcile(c)['checks']['total'], 'pass')
            self.assertFalse(reconcile(c)['receiptSum'])

    def test_malformed_money_is_not_reinterpreted_as_positive(self):
        for value in ('CAD 10.50-', 'CAD 10.50 CR', '(CAD 10.50)', 'CAD 10.501', 'CAD 1,0.50'):
            c = review(FORM, A.replace('CAD 10.50', value), B)
            self.assertNotIn('pass', c['checks'].values())

    def test_chinese_labels(self):
        c = review('员工报销\n收款人: 测试人员\n收据数量: 1\n收据 R-1 人民币 10.50\n合计 人民币 10.50',
                   '收据 #R-1\n合计 人民币 10.50')
        self.assertEqual(c['kind'], 'EMPLOYEE_REIMBURSEMENT')
        self.assertEqual(c['checks'], ALL)
        self.assertEqual(c['currency'], 'CNY')


if __name__ == '__main__':
    unittest.main()
