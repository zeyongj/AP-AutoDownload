"""Only synthetic attachments with known, supplied opening passwords."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

import msoffcrypto
from pypdf import PdfWriter
from pypdf.constants import UserAccessPermissions

from documents import make_review_copy
from pilot.bridge import parse_eml
from pilot.protected import PasswordRequired, open_pdf
from store import Problem, Trial, check_passwords
from test_documents import attach, message
from test_global_express import checked, correspondence
from test_rich_documents import word, sheet, _workbook
import test_team_http


def locked_package(plain, password):
    # Include the package namespace and enough padding for a full Office stream.
    package = BytesIO()
    with ZipFile(BytesIO(plain)) as source, ZipFile(package, 'w') as target:
        for name in source.namelist():
            data = source.read(name)
            if name == '[Content_Types].xml':
                data = data.replace(b'<Types>', b'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">')
                data += b' ' * 5000
            target.writestr(name, data)
    encrypted = BytesIO()
    msoffcrypto.OfficeFile(BytesIO(package.getvalue())).encrypt(password, encrypted)
    return encrypted.getvalue()


def locked_pdf(password, restricted=False, embedded=False):
    writer = PdfWriter()
    writer.add_blank_page(612, 792)
    if embedded:
        writer.add_attachment('support.txt', b'Fictional supporting document')
    options = dict(permissions_flag=UserAccessPermissions.PRINT) if restricted else {}
    writer.encrypt(password, owner_password='fixture-owner', algorithm='AES-256', **options)
    stream = BytesIO()
    writer.write(stream)
    return stream.getvalue()


def envelope(*items):
    mail = message('See enclosed test documentation.', subject='Invoice SYN-190')
    for name, data in items:
        attach(mail, data, name, 'application/pdf' if name.endswith('.pdf') else 'application/octet-stream')
    return mail.as_bytes()


def key(blob):
    return sha256(blob).hexdigest()


class ProtectedCopies(unittest.TestCase):
    def test_each_document_must_open_before_any_copy_is_returned(self):
        doc = locked_package(word('SYN-190'), 'fixture-word')
        book = locked_package(_workbook(sheet('Materials'), sheet('Labour')), 'fixture-workbook')
        pdf = locked_pdf('fixture-pdf')
        raw = envelope(('invoice.docx', doc), ('backup.xlsx', book), ('other.pdf', pdf))
        self.assertIn('password', parse_eml(raw)['flags'])
        secrets = {}
        for data, value in [(doc,'fixture-word'), (book,'fixture-workbook'), (pdf,'fixture-pdf')]:
            with self.assertRaises(PasswordRequired) as prompt:
                parse_eml(raw, global_copy=True, passwords=secrets)
            self.assertEqual((prompt.exception.sha,prompt.exception.wrong), (key(data), False))
            with self.assertRaises(PasswordRequired) as rejected:
                parse_eml(raw, global_copy=True, passwords={**secrets, key(data):'incorrect'})
            self.assertTrue(rejected.exception.wrong)
            self.assertNotIn('incorrect', str(rejected.exception))
            secrets[key(data)] = value
        with TemporaryDirectory() as tmp:
            result, count, _ = make_review_copy(raw, Path(tmp), passwords=secrets)
            self.assertEqual(len(checked(result).pages), count)
            self.assertGreaterEqual(count, 5)
            for secret in secrets.values():
                self.assertNotIn(secret.encode(), result)

    def test_export_restriction_and_invalid_password_maps(self):
        for options in ({'restricted': True}, {'embedded': True}):
            restricted = locked_pdf('fixture-open', **options)
            with self.assertRaisesRegex(ValueError, 'restricted'):
                open_pdf(restricted,'report.pdf',{key(restricted):'fixture-open'})
        for entry in [[], {'unbound':'x'}, {'f'*64:''}, {'0'*64:1}, {'a'*64:'b'*256}]:
            with self.assertRaises(Problem):
                check_passwords(entry)

    def test_private_team_single_batch_skip_and_audit(self):
        web = test_team_http.TeamHTTPTests()
        self.addCleanup(web.doCleanups)
        web.setUp()
        secret = 'synthetic-190-test-value'
        data = locked_pdf(secret)
        mid = web.api('/import',payload=envelope(('backup.pdf',data)))['mid']
        other = web.api('/import',payload=correspondence())['mid']
        before = web.api('/queue')['items']
        batch = dict(mids=[mid,other],prompt=True)
        req = web.api('/express-copy',payload=batch,status=409)
        self.assertEqual(req['challenges'], [dict(mid=mid,name='backup.pdf',sha=key(data),wrong=False)])
        audit = lambda: web.api('/audit','lead',{'action':'express-copy'})['items']
        self.assertEqual(audit(),[])
        headers, bundle = web.request('/express-copy',payload=dict(batch,skip=[mid]))
        self.assertEqual(headers['X-Copies-Skipped'],'1')
        with ZipFile(BytesIO(bundle)) as z:
            self.assertEqual(len(z.namelist()),2)
            self.assertIn(mid[:12],z.read('skips.txt').decode())
        secrets = {key(data):secret}
        _, single = web.request('/express-copy',payload=dict(mid=mid,passwords=secrets))
        self.assertEqual(len(checked(single).pages),2)
        headers, bundle = web.request('/express-copy',payload=dict(batch,passwords={mid:secrets}))
        self.assertEqual(headers['X-Copies-Ready'],'2')
        self.assertEqual(len(audit()),5)
        self.assertNotIn(secret,json.dumps(audit()))
        self.assertEqual(before,web.api('/queue')['items'])
        self.assertEqual(web.api('/dashboard')['files'],0)

    def test_local_reopens_original_without_persisted_credentials(self):
        secret = 'synthetic-190-never-store'
        doc = locked_package(word('SYN-190'),secret)
        raw = envelope(('invoice.docx',doc))
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            trial = Trial(root/'out',root/'db')
            try:
                row = trial.import_mail(raw,ocr=False,express=True)
                self.assertTrue(row['needsReview'])
                trial.review_copy(row['mid'],passwords={key(doc):secret})
                with self.assertRaises(Problem):
                    trial.review_copy(row['mid'])
                self.assertEqual((trial.path(row['mid'])/'mail.eml').read_bytes(),raw)
                self.assertEqual(trial.dashboard()['files'],0)
                for file in root.rglob('*'):
                    if file.is_file():
                        self.assertNotIn(secret.encode(), file.read_bytes())
            finally:
                trial.close()


if __name__ == '__main__':
    unittest.main()
