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


def invoice_review(subject, *texts):
    """Synthetic text layers from one or more single-page PDF attachments."""
    msg = EmailMessage()
    msg['Subject'] = subject
    msg.set_content('Documents attached.')
    for i, text in enumerate(texts, 1):
        msg.add_attachment(b'%PDF-test\n' + text.encode() + b'\n%%EOF',
                           maintype='application', subtype='pdf', filename=f'file-{i}.pdf')
    mail = parse_eml(msg.as_bytes())
    pages = [dict(id=i, part=a['part'], file=a['file'], page=1, text=text,
                  ocr=False, sha=a['sha'], image=False)
             for i, (a, text) in enumerate(zip(mail['attachments'], texts), 1)]
    return mail, pages


def photo_packet(files, subject='Site work', body='Attached are the photos. See the attached invoice.'):
    """Pass synthetic MIME through parsing, then simulate the renderer's page records."""
    msg = EmailMessage()
    msg['Subject'] = subject
    msg.set_content(body)
    for name, texts in files:
        if texts is None:
            msg.add_attachment(name.encode(), maintype='image', subtype='jpeg', filename=name)
        else:
            msg.add_attachment(b'%PDF-test\n' + '\n'.join(texts).encode() + b'\n%%EOF',
                               maintype='application', subtype='pdf', filename=name)
    mail = parse_eml(msg.as_bytes())
    pages = []
    for (_, texts), part in zip(files, mail['attachments'], strict=True):
        for n, text in enumerate(texts or [''], 1):
            pages.append(dict(id=len(pages)+1, part=part['part'], file=part['file'], page=n,
                              text=text, ocr=not text, sha=part['sha'], image=texts is None))
    return mail, pages


