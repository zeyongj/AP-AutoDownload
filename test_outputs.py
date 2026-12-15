"""Ledger, recovery and preview regressions. Never use a real mailbox."""
import base64
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PIL import Image

import app
from store import Trial, Problem


class Archive(unittest.TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home=Path(temp.name)
        self.trial=Trial(self.home/'out',self.home/'db')
        self.addCleanup(lambda:self.trial.close())
        self.raw=app.examples()[0].read_bytes()

    def api(self,path,**args):
        return app.api(self,path,json.dumps(args).encode(),{})

    def test_ledger_totals_are_not_a_count_of_history_events(self):
        self.assertEqual(app.OUT,app.HERE/'test')
        self.assertEqual(self.api('/dashboard')['mail'],0)
        self.trial.import_mail(self.raw,ocr=False)
        self.trial.import_mail(self.raw,ocr=False)
        for _ in range(251):
            self.trial.log('batch','read')
        self.assertEqual(len(self.trial.history()['events']),250)
        d=self.api('/dashboard')
        self.assertEqual((d['mail'],d['files'],d['pages'],d['held']),(1,2,8,0))
        self.assertEqual(len(d['labels']),3)
        self.assertEqual(self.api('/outputs',search='nm-1048')['total'],1)
        self.assertEqual(self.api('/outputs',search='%')['total'],0)
        self.assertEqual(self.api('/outputs',offset=1)['items'],d['recent'][1:])
        self.assertNotIn(str(self.home),json.dumps(d))

    def test_open_first_and_last_pages_from_legacy_folder_after_restart(self):
        report=self.trial.import_mail(self.raw,ocr=False)
        row=report['filesMade'][0]
        self.trial.close()
        self.trial=Trial(self.home/'other',self.home/'db')
        self.assertEqual(len(self.trial.live),0)
        images=[]
        for page in (1,row['pages']):
            res=self.api('/pdf-page',id=row['id'],page=page)
            images.append(base64.b64decode(res['image']))
            with Image.open(io.BytesIO(images[-1])) as im:
                self.assertEqual(im.format,'JPEG')
                self.assertLess(im.width*im.height,5600000)
        self.assertNotEqual(*images)
        self.assertEqual(list(Path(self.trial.cache.name).iterdir()),[])

    def test_preview_rejects_unregistered_files_pages_and_non_integers(self):
        row=self.trial.import_mail(self.raw,ocr=False)['filesMade'][0]
        with patch('store.invoke',side_effect=AssertionError('unexpected conversion')):
            for key in (None,'../invoice.pdf',str(self.trial.out/row['name']),'0'*64,[]):
                with self.assertRaises(Problem):
                    self.api('/pdf-page',id=key,page=1)
            for page in (0,True,-1,'1',row['pages']+1):
                with self.assertRaises(Problem):
                    self.api('/pdf-page',id=row['id'],page=page)

    def test_altered_pdf_is_held_before_render_and_after_restart(self):
        row=self.trial.import_mail(self.raw,ocr=False)['filesMade'][0]
        file=self.trial.out/row['name']
        original=file.read_bytes()
        file.write_bytes(b'changed')
        with patch('store.invoke',side_effect=AssertionError('unverified render')):
            with self.assertRaises(Problem):
                self.api('/pdf-page',id=row['id'],page=1)
        self.assertEqual(self.api('/dashboard')['held'],1)
        file.write_bytes(original)
        self.trial.close()
        self.trial=Trial(self.home/'out',self.home/'db')
        with self.assertRaises(Problem):
            self.api('/pdf-page',id=row['id'],page=1)

    def test_missing_output_cannot_be_linked_to_a_resend(self):
        first=self.trial.import_mail(self.raw,ocr=False)
        for item in first['filesMade']:
            (self.trial.out/item['name']).unlink()
        second=self.trial.import_mail(b'X-Resend: yes\r\n'+self.raw,ocr=False)
        self.assertEqual(len(second['errors']),2)
        self.assertFalse(any(inv.get('result') for inv in second['invoices']))
        self.assertEqual(self.api('/dashboard')['held'],2)
        self.assertFalse(list(self.trial.out.iterdir()))

    def test_reanalysis_restores_verified_links_without_republishing(self):
        self.trial.import_mail(self.raw,ocr=False)
        second=self.trial.import_mail(b'X-Resend: yes\r\n'+self.raw,ocr=False)
        saved=self.trial.reopen(second['mid'],ocr=False)
        self.assertTrue(all(i.get('result') for i in saved['invoices']))
        self.assertEqual(self.api('/dashboard')['files'],2)

    def test_crash_before_finish_recovers_index_and_original_pdf(self):
        t=self.trial
        report=t.import_mail(self.raw,auto=False,ocr=False)
        with patch.object(t.ledger,'_finish',side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                t.publish(report['mid'],dict(report['invoices'][0],confirm=True))
        self.assertEqual(self.api('/outputs')['total'],0)
        t.close()
        self.trial=Trial(self.home/'out',self.home/'db')
        self.assertEqual(self.api('/outputs')['total'],1)
        self.assertEqual(self.trial.db.execute('SELECT count(*) FROM dup_index').fetchone()[0],2)
