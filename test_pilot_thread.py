"""Synthetic, in-memory MIME and screening checks for attached correspondence."""
import base64
from io import BytesIO
from PIL import Image
from email.message import EmailMessage
import json
import unittest

from pilot.bridge import parse_eml, plan
from pilot.screen import held
from tools.create_scanner import issue


def letter(body='Please see the attached invoice.', subject='Council correspondence'):
    msg = EmailMessage()
    msg['Subject'] = subject
    msg['From'] = 'Office <office@example.invalid>'
    msg.set_content(body)
    return msg


def packet(thread):
    outer = letter()
    outer.add_attachment(b'%PDF-test\n%%EOF', maintype='application', subtype='pdf',
                         filename='bill.pdf')
    outer.add_attachment(thread)
    return outer


def inline(msg, payload, cid='signature@example.invalid', disposition='inline'):
    msg.add_related(payload, maintype='image', subtype='png', filename='logo.png',
                    cid=f'<{cid}>', disposition=disposition)


class AttachedCorrespondence(unittest.TestCase):
    def test_plain_thread_has_own_headers_and_does_not_choose_an_expense_workflow(self):
        thread = letter('Quoted correspondence\nEarlier reply', 'RE: Petty cash')
        thread['Cc'] = 'Team <team@example.invalid>'
        outer = packet(thread)
        outer.get_payload()[-1].set_param('filename', 'petty_cash.eml', header='Content-Disposition')
        mail = json.loads(json.dumps(parse_eml(outer.as_bytes())))
        self.assertEqual(mail['flags'], [])
        self.assertFalse(mail['kind'])
        self.assertEqual(mail['body'], 'Please see the attached invoice.')
        self.assertEqual(mail['thread']['body'], 'Quoted correspondence\nEarlier reply')
        self.assertEqual(mail['thread']['headers']['Subject'], 'RE: Petty cash')
        self.assertEqual(mail['thread']['headers']['Cc'], 'Team <team@example.invalid>')
        self.assertEqual([a['type'] for a in mail['attachments']], ['pdf'])

    def test_referenced_inline_art_is_scoped_to_its_own_letter(self):
        outer = letter('Invoice attached\n[cid:signature@example.invalid]')
        def png(color):
            stream = BytesIO()
            Image.new('RGB',(24,24),color).save(stream,format='PNG')
            return stream.getvalue()
        outside, inside = png('red'), png('blue')
        inline(outer, outside)
        thread = letter()
        thread.set_content('<p>Earlier reply</p><img src="cid:signature@example.invalid" alt="logo">'
                           '<script>hidden</script>', subtype='html')
        inline(thread, inside)
        single, = parse_eml(outer.as_bytes())['attachments']
        self.assertEqual((single['embedded'], single['cid']), ('body', 'signature@example.invalid'))
        outer.add_attachment(thread)
        mail = parse_eml(outer.as_bytes())
        self.assertEqual(mail['flags'], [])
        self.assertEqual(mail['thread']['body'], 'Earlier reply\n[logo]')
        images = mail['attachments']
        self.assertEqual([a['embedded'] for a in images], ['body', 'thread'])
        self.assertEqual([base64.b64decode(a['base64']) for a in images], [outside, inside])
        self.assertTrue(all(a['inline'] and a['cid'] == 'signature@example.invalid' for a in images))
        self.assertNotEqual(images[0]['part'], images[1]['part'])

    def test_nested_files_cannot_disappear_or_join_the_outer_invoice(self):
        for mime, data in [('application/pdf', b'%PDF-second\n%%EOF'), ('audio/wav', b'audio'),
                           ('application/zip', b'archive'), ('text/plain', b'other document')]:
            with self.subTest(mime=mime):
                thread = letter()
                major, minor = mime.split('/')
                thread.add_attachment(data, maintype=major, subtype=minor, filename='attachment')
                mail = parse_eml(packet(thread).as_bytes())
                self.assertIn('unsupported', mail['flags'])
                self.assertEqual([a['file'] for a in mail['attachments']], ['bill.pdf'])

    def test_only_referenced_unambiguous_inline_images_qualify(self):
        for disposition, cid, payload in [('inline', 'unrelated', b'image'),
                                          ('attachment', 'sig', b'image'),
                                          ('inline', 'sig', b'%PDF-hidden\n%%EOF')]:
            with self.subTest(disposition=disposition, cid=cid, data=payload):
                thread = letter('[cid:sig]')
                inline(thread, payload, cid, disposition)
                self.assertIn('unsupported', parse_eml(packet(thread).as_bytes())['flags'])
        thread = letter('[cid:sig]')
        inline(thread, b'first', 'sig')
        inline(thread, b'second', 'sig')
        self.assertIn('invalid', parse_eml(packet(thread).as_bytes())['flags'])

    def test_multiple_recursive_and_unreadable_threads_do_not_pass(self):
        two = packet(letter())
        two.add_attachment(letter())
        encoded = packet(letter())
        encoded.get_payload()[-1].replace_header('Content-Transfer-Encoding', 'base64')
        for outer in (two, packet(packet(letter())), encoded):
            self.assertIn('unsupported', parse_eml(outer.as_bytes())['flags'])
        self.assertIn('invalid', parse_eml(packet(letter(' ')).as_bytes())['flags'])

    def test_combined_limits_apply_across_both_envelopes(self):
        outer = letter('x' * 91_000)
        outer.add_attachment(letter('y' * 91_000))
        self.assertIn('invalid', parse_eml(outer.as_bytes())['flags'])
        thread = letter('[cid:logo]')
        inline(thread, b'last', 'logo')
        outer = packet(thread)
        for i in range(58):
            outer.add_attachment(b'%PDF-test\n%%EOF', maintype='application', subtype='pdf')
        with self.assertRaisesRegex(ValueError, '^invalid$'):
            parse_eml(outer.as_bytes())

    def test_screening_includes_attached_subject_body_and_alternative_html(self):
        alt = letter()
        alt.add_alternative('<div>Updated bank details</div>', subtype='html')
        for thread in (alt, letter('Updated bank details'), letter(subject='Updated bank details')):
            self.assertIn('bank', parse_eml(packet(thread).as_bytes())['flags'])
        policy = issue(['Sunpetal-Wren, Riley Clare'])['screen']
        recipient = letter()
        recipient['To'] = 'Riley Sunpetal-Wren <team@example.invalid>'
        for thread in (recipient, letter('Ask Riley Sunpetal-Wren')):
            self.assertTrue(held(parse_eml(packet(thread).as_bytes()), [], policy))
        self.assertFalse(held(parse_eml(packet(letter()).as_bytes()), [], policy))