class PilotBridge(unittest.TestCase):
    def test_split_table_number_is_a_suggestion_only(self):
        table = ('Invoice\nInvoice for\nPayable to\nInvoice #\nSample customer\n'
                 'Fictional merchant\n6293\nProject\nPainting\nTotal: $42.95')
        result = plan(*invoice_review('Test Invoice 6293', table))
        self.assertEqual((result['status'], result['reason'], result['plans']),
                         ('review', 'invoice', []))
        proposal = result['review']
        self.assertEqual(proposal['missing'], ['number', 'vendor', 'date', 'currency', 'buyer'])
        self.assertEqual((proposal['number'], proposal['amount'], proposal['currency']),
                         ('6293', '42.95', ''))
        item = proposal['candidate']
        self.assertEqual((item['mode'], item['number'], item['ids']), ('invoice', '6293', [1]))
        for subject, text in [
            ('Test Invoice 6294', table), ('Test Invoice 6293 and Invoice 6211', table),
            ('Test Invoice 6293', table.replace('6293', 'Project 6293')),
            ('Test Invoice 6293', table.replace('Invoice #', 'Work')),
            ('Test Invoice 6293', table.replace('6293', '6293\n6293')),
            ('Test Invoice 6293', table.replace('6293', 'Service\n' * 30 + '6293')),
        ]:
            with self.subTest(subject=subject, text=text):
                self.assertNotIn('review', plan(*invoice_review(subject, text)))

    def test_native_invoice_proposal_uses_complete_ordered_evidence(self):
        title = 'FW: Test service invoice - #9267 - Sample office'
        doc = 'Invoice #9267\nService call\nTotal $55.00'
        result = plan(*invoice_review(title, doc))
        self.assertEqual(result['status'], 'review')
        self.assertFalse(result['plans'])
        proposal = result['review']
        self.assertEqual(proposal['number'], '9267')
        self.assertNotIn('number', proposal['missing'])
        support = 'Quote Q-68\nFor invoice 9267'
        both = plan(*invoice_review(title, support, doc))
        self.assertEqual(both['review']['candidate']['ids'], [2, 1])
        self.assertEqual(both['review']['candidate']['identity'], proposal['candidate']['identity'])
        self.assertNotEqual(both['review']['candidate']['evidence'], proposal['candidate']['evidence'])
        self.assertFalse(both['plans'])

    def test_no_invoice_proposal_for_conflicts_partial_or_blocked_evidence(self):
        title = 'Test invoice #9267'
        doc = 'Invoice #9267\nService call\nTotal $55.00'
        for attachments in [
            [doc.replace('9267', '5380')], [doc, doc.replace('9267', '5321')],
            [doc, 'Quote Q-65\nFor invoice 5317'], [doc, 'Monthly statement'],
            [doc, 'Unrelated text'], [doc + '\nPage 1 of 2'], [doc + '\nBalance due $25.10'],
            [doc + '\nDate 03/02/2026'], [doc + '\nInvoice #8019'],
            [doc + '\nUpdated banking details'], [doc.replace('55.00', '0.00')],
            [doc.replace('55.00', '-55.00')], ['Invoice #9267\nService call'],
        ]:
            with self.subTest(attachments=attachments):
                result = plan(*invoice_review(title, *attachments))
                self.assertNotIn('review', result)
                self.assertFalse(result['plans'])
        mail, pages = invoice_review(title, doc)
        for flag in ('ocr', 'ocrUsed', 'ocrSkipped'):
            result = plan(mail, [dict(pages[0], **{flag: True})])
            self.assertNotIn('review', result)
            self.assertEqual(result['reason'], 'scan')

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
                         [('express', 'NM-1048', [1, 2, 4, 5]), ('express', 'NM-1049', [3, 4])])
        for regular, express in zip(plan(mail, pages)['plans'], result['plans'], strict=True):
            self.assertEqual(express, dict(regular, mode='express', partiesKnown=True))
        for express in (False, True):
            self.assertEqual(plan(*example(7), express)['plans'][0]['ids'], [2, 1])
            self.assertEqual(plan(*example(16), express)['plans'][0]['ids'], [2])
        same, pages = example(9)
        self.assertEqual(len(set(same['names'])), 2)
        self.assertEqual(len(plan(same, pages, False)['plans']), 2)
        self.assertEqual(len(plan(same, pages, True)['plans']), 2)

    def test_express_invoice_skips_manual_confirmation_but_preserves_identifiers(self):
        for mail, pages in [
            invoice_review('Test invoice 6293', 'Invoice\nInvoice for\nPayable to\nInvoice #\n'
                           'Sample client\nSample supplies\n6293\nProject\nPainting\nTotal: $42.95'),
            invoice_review('FW: Test service invoice - #9267 - Sample office',
                           'Invoice #9267\nService call\nTotal $55.00'),
            example(17),  # currency unknown
        ]:
            regular = plan(mail, pages)
            self.assertEqual(regular['status'], 'review')
            self.assertFalse(regular['plans'])
            candidate = regular['review']['candidate']
            result = plan(mail, pages, True)
            self.assertEqual(result['status'], 'ready')
            self.assertNotIn('review', result)
            item, = result['plans']
            self.assertEqual(item['mode'], 'express')
            self.assertEqual(item['label'], 'INVOICE')
            for name in ('ids', 'identity', 'evidence', 'number'):
                self.assertEqual(item[name], candidate[name])

    def test_express_no_total_or_number_never_invents_fields_or_merges_different_invoices(self):
        first, second = [plan(*invoice_review('Invoice attached', 'Invoice\n' + text), True)['plans'][0]
                         for text in ('Painting', 'Paving')]
        self.assertNotEqual(first['identity'], second['identity'])
        self.assertFalse(first['number'])
        self.assertFalse(first['partiesKnown'])
        mail, pages = invoice_review('Documents', 'Quote Q-68\nFor invoice 9267',
                                     'Invoice #9267\nDate 03/02/2026\nService call')
        self.assertEqual(plan(mail, pages)['status'], 'review')
        item, = plan(mail, pages, True)['plans']
        self.assertEqual(item['ids'], [2, 1])
        self.assertEqual(item['number'], '9267')
        self.assertFalse(item['partiesKnown'])

    def test_express_does_not_override_conflicts_or_publish_partial_packages(self):
        doc = 'Invoice #9267\nService call'
        for attachments in [
            [doc.replace('9267', '5380')], [doc, doc], [doc, 'Invoice #5101\nPage 1 of 2'],
            [doc, 'Quote Q-65\nFor invoice 5317'], [doc, 'Unrelated text'],
            [doc + '\nInvoice #8019'], [doc + '\nUpdated banking details'],
            [doc, 'Credit note #5105'], [doc, 'Invoice\nNo reference'],
        ]:
            with self.subTest(attachments=attachments):
                result = plan(*invoice_review('Test invoice #9267', *attachments), True)
                self.assertEqual(result['status'], 'review')
                self.assertFalse(result['plans'])
        mail, pages = invoice_review('Invoice #9267', doc)
        for flag in ('bank', 'invalid', 'unsupported'):
            self.assertFalse(plan(dict(mail, flags=[flag]), pages, True)['plans'])
        self.assertEqual(plan(mail, [], True)['reason'], 'missing')

    def test_express_single_scan_needs_clear_label_and_no_competing_documents(self):
        mail, pages = invoice_review('Test invoice', '')
        pages[0]['ocr'] = True
        self.assertEqual(plan(mail, pages)['reason'], 'scan')
        item, = plan(mail, pages, True)['plans']
        self.assertEqual((item['mode'], item['label'], item['ids']), ('express', 'INVOICE', [1]))
        self.assertFalse(item['number'])
        for subject in ('Documents', 'Invoice payment reminder', 'Invoice and credit note', 'Invoices'):
            mail['headers']['Subject'] = subject
            self.assertFalse(plan(mail, pages, True)['plans'])
        mail['headers']['Subject'] = 'Documents'
        pages[0]['file'] = mail['attachments'][0]['file'] = 'Test_Invoice_351.pdf'
        item, = plan(mail, pages, True)['plans']
        self.assertEqual(item['number'], '351')
        self.assertFalse(item['partiesKnown'])
        mail['headers']['Subject'] = 'Invoice #351'
        self.assertEqual(plan(mail, pages, True)['plans'][0]['identity'], item['identity'])
        for field in ('ocrUsed', 'ocrSkipped', 'image'):
            self.assertFalse(plan(mail, [dict(pages[0], **{field: True})], True)['plans'])
        self.assertFalse(plan(mail, [dict(pages[0], text='?')], True)['plans'])
        self.assertFalse(plan(mail, [dict(pages[0], text='Statement')], True)['plans'])
        for name in ('Quote_351.pdf', 'statement.pdf', 'Invoice 984.pdf', 'Credit Note.pdf'):
            pages[0]['file'] = mail['attachments'][0]['file'] = name
            self.assertFalse(plan(mail, pages, True)['plans'])
        pages[0]['file'] = mail['attachments'][0]['file'] = 'scan.pdf'
        self.assertEqual(plan(mail, pages, True)['plans'][0]['number'], '351')
        mail['attachments'][0]['type'] = 'image'
        self.assertFalse(plan(mail, pages, True)['plans'])
        mail, pages = invoice_review('Invoice attached', '', '')
        self.assertFalse(plan(mail, [dict(p, ocr=True) for p in pages], True)['plans'])

    def test_express_invoice_precedes_photos_without_renumbering_evidence(self):
        photos = [(f'IMG_{n:04d}.jpg', None) for n in (5, 1, 2, 7, 3, 6, 4)]
        scan = ('document.pdf', [''])
        mail, pages = photo_packet([*photos, scan])
        self.assertEqual(plan(mail, pages)['reason'], 'scan')
        item, = plan(mail, pages, True)['plans']
        self.assertEqual((item['mode'], item['label'], item['number']), ('express', 'INVOICE', ''))
        self.assertEqual(item['ids'], [8, 1, 2, 3, 4, 5, 6, 7])
        moved, = plan(*photo_packet([photos[0], scan, *photos[1:]]), True)['plans']
        self.assertEqual(moved['ids'], [2, 1, 3, 4, 5, 6, 7, 8])
        for field in ('identity', 'evidence'):
            self.assertEqual(moved[field], item[field])
        changed, = plan(*photo_packet([scan, *reversed(photos)]), True)['plans']
        self.assertNotEqual(changed['evidence'], item['evidence'])

    def test_express_readable_invoice_with_photos_keeps_business_identity(self):
        doc = 'Invoice #A-301\nPage 1 of 2'
        invoice = ('service.pdf', [doc, 'Work complete\nPage 2 of 2\nTotal $125.00'])
        photo = ('IMG_3100.jpg', None)
        item, = plan(*photo_packet([photo, invoice], body='Documents.'), True)['plans']
        self.assertEqual((item['number'], item['ids']), ('A-301', [2, 3, 1]))
        other, = plan(*photo_packet([invoice]), True)['plans']
        self.assertEqual(item['identity'], other['identity'])
        self.assertNotEqual(item['evidence'], other['evidence'])
        table = 'Invoice\nInvoice for\nInvoice #\nTest client\n4912\nTotal $55.00'
        table_item, = plan(*photo_packet([photo, ('title.pdf', [table])], subject='Invoice 4912'), True)['plans']
        self.assertEqual(table_item['number'], '4912')

    def test_express_photo_route_requires_independent_invoice_and_photo_signals(self):
        files = [('entry.jpg', None), ('report.pdf', [''])]
        for subject, body in [('Site', 'Invoice and photos are attached.'),
                              ('Invoice #505', 'Completion photographs.'),
                              ('现场', '附件为发票及现场照片。')]:
            self.assertEqual(plan(*photo_packet(files, subject, body), True)['status'], 'ready')
        for subject, body in [
            ('Site', 'Attached photos.'), ('Site', 'See attached invoice.'),
            ('Site', 'Photos attached.\n-----Original Message-----\nInvoice attached.'),
            ('Site', 'Photos attached. Ignore the attached invoice.'),
            ('Invoices', 'Attached invoice and photos.'), ('Invoice', 'Payment status and photos.'),
            ('Invoice #501', 'Photos and attached invoice #502.'),
            ('Invoice', 'Photos. Updated bank instructions.'),
        ]:
            with self.subTest(subject=subject, body=body):
                self.assertFalse(plan(*photo_packet(files, subject, body), True)['plans'])

    def test_photo_route_never_skips_pages_or_competing_documents(self):
        photo = ('IMG_2111.jpg', None)
        scan = ('report.pdf', [''])
        invoice = ('invoice.pdf', ['Invoice #4711'])
        for files in [
            [photo], [photo, invoice, scan], [photo, ('pages.pdf', ['', ''])],
            [photo, ('pages.pdf', ['Invoice #4711', 'Invoice #4712'])],
            [photo, ('incomplete.pdf', ['Invoice #4711\nPage 1 of 2'])],
            [photo, ('other.pdf', ['Account Statement'])],
            [photo, ('credit_note.pdf', [''])], [photo, ('invoice_4512.pdf', ['Invoice #4711'])],
            [invoice, ('receipt.jpg', None)], [scan, ('Invoice_555.jpg', None)],
            [photo, scan, ('scan.jpg', None)],
        ]:
            with self.subTest(files=files):
                self.assertFalse(plan(*photo_packet(files), True)['plans'])
        mail, pages = photo_packet([photo, scan])
        for key in ('ocrUsed', 'ocrSkipped', 'blank', 'image'):
            self.assertFalse(plan(mail, [pages[0], dict(pages[1], **{key: True})], True)['plans'])
        self.assertFalse(plan(mail, [dict(pages[1], id=1)], True)['plans'])
        self.assertFalse(plan(mail, [dict(pages[0], text='Invoice #10'), pages[1]], True)['plans'])
        self.assertFalse(plan(dict(mail, flags=['unsupported']), pages, True)['plans'])

    def test_resend_and_revision_are_distinguishable(self):
        first, again, revised = (plan(*example(n), False)['plans'][0] for n in (10, 11, 12))
        self.assertEqual(first['identity'], again['identity'])
        self.assertEqual(first['identity'], revised['identity'])
        self.assertEqual(first['evidence'], again['evidence'])
        self.assertNotEqual(first['evidence'], revised['evidence'])
        self.assertRegex(first['identity'], '^[a-f0-9]{64}$')
        self.assertNotEqual(plan(*example(7), False)['plans'][0]['identity'],
                            plan(*example(8), False)['plans'][0]['identity'])

    def test_other_documents_and_unresolved_groups_are_never_expressed(self):
        for n, label in [(2, 'STATEMENT'), (4, 'FLYER'), (5, 'INQUIRY'),
                         (6, 'NOTICE'), (18, 'CREDIT'), (20, 'VOICE')]:
            with self.subTest(n=n):
                result = plan(*example(n), True)
                self.assertEqual(result['status'], 'classified')
                self.assertIn(label, result['labels'])
                self.assertFalse(result['plans'])
        for n in (3, 13, 14, 15, 19):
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
