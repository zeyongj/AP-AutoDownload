"""Checks on the published documents and on the repository as a whole."""
import re, subprocess, unittest
from pathlib import Path

from pypdf import PdfReader

import app

ROOT = Path(__file__).resolve().parent
PDFS = ['AP-AutoDownload_Documentation_EN.pdf', 'AP-AutoDownload_Documentation_ZH.pdf',
        'AP-AutoDownload_User-Manual_EN.pdf', 'AP-AutoDownload_User-Manual_ZH.pdf',
        'AP-AutoDownload_Report_for_Management.pdf',
        'AP-AutoDownload_Report_for_Management_ZH.pdf']
EMAIL = re.compile(r'(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]+@([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+)')
SAFE = ('example.com', 'example.org', 'example.net', 'users.noreply.github.com', 'anthropic.com')
SAFE_TLDS = ('.example', '.invalid', '.test', '.localhost')
TEXT = {'.py', '.md', '.html', '.txt', '.yml', '.yaml', '.bat', '.command', '.m', '.eml', '.json', '.js', '.mjs', '.css', '.sql', ''}


def pdf_text(name):
    return '\n'.join(page.extract_text() or '' for page in PdfReader(ROOT / 'docs' / name).pages)


def repo_files():
    try:
        out = subprocess.run(['git', 'ls-files', '-z'], cwd=ROOT, capture_output=True, check=True).stdout
        names = [n for n in out.decode('utf-8').split('\0') if n]
    except (OSError, subprocess.CalledProcessError):
        names = [str(p.relative_to(ROOT)) for p in ROOT.rglob('*') if p.is_file() and '.git' not in p.parts]
    return [ROOT / n for n in names if (ROOT / n).is_file()]


def unsafe_addresses(text):
    bad = []
    for m in EMAIL.finditer(text):
        domain = m.group(1).lower().rstrip('.')
        if not (domain in SAFE or domain.endswith(tuple('.' + d for d in SAFE)) or domain.endswith(SAFE_TLDS)):
            bad.append(m.group(0))
    return bad


class Docs(unittest.TestCase):
    def test_pdfs_exist_and_show_current_version(self):
        for name in PDFS:
            with self.subTest(pdf=name):
                self.assertIn(app.VERSION, pdf_text(name), 'run: python docs/build_pdfs.py')

    def test_management_reports(self):
        english = 'AP-AutoDownload_Report_for_Management.pdf'
        chinese = 'AP-AutoDownload_Report_for_Management_ZH.pdf'
        self.assertIn('管理层报告', pdf_text(chinese))
        for readme, first, second in [('README.md', english, chinese),
                                      ('README.zh-CN.md', chinese, english)]:
            with self.subTest(readme=readme):
                lines = (ROOT / readme).read_text(encoding='utf-8').splitlines()
                rows = [row for row in lines if f'/docs/{first})' in row]
                self.assertEqual(len(rows), 1)
                links = re.findall(r'/docs/([^)]+\.pdf)\)', rows[0])
                self.assertEqual(links, [first, second])

    def test_language_switch_in_english_manual(self):
        self.assertIn('中文', pdf_text('AP-AutoDownload_User-Manual_EN.pdf'))

    def test_pdfs_have_no_real_email_addresses(self):
        for name in PDFS:
            with self.subTest(pdf=name):
                self.assertEqual(unsafe_addresses(pdf_text(name)), [])

    def test_repository_has_no_real_email_addresses(self):
        for path in repo_files():
            if path.suffix.lower() not in TEXT:
                continue
            with self.subTest(file=path.name):
                self.assertEqual(unsafe_addresses(path.read_text(encoding='utf-8', errors='ignore')), [])

    def test_demo_matches_current_version(self):
        page = (ROOT / 'docs' / 'demo' / 'index.html').read_text(encoding='utf-8')
        self.assertIn(f'"version": "{app.VERSION}"', page, 'run: python docs/build_demo.py')
        self.assertIn("let lang='en';", page)
        self.assertNotIn('ap-lang', page)
        self.assertIn('window.fetch=', page)
        self.assertNotIn('/tmp', page)
        self.assertIn('AP-AutoDownload/test', page)
        self.assertIn('connect-src \'none\'', page)
        self.assertIn('case \'pdf-page\'', page)
        self.assertIn('"sampleCount": 26', page)
        self.assertIn('"files": 10, "pages": 29', page)
        self.assertIn('"demo": true', page)
        self.assertIn('"requests": 6, "pending": 4, "mismatches": 3, "payroll": 1', page)
        self.assertNotIn('/Users/', page)

    def test_pilot_version_and_default_language(self):
        folder = ROOT / 'pilot'
        template = (folder / 'index.html').read_text('utf-8')
        self.assertIn('<html lang="en">', template)
        self.assertIn('v' + app.VERSION, template)
        self.assertIn('v' + app.VERSION, (folder / 'ledger.js').read_text('utf-8'))

    def test_supervisor_is_english_and_read_only(self):
        html = (ROOT / 'supervisor/index.html').read_text('utf-8')
        self.assertIn('<html lang="en">', html)
        self.assertIn('v' + app.VERSION, html)
        self.assertIn('accept=".supervisor"', html)
        self.assertNotIn('accept=".eml"', html)
        self.assertIn('connect-src __ENDPOINT__', html)
        for file in repo_files():
            self.assertNotIn(file.suffix, ('.supervisor', '.scanner'))

    def test_launchers_and_instructions(self):
        expected = {'Start-Auto-Download.bat', 'Start-Auto-Download.command'}
        found = {p.name for p in ROOT.iterdir() if p.suffix in {'.command', '.bat'}}
        self.assertEqual(found, expected)
        for path in ('README.md', 'README.zh-CN.md', 'docs/src/manual.en.md', 'docs/src/manual.zh-CN.md'):
            content = (ROOT / path).read_text('utf-8')
            for launcher in expected:
                self.assertIn(launcher, content, path)

    def test_sources_exist_for_every_pdf(self):
        build = (ROOT / 'docs' / 'build_pdfs.py').read_text(encoding='utf-8')
        for name in PDFS:
            self.assertIn(name, build)


if __name__ == '__main__':
    unittest.main()