class ThreadInvoicePlan(unittest.TestCase):
    invoice = 'INVOICE\nInvoice #T-5123\nOffice repairs\nTotal $24.30'

    def fixture(self, thread=None):
        mail = parse_eml(packet(thread or letter('Earlier message')).as_bytes())
        a = mail['attachments'][0]
        page = dict(id=1, part=a['part'], file=a['file'], page=1, text=self.invoice,
                    ocr=False, image=False, sha=a['sha'])
        return mail, [page]

    def test_thread_requires_express_and_excludes_text_from_ledger(self):
        mail, pages = self.fixture()
        normal = plan(mail, pages)
        self.assertEqual(normal['reason'], 'thread')
        self.assertFalse(normal['plans'])
        ready = plan(mail, pages, True)
        self.assertEqual(ready['status'], 'ready')
        self.assertEqual(ready['plans'][0]['label'], 'INVOICE')
        self.assertEqual(ready['plans'][0]['ids'], [1])
        self.assertNotIn(mail['thread']['body'], json.dumps(ready))
        self.assertEqual(ready, plan({k: v for k, v in mail.items() if k != 'thread'}, pages, True))

    def test_only_verified_white_trailing_pages_can_be_skipped(self):
        mail, pages = self.fixture()
        tail = dict(pages[0], text='', ocr=True, id=2, page=2)
        self.assertFalse(plan(mail, [*pages, tail], True)['plans'])
        tail['blank'] = True
        result = plan(mail, [*pages, tail], True)
        self.assertEqual(result['plans'][0]['ids'], [1, 2])
        self.assertNotEqual(result['plans'][0]['evidence'], plan(mail, pages, True)['plans'][0]['evidence'])
        for unsafe in ([dict(tail, id=1, page=1)], [*pages, dict(tail, text='Second page')],
                       [*pages, tail, dict(pages[0], id=3, page=3)]):
            self.assertFalse(plan(mail, unsafe, True)['plans'])

    def test_no_thread_merge_for_extra_documents_or_expense_requests(self):
        mail, pages = self.fixture()
        other = dict(pages[0], text=self.invoice.replace('5123', '9999'), id=2, page=2)
        self.assertFalse(plan(mail, [*pages, other], True)['plans'])
        self.assertFalse(plan(dict(mail, kind='CHEQUE_REQUEST'), pages, True)['plans'])
        extra = dict(mail['attachments'][0], part=7)
        mail['attachments'].append(extra)
        self.assertFalse(plan(mail, [*pages, dict(other, page=1, part=7)], True)['plans'])

    def test_attached_payment_change_and_missing_pages_hold(self):
        mail, pages = self.fixture(letter('Updated bank details'))
        self.assertEqual(plan(mail, pages, True)['reason'], 'bank')
        mail, pages = self.fixture()
        self.assertEqual(plan(mail, [], True)['reason'], 'missing')
        pages[0]['text'] += '\nPage 1 of 2'
        self.assertFalse(plan(mail, pages, True)['plans'])


