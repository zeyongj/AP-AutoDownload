"""Synthetic end-to-end checks for local and intranet Express invoice filing."""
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
from store import Trial
from test_documents import message, attach, image_bytes
from test_express import pdf
from test_outlook_msg import attached, compound, file_part, invoice_pdf, message as outlook
import test_team_http


def photo_packet(filename='Photo_1.png', body='Invoice and photos attached.'):
    letter = message(body, subject='Building maintenance')
    attach(letter, image_bytes((700, 500)), filename, 'image/png')
    attach(letter, pdf((612, 792)), 'invoice-55.pdf')
    attach(letter, image_bytes((650, 400)), 'IMG_002.png', 'image/png')
    return letter.as_bytes()


def thread_packet(body='Earlier correspondence', extra=False, count=1):
    letter = message('Covering note.', subject='Invoice SAMPLE-501')
    thread = message(body+'\n[cid:logo]', subject='Earlier note')
    thread.add_attachment(image_bytes((620, 125)), maintype='image', subtype='png',
                          filename='banner.png', disposition='inline', cid='<logo>')
    if extra:
        attach(thread, invoice_pdf(), 'another.pdf')
    letter.add_attachment(thread)
    output = io.BytesIO()
    writer = canvas.Canvas(output,pagesize=(612,792),invariant=1)
    for index in range(1,count+1):
        writer.drawString(40,710,'INVOICE')
        writer.drawString(40,680,'Invoice #SAMPLE-501')
        writer.drawString(40,650,'Building maintenance')
        writer.drawString(40,620,f'Page {index} of {count}')
        writer.showPage()
    writer.showPage()  # demonstrably white trailing sheet
    writer.save()
    attach(letter, output.getvalue(), 'invoice.pdf')
    return letter.as_bytes()


