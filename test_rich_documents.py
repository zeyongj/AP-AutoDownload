"""Mixed Office and HTML packages, from synthetic MIME to verified PDF."""
from email.message import EmailMessage
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from pypdf import PdfReader

from documents import analyze_mail, image_for_page
from pilot.bridge import parse_eml, plan
from store import Trial
from test_docx import NS, para, LOGO
from test_xlsx import _sheet, _workbook


def word(number):
    output = BytesIO()
    body = ''.join(map(para, (
        'Invoice '+number, 'Vendor: Sample Services Ltd', 'Bill to: Fictional Property Ltd',
        'Invoice date: 2026-10-20', 'Invoice total: CAD 212.16')))
    with ZipFile(output, 'w') as z:
        z.writestr('[Content_Types].xml','<Types><Override PartName="/word/document.xml" '
                   'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
        z.writestr('_rels/.rels','<Relationships><Relationship Id="doc" Target="word/document.xml"/></Relationships>')
        z.writestr('word/document.xml',f'<w:document {NS}><w:body>{body}</w:body></w:document>')
    return output.getvalue()


def sheet(text):
    return _sheet(f'<c t="inlineStr"><is><t>{text}</t></is></c>')


def packet(*numbers, workbook=None, logo=LOGO):
    msg = EmailMessage()
    msg['Subject'] = 'Attached invoices'
    msg['From'] = 'Sample Services <ap@vendor.invalid>'
    msg['To'] = 'Review <review@buyer.invalid>'
    msg.set_content('Please see your invoice and schedule.')
    msg.add_alternative('<h2>Record copy</h2><img src="cid:LOGO@example.invalid">'
                        '<table><tr><td>Reference</td><td><b>Closing details</b></td></tr></table>'
                        '<script>IGNORE_SCRIPT</script>', subtype='html')
    msg.get_payload()[1].add_related(logo, maintype='image', subtype='png',
                                    cid='<logo@example.invalid>', disposition='inline')
    msg.add_attachment(workbook if workbook is not None else
                       _workbook(sheet('Labour breakdown'),sheet('Materials breakdown')),
                       maintype='application',subtype='octet-stream',filename='Schedule.xlsx')
    for n in numbers:
        msg.add_attachment(word(n),maintype='application',subtype='octet-stream',filename=n+'.docx')
    return msg.as_bytes()


def inspect(raw):
    mail = json.loads(json.dumps(parse_eml(raw)))
    pages = []
    for item in mail['attachments']:
        doc = item.pop('office',None)
        item.pop('base64')
        if doc:
            for n,p in enumerate(doc['pages'],1):
                pages.append(dict(id=len(pages)+1,part=item['part'],file=item['file'],page=n,
                                  text=p['text'],office=doc['format'],sha=item['sha'],image=False,ocr=False))
    return mail,pages


class DocumentPackages(unittest.TestCase):
    def test_worksheet_order_and_printed_email_both_modes(self):
        raw = packet('QS-4532')
        mail,pages = inspect(raw)
        self.assertEqual(mail['flags'],[])
        self.assertEqual(mail['rich']['cids'],['logo@example.invalid'])
        self.assertEqual(pages[-1]['sha'],sha256(word_from(raw)).hexdigest())
        for fast in (False,True):
            with self.subTest(express=fast), TemporaryDirectory() as tmp:
                result = plan(mail,pages,fast)
                self.assertEqual(result['status'],'ready',result)
                self.assertEqual(result['plans'][0]['ids'],[3,1,2])
                self.assertEqual(plan(mail,pages[:1],fast)['reason'],'missing')
                trial = Trial(Path(tmp)/'out',Path(tmp)/'db')
                try:
                    record = trial.import_mail(raw,ocr=False,express=fast)
                    self.assertFalse(record['needsReview'],record.get('warnings'))
                    item, = record['filesMade']
                    _, data = trial.verified_output(item['id'])
                    pdf = PdfReader(BytesIO(data),strict=True)
                    self.assertEqual(len(pdf.pages),4)
                    for p,marker in zip(pdf.pages,['QS-4532','Labour breakdown','Materials breakdown','Closing details']):
                        text = p.extract_text()
                        self.assertIn(marker,text)
                        self.assertEqual('EXPRESS MODE' in text,fast)
                        self.assertNotIn('IGNORE_SCRIPT',text)
                        self.assertNotIn('/Annots',p)
                    self.assertTrue(pdf.pages[-1].images)
                    self.assertTrue(trial.import_mail(raw,ocr=False,express=fast)['repeated'])
                finally:
                    trial.close()

    def test_ambiguous_schedule_or_unconvertible_attachment_never_partially_filed(self):
        for raw in (packet('QS-4532','QS-4533'),packet('QS-4532',workbook=b'protected'),
                    packet('QS-4532',workbook=_workbook(_sheet('<c><f>1+1</f></c>'))),
                    packet('QS-4532',logo=b'unreadable')):
            for fast in (False,True):
                result=plan(*inspect(raw),express=fast)
                self.assertEqual(result['status'],'review')
                self.assertFalse(result['plans'])
                with TemporaryDirectory() as tmp:
                    trial=Trial(Path(tmp)/'out',Path(tmp)/'db')
                    try:
                        row=trial.import_mail(raw,ocr=False,express=fast)
                        self.assertTrue(row['needsReview'])
                        self.assertFalse(row['filesMade'])
                    finally:
                        trial.close()

    def test_converted_preview_verifies_staged_pdf(self):
        with TemporaryDirectory() as tmp:
            cache=Path(tmp)/'cache'
            cache.mkdir()
            page=analyze_mail(packet('QS-4532'),cache,False)['pages'][0]
            self.assertEqual(page['office'],'xlsx')
            image_for_page(cache,page,320)
            (cache/(str(page['part'])+'.converted')).write_bytes(b'changed')
            with self.assertRaises(ValueError):
                image_for_page(cache,page,320)


def word_from(raw):
    from email import message_from_bytes
    from email.policy import default
    return next(p.get_payload(decode=True) for p in message_from_bytes(raw,policy=default).walk()
                if p.get_filename()=='QS-4532.docx')