class ReviewCopyTests(unittest.TestCase):
    """The review packet has no path into an archive job or payment release."""

    @staticmethod
    def make_mail(*, binary=True, reports=1, subject='FW: Invoice TR-501- Maintenance',
                  body='Notes on site conditions', other=None):
        nested = letter(body, subject='Earlier site correspondence')
        for index in range(reports):
            nested.add_attachment(b'%PDF-report\n%%EOF', maintype='application', subtype='pdf',
                                  filename=f'report-{index}.pdf')
        if other:
            nested.add_attachment(other)
        outer = letter('Attached are the maintenance records.', subject=subject)
        if binary:
            outer.add_attachment(nested.as_bytes(), maintype='application', subtype='octet-stream',
                                 filename='conversation.EML')
        else:
            outer.add_attachment(nested)
        for label in ('summary', 'billing'):
            outer.add_attachment(b'%PDF-'+label.encode()+b'\n%%EOF', maintype='application',
                                 subtype='pdf', filename=label+'.pdf')
        return outer

    @staticmethod
    def read(message):
        mail = parse_eml(message.as_bytes())
        chapters = {'summary.pdf': ['ESTIMATE # E-301\nTotal $80.00', 'Site photo'],
                    'billing.pdf': ['INVOICE # TR-502\nTotal $125.00', 'Work details', ''],
                    'report-0.pdf': ['Field inspection', 'Supporting details']}
        pages = []
        for part in mail['attachments']:
            for i,text in enumerate(chapters[part['file']], 1):
                pages.append(dict(id=len(pages)+1,part=part['part'],file=part['file'],page=i,
                                  text=text,image=False,sha=part['sha'],blank=not text))
        return mail,pages

    def test_reference_mismatch_only_offers_a_complete_copy(self):
        for binary in (False, True):
            mail,pages = self.read(self.make_mail(binary=binary))
            self.assertEqual(mail['flags'],[])
            self.assertTrue(mail['reviewPacket'])
            self.assertTrue(mail['attachments'][-1]['nested'])
            for express in (False, True):
                result = plan(mail,pages,express)
                self.assertEqual((result['status'],result['reason'],result['plans']),
                                 ('review','referenceConflict',[]))
                self.assertEqual(result['review'],dict(copyIds=[3,4,5,1,2,6,7],
                                                        subjectNumber='TR-501',invoiceNumber='TR-502'))

    def test_matching_subject_does_not_authorize_filing(self):
        mail,pages = self.read(self.make_mail(subject='Invoice TR-502',reports=0))
        for fast in (False,True):
            result = plan(mail,pages,fast)
            self.assertEqual(result['reason'],'packet')
            self.assertEqual(result['review']['copyIds'],[3,4,5,1,2])
            self.assertFalse(result['plans'])

    def test_never_drops_or_reassigns_unaccounted_sources(self):
        mail,pages = self.read(self.make_mail())
        for altered in (pages[:-2], [dict(p,sha='changed') for p in pages],
                        [dict(p,text='INVOICE TR-999') if p['id']==6 else p for p in pages],
                        [dict(p,text='Not a quote') if p['id']==1 else p for p in pages]):
            self.assertNotIn('review',plan(mail,altered,True))
        for outer in (self.make_mail(reports=2),self.make_mail(other=letter())):
            mail,pages = self.read(outer)
            self.assertIn('unsupported',mail['flags'])
            self.assertNotIn('review',plan(mail,pages,False))

    def test_malformed_attached_binary_email_remains_blocked(self):
        outer = self.make_mail()
        part = next(outer.iter_attachments())
        self.assertTrue(part.get_filename().endswith('.EML'))
        part.set_payload(base64.b64encode(b'not a message').decode())
        mail,pages = self.read(outer)
        self.assertIn('unsupported',mail['flags'])
        self.assertNotIn('review',plan(mail,pages,True))

    def test_nested_screening_covers_report_and_correspondence(self):
        for body in ('Updated bank details','Earlier site correspondence'):
            mail,pages = self.read(self.make_mail(body=body))
            if 'bank' not in body:
                pages[-1]['text']='Updated bank details'
            result = plan(mail,pages,True)
            self.assertEqual(result['reason'],'bank')
            self.assertNotIn('review',result)
        policy = issue(['Sunpetal-Wren, Riley Clare'])['screen']
        mail,pages = self.read(self.make_mail(body='Contact Riley Sunpetal-Wren'))
        self.assertTrue(held(mail,pages,policy))
        mail,pages = self.read(self.make_mail())
        pages[-1]['text'] = 'Riley Sunpetal-Wren'
        self.assertTrue(held(mail,pages,policy))