class ExpressInvoices(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.trial = Trial(self.home/'out', self.home/'db')
        self.addCleanup(lambda: self.trial.close())

    def restart(self):
        self.trial.close()
        self.trial = Trial(self.home/'out', self.home/'db')

    def result(self, record):
        self.assertFalse(record['needsReview'])
        item, = record['filesMade']
        self.assertEqual(item['express'], 'INVOICE')
        name, data = self.trial.verified_output(item['id'])
        self.assertTrue(name.startswith('EXPRESS_MODE_INVOICE_'))
        pdf = PdfReader(io.BytesIO(data),strict=True)
        for page in pdf.pages:
            self.assertIn('EXPRESS MODE',page.extract_text())
            self.assertNotIn('/Annots',page)
        return pdf

    def test_reimport_pending_scan_keeps_one_mail_and_invoice_photo_body_order(self):
        packet = photo_packet()
        first = self.trial.import_mail(packet,ocr=False)
        self.assertTrue(first['needsReview'])
        self.assertFalse(first['filesMade'])
        self.restart()
        quick = self.trial.import_mail(packet,express=True)
        self.assertEqual(first['mid'],quick['mid'])
        self.assertFalse(quick['repeated'])
        pdf = self.result(quick)
        self.assertEqual([item.title for item in pdf.outline],
                         ['Invoice','Supporting photos','Source email'])
        self.assertEqual(len(pdf.pages),4)
        self.assertEqual(pdf.pages[1].images[0].image.size,(700,500))
        self.assertEqual(pdf.pages[2].images[0].image.size,(650,400))
        self.assertIn('Invoice and photos attached.',pdf.pages[-1].extract_text())
        self.restart()
        self.assertTrue(self.trial.import_mail(packet,express=True)['repeated'])
        counts = self.trial.dashboard()
        self.assertEqual((counts['mail'],counts['files'],counts['pages']),(1,1,4))

    def test_attached_correspondence_keeps_signature_and_skips_only_white_tail(self):
        record = self.trial.import_mail(thread_packet(count=5),express=True)
        self.assertFalse({'thread','artwork','screenText','expressPlans'} & record.keys())
        self.assertNotIn('Earlier correspondence',json.dumps(record))
        pdf = self.result(record)
        self.assertEqual(len(pdf.pages),7)
        self.assertEqual([entry.title for entry in pdf.outline],
                         ['Invoice','Attached email thread','Covering email'])
        self.assertIn('Earlier correspondence',pdf.pages[5].extract_text())
        self.assertEqual(pdf.pages[5].images[0].image.size,(620,125))
        self.assertIn('Covering note.',pdf.pages[6].extract_text())
        self.assertEqual(len(record['pages']),6)

    def test_full_msg_with_attached_discussion_uses_same_plan(self):
        packet = compound(outlook(file_part(),attached(outlook(nested=True,body='Earlier MSG'))))
        self.assertFalse(self.trial.import_mail(packet,ocr=False)['filesMade'])
        report = self.trial.import_mail(packet,express=True)
        result = self.result(report)
        self.assertEqual(len(result.pages),3)
        self.assertIn('Earlier MSG',result.pages[1].extract_text())
        self.assertIn('Please see the invoice.',result.pages[2].extract_text())

    def test_guardrails_on_thread_photos_and_unsupported_msg(self):
        self.trial.edit_roster('add',{'names':['Sunpetal-Wren, Riley']})
        held = self.trial.import_mail(thread_packet('Contact Riley Sunpetal-Wren'),express=True)
        self.assertTrue(held['payrollHold'])
        self.assertFalse(held['filesMade'])
        for packet in [thread_packet('Updated bank details'),thread_packet(extra=True),
                       photo_packet('receipt.png'),photo_packet(body='The invoice is incorrect.'),
                       compound(outlook(file_part(method=2)))]:
            report = self.trial.import_mail(packet,express=True,ocr=False)
            self.assertTrue(report['needsReview'])
            self.assertFalse(report['filesMade'])
        self.assertEqual(self.trial.dashboard()['files'],0)
        history=json.dumps(self.trial.history())
        self.assertNotIn('Earlier correspondence',history)
        self.assertNotIn('Riley',history)
        self.assertNotIn('Updated bank details',history)

    def test_white_sheet_alone_cannot_impersonate_a_scan(self):
        output=io.BytesIO()
        blank=canvas.Canvas(output,invariant=1)
        blank.showPage()
        blank.save()
        mail=message('Invoice attached.',subject='Invoice SAMPLE-501')
        attach(mail,output.getvalue(),'invoice.pdf')
        result=self.trial.import_mail(mail.as_bytes(),express=True)
        self.assertTrue(result['needsReview'])
        self.assertFalse(result['filesMade'])

    def test_no_ocr_for_clear_packets_no_express_for_graph(self):
        with patch('documents.ocr_text',side_effect=AssertionError('unexpected OCR')):
            result = analyze_mail(photo_packet(),self.home/'check',True,True)
            self.assertEqual(result['expressKind'],'INVOICE')
        result = self.trial.import_mail(app.examples()[0].read_bytes(),source='graph:fake',express=True)
        self.assertEqual(len(result['filesMade']),2)
        self.assertFalse(any(item['express'] for item in result['filesMade']))

    def test_old_request_archive_survives_upgrade_and_split_preserves_shared_quote(self):
        db = self.trial.db
        db.executescript("""
           DROP TABLE express_copies;
           CREATE TABLE express_copies(key TEXT PRIMARY KEY,mid TEXT UNIQUE NOT NULL,kind TEXT NOT NULL);
        """)
        request = self.trial.import_mail(app.claim_examples()[0].read_bytes(),express=True)
        entry, = request['filesMade']
        before = self.trial.verified_output(entry['id'])
        self.restart()
        record = self.trial.import_mail(app.examples()[0].read_bytes(),express=True)
        self.assertFalse(record['needsReview'])
        first, second = record['filesMade']
        self.assertEqual((json.loads(first['inv_ids']),json.loads(first['support'])),([1,2],[4,5]))
        self.assertEqual((json.loads(second['inv_ids']),json.loads(second['support'])),([3],[4]))
        self.assertEqual(self.trial.verified_output(entry['id']),before)
        self.assertEqual(self.trial.dashboard()['express'],3)

    def test_duplicate_sources_and_revisions_do_not_cross_filing_modes(self):
        raw = app.examples()[0].read_bytes()
        self.trial.import_mail(raw,express=True)
        for index,express in enumerate((True,False)):
            resend = f'X-Resend: {index}\r\n'.encode()+raw
            record = self.trial.import_mail(resend,express=express)
            self.assertFalse(record['filesMade'])
            self.assertTrue(record['needsReview'])
        self.assertEqual(self.trial.dashboard()['files'],2)
        base = compound(outlook(file_part()))
        self.result(self.trial.import_mail(base,express=True))
        revised = io.BytesIO()
        page = canvas.Canvas(revised,invariant=1)
        lines=['INVOICE','Invoice #SAMPLE-501','Revised amount','Total CAD $200.00']
        for idx,text in enumerate(lines):
            page.drawString(45,710-idx*30,text)
        page.save()
        report = self.trial.import_mail(compound(outlook(file_part(revised.getvalue()))),express=True)
        self.assertFalse(report['filesMade'])
        self.assertTrue(report['errors'])

    def test_intranet_claimed_reviews_cannot_be_bypassed(self):
        server = test_team_http.TeamHTTPTests()
        self.addCleanup(server.doCleanups)
        server.setUp()
        packet = photo_packet()
        server.api('/import',payload=packet)
        task, = server.api('/queue')['items']
        claimed = server.change(task,'claim','peer')
        express = {'X-Express':'1'}
        for user in ('peer','clerk'):
            server.api('/import',user,packet,override=express,status=409)
        server.change(claimed,'release','peer')
        record = server.api('/import','peer',packet,override=express)
        entry, = record['filesMade']
        self.assertTrue(entry['express'])
        self.assertEqual(server.api('/queue')['total'],1)
        _, data = server.request('/download','clerk',{'id':entry['id']})
        self.assertEqual(len(PdfReader(io.BytesIO(data)).pages),4)


if __name__ == '__main__':
    unittest.main()
