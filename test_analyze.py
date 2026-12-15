"""Synthetic data only. Tests run without any real inbox or office software."""
import json
import unittest

from analyze import analyze


def shipment(*texts, body='', subject='', same_file=False):
    pages=[dict(id=i, file='batch.pdf' if same_file else f'{i}.pdf', page=i if same_file else 1, text=t)
           for i,t in enumerate(texts,1)]
    return analyze(subject,body,pages)


def inv(no, extra='', company='City Plumbing', total='CAD 120.00'):
    return f'{company}\nINVOICE #{no}\nInvoice Date: 2025-08-15\nGrand Total: {total}\n{extra}'


class SplitTests(unittest.TestCase):
    def test_batch_support_and_order(self):
        r=shipment(inv('AA-001','Page 1 of 2\nQuote Q-32\nWork order WO-19'),
                   'Page 2 of 2\nService summary and labour breakdown',
                   inv('AA-002','Page 1 of 1\nQuote Q-32'),
                   'Work Order WO-19\nApplies only to invoice AA-001.',
                   'Quotation Q-32\nApplicable invoices AA-001 and AA-002.',
                   body='Attached are invoices AA-001 and AA-002.\nQuote Q-32 applies to both AA-001 and AA-002.',
                   same_file=True)
        self.assertEqual(r['warnings'],[])
        self.assertEqual(len(r['invoices']),2)
        a,b=r['invoices']
        self.assertEqual([a['pages'],b['pages']],[[1,2],[3]])
        self.assertEqual([a['support'],b['support']],[[5,4],[5]])
        self.assertEqual(a['vendor'],'City Plumbing')
        self.assertEqual(a['date'],'2025-08-15')
        self.assertEqual(a['warnings'],[])
        self.assertEqual(b['warnings'],[])
        self.assertEqual(r['kinds'][2],'INVOICE')
        json.dumps(r)

    def test_number_from_line_after_title_is_not_lost(self):
        r=shipment('Ocean Services\nINVOICE\nINV-000123\nDate: March 12, 2026\nTotal Due $1,100.50 CAD')
        x,=r['invoices']
        self.assertEqual((x['number'], x['date'], x['amount'], x['currency']),('INV-000123','2026-03-12','1100.50','CAD'))
        self.assertEqual(x['warnings'],[])

    def test_chinese_invoice(self):
        x,=shipment('销售方名称：北城工程有限公司\n电子发票\n发票号码：0010023\n开票日期：2024年1月3日\n价税合计（小写）：人民币238.35')['invoices']
        self.assertEqual((x['vendor'],x['date'],x['amount'],x['currency'],x['number']),('北城工程有限公司','2024-01-03','238.35','CNY','0010023'))

    def test_extraction_syntax(self):
        page='INVOICE\nInvoice #: 000234\nVendor: ABC Inc\nInvoice Date: 12 Jan 2025\nAmount Due: CAD $1,750.00'
        x,=shipment(page)['invoices']
        self.assertEqual((x['vendor'],x['date'],x['number'],x['amount']),('ABC Inc','2025-01-12','000234','1750.00'))

    def test_statement_is_not_invoice(self):
        r=shipment('ACCOUNT STATEMENT\nDate: 2025-01-01\nInvoice #1001\nInvoice #1002\nAmount Due: CAD 200',
                   body='Could you confirm payment status for invoice #1001?')
        self.assertEqual(set(r['labels']),{'STATEMENT','INQUIRY'})
        self.assertEqual(r['invoices'],[])

    def test_credit_receipt_and_quote_not_invoice(self):
        r=shipment('Credit Memo CM-1\nInvoice 22344\nTotal USD 10.00',
                   'Quote #: Q-111\nInvoice no. 2345\nGrand Total CAD 20',
                   'Payment Receipt\nInvoice #2345\nAmount Due USD 15',
                   'Pro forma invoice #57\nTotal CAD 12')
        self.assertEqual(r['invoices'],[])
        self.assertEqual(set(r['labels']),{'RECEIPT','PRO FORMA','QUOTE','CREDIT'})

    def test_ambiguous_date_and_dollar_warning(self):
        x,=shipment('Vendor: Sage Inc\nInvoice: 0990\nDue Date: 2025-03-20\nInvoice Date: 02/03/2025\nAmount Due $40.97')['invoices']
        self.assertEqual((x['currency'],x['date']),('',''))
        self.assertTrue(any('币种' in w for w in x['warnings']))

    def test_total_preferred_over_balance(self):
        x,=shipment(inv('009','Balance due CAD 10\nSubtotal CAD 100'))['invoices']
        self.assertEqual(x['amount'],'120.00')
        self.assertTrue(any('待付余额' in w for w in x['warnings']))

    def test_credit_notation_never_becomes_a_positive_invoice(self):
        for amount in ('(CAD 120.00)', 'CAD (120.00)', '($120.00) CAD',
                       'CAD 120.00-', 'CAD 120.00 CR', '120.00 CR CAD',
                       'CAD −120.00', 'CAD $-120.00'):
            with self.subTest(amount=amount):
                x,=shipment(inv('CM-121',total=amount))['invoices']
                self.assertEqual((x['amount'],x['currency']),('-120.00','CAD'))
                self.assertTrue(any('贷项' in w for w in x['warnings']))
        x,=shipment(inv('A-100',total='(CAD) $120.00'))['invoices']
        self.assertEqual((x['amount'],x['currency'],x['warnings']),('120.00','CAD',[]))

    def test_currency_or_amount_conflict_requires_review(self):
        for amount in ('CAD 120.00 EUR', '(USD) CAD 120.00', 'CAD 120.00\nTotal CAD 999.99',
                       'CAD (120.00'):
            with self.subTest(amount=amount):
                x,=shipment(inv('A-100',total=amount))['invoices']
                self.assertEqual(x['amount'],'')
                self.assertTrue(x['warnings'])
        # A currency token on a separate line is not part of this total.
        x,=shipment(inv('A-101',total='CAD 120.00\nUSD 90.00'))['invoices']
        self.assertEqual((x['amount'],x['currency'],x['warnings']),('120.00','CAD',[]))

    def test_space_thousands_separator_never_truncates_the_amount(self):
        for separator in (' ', '\u00a0', '\u202f'):
            x,=shipment(inv('A-010',total=f'CAD 1{separator}260.00'))['invoices']
            self.assertEqual((x['amount'],x['currency'],x['warnings']),('1260.00','CAD',[]))
        for ambiguous in ('1 260,00 CAD', 'CAD 1 26.00', 'CAD 165.00 $120.99', "CHF 1'125.00"):
            x,=shipment(inv('A-010',total=ambiguous))['invoices']
            self.assertEqual(x['amount'],'',ambiguous)
            self.assertTrue(x['warnings'])

    def test_paid_or_adjusted_balance_does_not_replace_face_amount(self):
        for extra in ('Balance due CAD 0.00', 'Amount due USD 120.00', 'Total due CAD 90.00',
                      'Total payable CAD 180.00', '应付金额 加元 42.00'):
            with self.subTest(extra=extra):
                x,=shipment(inv('A-001',extra))['invoices']
                self.assertEqual((x['amount'],x['currency']),('120.00','CAD'))
                self.assertTrue(any('待付余额' in w for w in x['warnings']))
        x,=shipment(inv('A-001','Balance due CAD 120'))['invoices']
        self.assertFalse(x['warnings'])

    def test_conflicting_body_copy_only_holds_the_matching_invoice(self):
        original=inv('A-001','Bill to: Orchard')
        for other in (inv('A-001',total='CAD 999.99'), inv('A-001',total='USD 120.00'),
                      inv('A-001','Bill to: Coast'), inv('A-001',company='Other Plumbing')):
            with self.subTest(body=other):
                x,y=shipment(original,inv('A-002'),body=other)['invoices']
                self.assertEqual((x['pages'],x['amount']),([1],'120.00'))
                self.assertTrue(any('同号发票' in w for w in x['warnings']))
                self.assertFalse(y['warnings'])
        x,=shipment(original,body=original)['invoices']
        self.assertFalse(x['warnings'])

    def test_body_invoice_and_cover_letter(self):
        r=shipment(body=inv('1120'))
        self.assertEqual(r['invoices'][0]['pages'],[])
        self.assertTrue(r['invoices'][0]['warnings'])
        r=shipment(inv('1120'), body='Please find attached invoice #1120. Payment terms Net 30.')
        self.assertEqual(len(r['invoices']),1)
        self.assertNotIn('INQUIRY',r['labels'])

    def test_missing_page_only_affects_one_group(self):
        a,b=shipment(inv('123','Page 1 of 2'),inv('124','Page 1 of 1'),same_file=True)['invoices']
        self.assertTrue(a['warnings'])
        self.assertFalse(b['warnings'])

    def test_mixed_labels_and_quoted_history(self):
        r=shipment(inv('A100'),body='When can we expect payment for A-010?')
        self.assertIn('INQUIRY',r['labels'])
        r=shipment(subject='RE: Payment inquiry',body='Thanks.\n> When can we expect payment?')
        self.assertNotIn('INQUIRY',r['labels'])
        self.assertIn('INQUIRY',shipment(body='请问何时可以付款？')['labels'])
        self.assertIn('VOICE',shipment(subject='Voicemail notification')['labels'])

    def test_unassigned_support_is_visible(self):
        r=shipment(inv('1101'),inv('1102'),'Quote Q-32\nAmount CAD 200')
        self.assertTrue(r['warnings'])
        for x in r['invoices']:
            self.assertFalse(x['support'])
            self.assertTrue(x['warnings'])

    def test_conflicting_refs_are_not_merged(self):
        r=shipment(inv('A-100','Service order SO-019'),inv('A-101','Service order SO-019'),
                   'Service order SO-019\nApplies only to invoice A-100')
        self.assertTrue(r['warnings'])
        self.assertTrue(all(not x['support'] for x in r['invoices']))

    def test_property_conflict(self):
        r=shipment(inv('A-100','Property: Red House\nQuote Q-44'),
                   'Quote Q-44\nProperty: Blue House\nApplies to Invoice A-100')
        self.assertTrue(any('物业' in w for w in r['warnings']))
        self.assertEqual(r['invoices'][0]['support'],[])

    def test_support_continuation_must_also_match_the_invoice(self):
        first=inv('A-100','Property: North\nQuote Q-44\nBill to: Orchard')
        quote='Quote Q-44\nProperty: North\nPage 1 of 2'
        r=shipment(first,quote,'Property: South\nBill to: Coast\nPage 2 of 2',same_file=True)
        self.assertEqual(r['invoices'][0]['support'],[])
        self.assertTrue(any('购方' in w and '物业' in w for w in r['warnings']))
        r=shipment(first,quote,'Property: North\nBill to: Orchard\nPage 2 of 2',same_file=True)
        self.assertEqual(r['invoices'][0]['support'],[2,3])
        self.assertFalse(r['warnings'])

    def test_duplicate_same_no_and_multiple_numbers(self):
        r=shipment(inv('201'),inv('201'),inv('202','Invoice No: 203'))
        self.assertEqual(len(r['invoices']),3)
        self.assertTrue(all(x['warnings'] for x in r['invoices']))

    def test_unknown_scans_never_dropped(self):
        r=shipment(inv('502'),'','details without a header',same_file=True)
        self.assertTrue(r['warnings'])
        self.assertEqual(r['kinds'],{1:'INVOICE',2:'UNKNOWN',3:'UNKNOWN'})
        self.assertEqual(r['invoices'][0]['pages'],[1])

    def test_body_confirms_shared_reference(self):
        r=shipment(inv('X-001'),inv('X-002'),'Quote Q-42\nTotal: CAD 11.00',
                   body='Quote Q-42 applies to both X-001 and X-002.')
        self.assertEqual([x['support'] for x in r['invoices']],[[3],[3]])

    def test_pdfium_merged_title_and_confirmed_logo(self):
        text='N Northline Mechanical\r\nPage 1 of 1\r\nINVOICE NM-1048\r\nDATE\r\n2026-12-10\r\nFooter / Northline Mechanical / NM-1048\r\nInvoice total CAD 1260.00'
        x,=shipment(text)['invoices']
        self.assertEqual((x['vendor'],x['number'],x['amount']),('Northline Mechanical','NM-1048','1260.00'))
        self.assertEqual(x['warnings'],[])

    def test_legitimate_initial_remains(self):
        x,=shipment(inv('T-10',company='T Thompson Plumbing'))['invoices']
        self.assertEqual(x['vendor'],'T Thompson Plumbing')

    def test_sub_total_is_not_the_invoice_total(self):
        for label in ('Sub Total','SUB-TOTAL','Subtotal'):
            text=f'City Plumbing\nINVOICE #77\nInvoice Date: 2025-08-15\n{label} CAD 1,200.00\nGST CAD 60.00\nTotal CAD 1,260.00'
            x,=shipment(text)['invoices']
            self.assertEqual(x['amount'],'1260.00',label)

    def test_bank_change_phrases_in_body_and_attachment(self):
        bank='可能涉及收款资料变更，请通过独立渠道核实'
        for phrase in ('Please note our new banking details below.',
                       'We have changed banks, kindly update your records.',
                       'Our bank account details have changed.',
                       'Please remit future payments to our new account.',
                       '我司收款账户已变更，请按新账号付款。',
                       'Attached is a void cheque for your records.'):
            r=shipment(inv('B-1'),body=phrase)
            self.assertIn(bank,r['warnings'],phrase)
            self.assertIn(bank,r['invoices'][0]['warnings'],phrase)
        for phrase in ('Please find the invoice attached.','Please remit EFT to: Bank 001 Transit 12345',
                       'Note our new payment terms are net 30.','New account manager: Pat'):
            self.assertNotIn(bank,shipment(inv('B-2'),body=phrase)['warnings'],phrase)
        r=shipment(inv('B-3'),'Notice to customers: we have new bank details effective immediately.')
        self.assertTrue(any(w.endswith(bank) and '2.pdf' in w for w in r['warnings']))
        self.assertIn(bank,r['invoices'][0]['warnings'])
        self.assertNotIn(bank,shipment(inv('B-4','Please remit EFT to: Bank 001 Transit 12345'))['warnings'])

    def test_duplicate_page_id(self):
        with self.assertRaises(ValueError):
            analyze('','',[dict(id=1),dict(id=1)])

    def test_reply_context_does_not_hide_bank_changes(self):
        for subject, body in (('Re: New bank details', 'Attached.'),
                              ('FW: Direct deposit form', 'Attached.'),
                              ('Re: Invoice', 'Thanks.\n> Please use our new bank details.')):
            with self.subTest(subject=subject):
                r=shipment(inv('B-34'),subject=subject,body=body)
                self.assertTrue(any('收款资料' in w for w in r['warnings']))
                self.assertTrue(any('收款资料' in w for w in r['invoices'][0]['warnings']))


if __name__=='__main__':
    unittest.main()
