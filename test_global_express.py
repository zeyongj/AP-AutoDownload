"""Transient review copies. Only synthetic MIME, local HTTP and temporary ledgers."""
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from pypdf import PdfReader, PdfWriter

import app
from store import Problem, Trial
from test_documents import attach, image_bytes, message
from test_express import pdf
from test_rich_documents import packet
import test_team_http


def correspondence():
    outer=message('Top-level original.',subject='Forwarded invoice 908')
    attach(outer,pdf((650,560)),'estimate.pdf')
    attach(outer,image_bytes(),'photo.png','image/png')
    inner=message('Earlier discussion.',subject='Original thread')
    attach(inner,pdf((420,420)),'report.pdf')
    attach(outer,inner.as_bytes(),'note.eml','application/octet-stream')
    attach(outer,pdf((612,792),(612,792)),'invoice-909.pdf')
    return outer.as_bytes()


def checked(data):
    reader=PdfReader(BytesIO(data),strict=True)
    for page in reader.pages:
        if 'EXPRESS MODE / REVIEW COPY / NOT FOR PAYMENT' not in page.extract_text():
            raise AssertionError('Unmarked page')
        if page.get('/Annots'):
            raise AssertionError('Annotations survived flattening')
    return reader


class LocalCopies(unittest.TestCase):
    def setUp(self):
        home=TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.root=Path(home.name)
        self.trial=Trial(self.root/'out',self.root/'db')
        self.addCleanup(lambda:self.trial.close())

    def restart(self):
        self.trial.close()
        self.trial=Trial(self.root/'out',self.root/'db')

    def call(self,path,**args):
        with app.Server(self.trial) as server:
            return app.api(server,path,json.dumps(args).encode(),{})

    def test_copy_order_reattachment_and_preference_survive_restart(self):
        self.assertFalse(self.call('/info')['globalExpress'])
        with self.assertRaises(Problem):
            self.call('/express-preference',enabled='yes')
        self.call('/express-preference',enabled=True)
        raw=correspondence()
        report=self.trial.import_mail(raw,ocr=False)
        mid=report['mid']
        self.assertTrue(report['needsReview'] and report['copyCandidate'])
        before=self.trial.dashboard()
        self.restart()
        self.assertTrue(self.call('/info')['globalExpress'])
        with self.assertRaises(Problem):
            self.trial.review_copy(mid)
        self.assertTrue(self.trial.import_mail(raw,ocr=False)['prior'])
        name,data=self.call('/express-copy',mid=mid)
        self.assertEqual(name,'REVIEW_COPY_'+mid[:12]+'.pdf')
        reader=checked(data)
        self.assertEqual(len(reader.pages),7)
        self.assertEqual([o.title for o in reader.outline],
                         ['invoice-909.pdf','estimate.pdf','photo.png','report.pdf',
                          'Attached email thread','Covering email'])
        self.assertEqual([reader.get_destination_page_number(o) for o in reader.outline],[0,2,3,4,5,6])
        self.assertIn('Earlier discussion.',reader.pages[5].extract_text())
        self.assertIn('Top-level original.',reader.pages[6].extract_text())
        self.assertTrue(self.trial.get(mid)['needsReview'])
        self.assertEqual(self.trial.dashboard(),before)
        self.assertEqual(list(self.trial.out.iterdir()),[])
        self.assertEqual(list(Path(self.trial.cache.name).iterdir()),[self.trial.path(mid)])
        self.assertEqual((self.trial.path(mid)/'mail.eml').read_bytes(),raw)
        self.assertEqual(self.trial.history()['events'][0]['action'],'下载极速核对副本')

    def test_body_only_office_and_claim_mismatch_do_not_enter_the_archive(self):
        for raw,markers in (
                (message('Fictional invoice 404',subject='Invoice 404').as_bytes(),['Fictional invoice 404']),
                (packet('EXP-007'),['EXP-007','Labour breakdown','Materials breakdown','Closing details']),
                (app.claim_examples()[-1].read_bytes(),[])):
            row=self.trial.import_mail(raw,ocr=False,auto=False)
            before=self.trial.dashboard()
            reader=checked(self.trial.review_copy(row['mid'])[1])
            if markers:
                self.assertEqual(len(reader.pages),len(markers))
                for page,marker in zip(reader.pages,markers):
                    self.assertIn(marker,page.extract_text())
            self.assertEqual(self.trial.dashboard(),before)
        self.assertEqual(self.trial.dashboard()['claims']['mismatches'],1)
        self.assertEqual(self.trial.dashboard()['files'],0)

    def test_refuse_incomplete_encrypted_or_changed_originals(self):
        secured=PdfWriter()
        secured.add_blank_page(612,792)
        secured.encrypt('fictional')
        blob=BytesIO()
        secured.write(blob)
        for invalid in (b'%PDF-bad',blob.getvalue(),b'unsupported bytes'):
            mail=message('See attachments.',subject='Invoice attached')
            attach(mail,pdf((590,790)),'readable.pdf')
            attach(mail,invalid,'other.pdf')
            mid=self.trial.import_mail(mail.as_bytes(),ocr=False)['mid']
            with self.assertRaisesRegex(Problem,'无法完整读取'):
                self.trial.review_copy(mid)
        mid=self.trial.import_mail(correspondence(),ocr=False)['mid']
        with self.assertRaisesRegex(Problem,'大小上限'):
            self.trial.review_copy(mid,budget=12)
        (self.trial.path(mid)/'mail.eml').write_bytes(b'changed')
        with self.assertRaisesRegex(Problem,'已改变'):
            self.trial.review_copy(mid)
        self.assertEqual(self.trial.dashboard()['files'],0)

    def test_current_roster_applies_to_reattached_summary(self):
        raw=message('Hello Fictional Sampleton',subject='Invoice 9999').as_bytes()
        mid=self.trial.import_mail(raw,ocr=False)['mid']
        self.restart()
        self.trial.edit_roster('add',{'names':['Sampleton, Fictional']})
        record=self.trial.import_mail(raw,ocr=False)
        self.assertTrue(record['prior'])
        with self.assertRaisesRegex(Problem,'薪资管理员'):
            self.trial.review_copy(mid)


