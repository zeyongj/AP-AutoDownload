"""End-to-end review controls using only generated .eml fixtures and a disposable ledger."""
from copy import deepcopy
from email import policy
from email.parser import BytesParser
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PIL import ImageChops, ImageStat
from pypdf import PdfReader
import pypdfium2 as pdfium

import app
from documents import render
from store import Problem, Trial


class ReviewFlow(unittest.TestCase):
    NAME = 'Starvale, Morgan'  # Fictional payee in fixture 22

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.trial = Trial(self.home / 'out', self.home / 'db')
        self.addCleanup(lambda: self.trial.close())
        self.raw = app.claim_examples()[1].read_bytes()

    def restart(self):
        self.trial.close()
        self.trial = Trial(self.home / 'out', self.home / 'db')

    def api(self, path, **args):
        return app.api(self, path, json.dumps(args).encode(), {})

    def import_mail(self, auto=True):
        # Raw import intentionally bypasses the simulated hold on the sample button.
        return app.api(self, '/import', self.raw, {'X-Auto': '1' if auto else '0', 'X-OCR': '0'})

    def test_sample_batch_checks_and_persistent_totals(self):
        for n, checks in [
            (21, ('pass', 'pass', 'pass')),
            (22, ('pass', 'pass', 'pass')),
            (23, ('pass', 'pass', 'pass')),
            (24, ('fail', 'review', 'fail')),  # missing receipt
            (25, ('pass', 'fail', 'pass')),    # swapped amounts, balanced total
            (26, ('pass', 'pass', 'fail')),    # request total exceeds receipt sum
        ]:
            with self.subTest(sample=n):
                r = self.api('/sample', index=n-1, auto=True, ocr=False)
                self.assertEqual(r['claim']['checks'], dict(zip(('included', 'amounts', 'total'), checks)))
                self.assertEqual(r['payrollHold'], n == 22)
                self.assertEqual(r['needsReview'], n not in (21, 23))
                self.assertEqual(len(r['filesMade']), int(n in (21, 23)))
        self.assertEqual(self.api('/roster')['names'], [])
        self.restart()
        d = self.api('/dashboard')
        self.assertEqual((d['mail'], d['files'], d['pages']), (6, 2, 8))
        self.assertEqual(d['claims'], dict(requests=6, pending=4, mismatches=3, payroll=1))
        self.assertEqual(self.api('/outputs')['total'], 2)

    def test_removed_name_and_restart_do_not_clear_hold(self):
        self.api('/roster-add', names=[self.NAME])
        self.restart()
        self.assertEqual(self.api('/roster')['names'], [self.NAME])
        r = self.import_mail()
        mid = r['mid']
        self.assertTrue(r['payrollHold'])
        self.assertEqual(r['matches'], [self.NAME])
        self.assertFalse(r['filesMade'])
        result = self.api('/claim-check', mid=mid, data=dict(r['claim'], form=1))
        self.assertEqual(result['token'], '')
        with self.assertRaises(Problem):
            self.api('/claim-publish', mid=mid, token='', confirmed=True)
        self.api('/roster-remove', name=self.NAME)
        self.restart()
        self.assertEqual(self.api('/roster')['names'], [])
        self.assertTrue(self.import_mail()['payrollHold'])
        with self.assertRaises(Problem):
            self.api('/release-hold', mid=mid, confirmed=True, reference='REF-123')
        r = self.api('/reopen', mid=mid, ocr=False)
        self.assertTrue(r['payrollHold'])
        for confirmed, ref in [(False, 'REF-123'), (True, ''), (True, '   ')]:
            with self.assertRaises(Problem):
                self.api('/release-hold', mid=mid, confirmed=confirmed, reference=ref)
        self.assertEqual(self.api('/dashboard')['claims']['payroll'], 1)
        r = self.api('/release-hold', mid=mid, confirmed=True, reference='REF-123')['report']
        self.assertFalse(r['payrollHold'])
        self.assertTrue(r['needsReview'])
        self.assertFalse(r['filesMade'])
        refs = self.trial.db.execute('SELECT reference FROM payroll_releases WHERE mid=?', (mid,))
        self.assertEqual([row[0] for row in refs], ['REF-123'])
        self.assertEqual(self.api('/dashboard')['claims']['payroll'], 0)

    def test_recheck_approval_package_and_idempotence(self):
        r = self.import_mail(auto=False)
        mid = r['mid']
        data = dict(deepcopy(r['claim']), form=1)
        # A valid generic invoice submission must not bypass request checks.
        inv = dict(number=data['number'], vendor=data['payee'], buyer=data['buyer'],
                   amount=data['total'], pages=[1], support=[2, 3], confirm=True)
        with self.assertRaises(Problem):
            self.api('/publish', mid=mid, inv=inv)
        with self.assertRaises(Problem):
            self.api('/claim-check', mid=mid, data=dict(data, form=2))
        old = self.api('/claim-check', mid=mid, data=data)['token']
        self.assertTrue(old)
        # Client carries the original passing verdicts. Recalculate from changed evidence.
        wrong = self.api('/claim-check', mid=mid, data=dict(data, total='54.61'))
        self.assertEqual(wrong['claim']['checks']['total'], 'fail')
        self.assertFalse(wrong['token'])
        with self.assertRaises(Problem):
            self.api('/claim-publish', mid=mid, token=old, confirmed=True)
        draft = self.api('/claim-check', mid=mid, data=data)
        token = draft['token']
        self.assertTrue(token)
        for key, confirmed in [(token, False), ('invalid', True)]:
            with self.assertRaises(Problem):
                self.api('/claim-publish', mid=mid, token=key, confirmed=confirmed)
        self.assertEqual(self.api('/outputs')['total'], 0)
        r = self.api('/claim-publish', mid=mid, token=token, confirmed=True)['report']
        self.assertFalse(r['needsReview'])
        item, = r['filesMade']
        self.assertEqual(json.loads(item['inv_ids']), [1])
        self.assertEqual(json.loads(item['support']), [2, 3])
        name, data = self.api('/download', id=item['id'])
        self.assertEqual(name, item['name'])
        self.assert_package_order(data)
        with self.assertRaises(Problem):
            self.api('/claim-publish', mid=mid, token=token, confirmed=True)
        self.assertTrue(self.import_mail()['repeated'])
        self.restart()
        prior = self.import_mail()
        self.assertTrue(prior['prior'])
        self.assertFalse(prior['needsReview'])
        self.assertEqual(prior['filesMade'], [item])
        self.assertEqual(list(self.trial.out.glob('*.pdf')), [self.trial.out / name])
        d = self.api('/dashboard')
        self.assertEqual((d['mail'], d['files'], d['pages']), (1, 1, 4))
        self.assertEqual(d['claims'], dict(requests=1, pending=0, mismatches=0, payroll=0))
        actions = self.trial.db.execute('SELECT action FROM claim_audit WHERE mid=?', (mid,))
        self.assertCountEqual([a[0] for a in actions], ['analysis'] + ['manual-check'] * 3 + ['manual-archive'])

    def assert_package_order(self, data):
        # Match rasterized pages to their originals instead of relying on ledger order alone.
        msg = BytesParser(policy=policy.default).parsebytes(self.raw)
        attachment, = msg.iter_attachments()
        with pdfium.PdfDocument(attachment.get_payload(decode=True)) as src, pdfium.PdfDocument(data) as pdf:
            self.assertEqual(len(pdf), 4)
            originals = [render(src, i, width=450) for i in range(3)]
            for i in range(3):
                page = render(pdf, i, width=450)
                scores = [sum(ImageStat.Stat(ImageChops.difference(page, image)).mean)
                          for image in originals]
                self.assertEqual(scores.index(min(scores)), i)
        email = PdfReader(io.BytesIO(data), strict=True).pages[-1].extract_text()
        self.assertIn('SOURCE EMAIL', email)
        self.assertIn(str(msg['Message-ID']), email)
        self.assertIn('Fictional training copy. No payment is authorized.', email)

    def test_ignore_client_verdicts_and_reject_unverified_evidence(self):
        r = self.import_mail(auto=False)
        mid = r['mid']
        data = dict(deepcopy(r['claim']), form=1)
        receipts = data['receipts']
        good = deepcopy(receipts)
        receipts[0]['amount'], receipts[1]['amount'] = receipts[1]['amount'], receipts[0]['amount']
        result = self.api('/claim-check', mid=mid, data=data)
        self.assertEqual(result['claim']['checks'], dict(included='pass', amounts='fail', total='pass'))
        self.assertFalse(result['token'])
        for invalid in (1, 999, True):
            with self.assertRaises(Problem):
                self.api('/claim-check', mid=mid,
                         data=dict(data, receipts=[dict(good[0], page=invalid), good[1]]))
        omitted = self.api('/claim-check', mid=mid,
                           data=dict(data, receipts=[good[0], dict(good[1], page=2)]))
        self.assertFalse(omitted['token'])  # third page has no assignment
        self.api('/roster-add', names=['Lindenvale, Ellis'])
        corrected = dict(data, receipts=good, payee='Ellis Lindenvale')
        matched = self.api('/claim-check', mid=mid, data=corrected)
        self.assertTrue(matched['report']['payrollHold'])
        self.assertFalse(matched['token'])
        self.assertEqual(self.api('/outputs')['total'], 0)

    def test_roster_change_revokes_draft_until_release_and_new_check(self):
        r = self.import_mail(auto=False)
        mid = r['mid']
        token = self.api('/claim-check', mid=mid, data=dict(r['claim'], form=1))['token']
        self.assertTrue(token)
        self.api('/roster-add', names=[self.NAME])
        with self.assertRaises(Problem):
            self.api('/claim-publish', mid=mid, token=token, confirmed=True)
        self.assertEqual(self.api('/outputs')['total'], 0)
        self.api('/release-hold', mid=mid, confirmed=True, reference='REF-456')
        with self.assertRaises(Problem):
            self.api('/claim-publish', mid=mid, token=token, confirmed=True)
        token = self.api('/claim-check', mid=mid, data=dict(r['claim'], form=1))['token']
        r = self.api('/claim-publish', mid=mid, token=token, confirmed=True)['report']
        self.assertEqual(len(r['filesMade']), 1)

    def test_correcting_a_known_mismatch_requires_updated_evidence(self):
        r = self.api('/sample', index=25, auto=True, ocr=False)
        claim = r['claim']
        self.assertEqual(claim['checks']['total'], 'fail')
        data = dict(claim, form=1, total=claim['formSum'])
        with self.assertRaises(Problem):
            self.api('/claim-check', mid=r['mid'], data=data)
        self.assertEqual(self.api('/dashboard')['claims']['mismatches'], 1)
        self.assertEqual(self.api('/outputs')['total'], 0)

    def test_draft_cannot_change_shared_counters_or_revive_earlier_confirmation(self):
        r = self.import_mail(auto=False)
        data = dict(r['claim'], form=1)
        checked = self.api('/claim-check', mid=r['mid'], data=data)
        self.api('/claim-check', mid=r['mid'], data=dict(data, total='1.00'))
        self.assertEqual(self.api('/dashboard')['claims']['mismatches'], 0)
        self.api('/claim-check', mid=r['mid'], data=data)
        with self.assertRaises(Problem):
            self.api('/claim-publish', mid=r['mid'], token=checked['token'], confirmed=True)

    def test_duplicate_claim_link_survives_reopen_without_new_pdf(self):
        self.import_mail()
        self.raw = self.raw.replace(b'claim-sample-22@', b'resent-claim-22@')
        copy = self.import_mail()
        self.assertTrue(copy['claimLinked'])
        self.restart()
        reopened = self.api('/reopen', mid=self.import_mail()['mid'], ocr=False)
        self.assertTrue(reopened['claimLinked'])
        self.assertFalse(reopened['needsReview'])
        self.assertEqual(self.api('/outputs')['total'], 1)
        self.assertEqual(self.api('/dashboard')['claims']['pending'], 0)

    def test_retroactive_hold_blocks_existing_downloads_and_preview(self):
        filed = self.import_mail()
        item, = filed['filesMade']
        self.api('/roster-add', names=[self.NAME])
        self.assertEqual(self.api('/outputs')['items'][0]['review'], 'PAYROLL')
        for path in ('/download', '/pdf-page'):
            with self.assertRaises(Problem):
                self.api(path, id=item['id'], page=1)
        self.assertTrue((self.trial.out / item['name']).is_file())


if __name__ == '__main__':
    unittest.main()