class TeamCopies(unittest.TestCase):
    def setUp(self):
        self.web=web=test_team_http.TeamHTTPTests()
        self.addCleanup(web.doCleanups)
        web.setUp()

    def test_authenticated_download_respects_queue_and_never_recredits_work(self):
        web=self.web
        web.api('/express-preference',payload={'enabled':True},status=403)
        row=web.api('/import',payload=correspondence())
        self.assertTrue(row['copyCandidate'])
        case=web.change(web.api('/queue')['items'][0],'claim','peer')
        before=web.scanners()
        for role in ('clerk','lead'):
            headers,data=web.request('/express-copy',role,dict(mid=row['mid']))
            self.assertEqual(headers.get_content_type(),'application/pdf')
            self.assertEqual(len(checked(data).pages),7)
        self.assertEqual(before,web.scanners())
        self.assertEqual(web.api('/queue')['items'][0],case)
        web.change(web.change(case,'release','peer'),'resolve',reason='duplicate')
        self.assertFalse(web.api('/info')['session'][0]['copyCandidate'])
        web.api('/express-copy',payload={'mid':row['mid']},status=400)
        web.api('/express-copy',payload={'mid':row['mid']},override={'X-AP-Key':'wrong'},status=403)

    def test_zip_independent_failures_minimal_manifest_and_audit(self):
        web=self.web
        web.api('/roster-add','lead',{'names':['Starvale, Morgan']})
        ids=[web.api('/import',payload=raw)['mid'] for raw in (
            app.examples()[2].read_bytes(),app.examples()[12].read_bytes(),
            app.claim_examples()[1].read_bytes(),correspondence())]
        before=web.api('/queue')['items']
        headers,data=web.request('/express-copy',payload=dict(mids=ids+ids))
        self.assertEqual(headers.get_content_type(),'application/zip')
        self.assertEqual((headers['X-Copies-Ready'],headers['X-Copies-Skipped']),('1','3'))
        with ZipFile(BytesIO(data)) as batch:
            name='REVIEW_COPY_'+ids[-1][:12]+'.pdf'
            self.assertEqual(batch.namelist(),[name,'skips.txt'])
            self.assertEqual(len(checked(batch.read(name)).pages),7)
            text=batch.read('skips.txt').decode()
            self.assertEqual([line[:12] for line in text.splitlines()],[m[:12] for m in ids[:3]])
            self.assertNotIn('Starvale',text)
            self.assertNotIn('Fictional',text)
        self.assertEqual(web.api('/queue')['items'],before)
        events=web.api('/audit','lead',{'action':'express-copy'})['items']
        self.assertEqual([r['result'] for r in events],['ok','failed','failed','failed'])
        self.assertEqual([r['reference'] for r in events],[mid[:12] for mid in reversed(ids)])
        self.assertEqual(web.api('/dashboard')['files'],0)
        for mids in ([],ids*6,['../source'],[1],None):
            web.api('/express-copy',payload=dict(mids=mids),status=400)

    def test_expired_session_never_returns_a_partial_zip(self):
        web=self.web
        mid=web.api('/import',payload=message('Hello',subject='Invoice 999').as_bytes())['mid']
        original=app.Local._call
        def revoke_between_items(handler,raw,user,key):
            answer=original(handler,raw,user,key)
            if handler.path=='/express-copy':
                web.access('clerk',False,1)
            return answer
        with patch.object(app.Local,'_call',revoke_between_items):
            web.api('/express-copy',payload={'mids':[mid,'0'*64]},status=403)


if __name__=='__main__':
    unittest.main()
