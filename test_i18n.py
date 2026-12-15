"""中英文界面测试 / Tests for the Chinese and English interface."""
import ast
import json
import os
from pathlib import Path
import re
import tempfile
import unittest

import i18n

HERE = Path(__file__).resolve().parent
CJK = re.compile('[一-鿿]')
MODULES = ['analyze.py', 'app.py', 'documents.py', 'graph_reader.py', 'ledger.py', 'store.py', 'worker.py', 'review.py']
# Calls whose text arguments reach the operator.
MESSAGE_CALLS = {'append', 'Problem', 'ValueError', 'OSError', 'GraphError', '_Skip', 'SignInNeeded', 'auto_end', 'log', 'progress',
                 '_record', 'say', '_html', 'tr'}


def sample_text(node):
    """Build an example message from a literal or f-string; None if the text is computed."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        return ''.join(v.value if isinstance(v, ast.Constant) else '7' for v in node.values).strip()
    if isinstance(node, ast.IfExp):
        return sample_text(node.body)
    return None


def operator_messages():
    found = []
    for name in MODULES:
        tree = ast.parse((HERE / name).read_text('utf-8'))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            func = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, 'id', '')
            if func not in MESSAGE_CALLS:
                continue
            for arg in node.args:
                parts = [arg.body, arg.orelse] if isinstance(arg, ast.IfExp) else [arg]
                for part in parts:
                    text = sample_text(part)
                    if text and CJK.search(text):
                        found.append((name, node.lineno, text))
    return found


class Catalog(unittest.TestCase):
    def test_every_operator_message_has_english(self):
        messages = operator_messages()
        self.assertGreater(len(messages), 120)
        missing = [m for m in messages if CJK.search(i18n.tr(m[2], 'en'))]
        self.assertEqual(missing, [])

    def test_composed_messages(self):
        cases = {
            '报价 Q-613 待人工分配（无明确对应票号、出现排除或否定条件）':
                'Quote Q-613 needs manual assignment (no clear matching invoice number, exclusion or negative condition found)',
            '工单 Batch.pdf 第4页 待人工分配（供应商不一致）':
                'Service order Batch.pdf p.4 needs manual assignment (vendor mismatch)',
            '报价 Q-613（发票引用、原信说明）': 'Quote Q-613 (referenced by invoice, stated in the email)',
            'Batch.pdf 第3页：无法识别文种或续页归属':
                'Batch.pdf p.3: Could not identify the document type or which document this page continues',
            '未可靠识别开票日期': 'Could not reliably identify the invoice date',
            '同组页面的币种有冲突': 'Conflicting currency across pages in the group',
            '供应商来自页首单位名称': 'Vendor from company name at top of page',
            'INVOICE、QUOTE · 2 张发票候选': 'INVOICE, QUOTE · 2 invoice candidate(s)',
            '第 3 封已跳过。原信已移走或不可读取，需人工核对。':
                'Email 3 skipped. The original email was moved or cannot be read; manual check needed.',
        }
        for zh, en in cases.items():
            self.assertEqual(i18n.tr(zh, 'en'), en)
            self.assertEqual(i18n.tr(zh, 'zh'), zh)

    def test_business_data_is_not_translated(self):
        data = {'headers': {'Subject': '发票付款进度', 'From': 'Bay <ap@bay.invalid>'},
                'body': '请问贵方什么时候可以支付单据 BA-307 的款项？', 'files': ['发票.pdf'],
                'invoices': [{'number': 'NM-1048', 'vendor': '北线机电', 'warnings': ['开票日期无效'],
                              'result': '已关联现有文件 · a.pdf'}],
                'warnings': ['可能涉及收款资料变更，请通过独立渠道核实']}
        out = i18n.localize(data, 'en')
        self.assertEqual(out['headers'], data['headers'])
        self.assertEqual(out['body'], data['body'])
        self.assertEqual(out['files'], data['files'])
        self.assertEqual(out['invoices'][0]['vendor'], '北线机电')
        self.assertEqual(out['invoices'][0]['warnings'], ['Invalid invoice date'])
        self.assertTrue(out['invoices'][0]['linked'])
        self.assertEqual(i18n.localize(data, 'zh')['warnings'], data['warnings'])
        self.assertTrue(i18n.localize(data, 'zh')['invoices'][0]['linked'])
        self.assertEqual(data['warnings'], ['可能涉及收款资料变更，请通过独立渠道核实'])

    def test_language_choice(self):
        self.assertEqual(i18n.pick('zh_CN.UTF-8'), 'zh')
        self.assertEqual(i18n.pick('en-CA'), 'en')
        self.assertEqual(i18n.pick('fr_CA'), '')
        old = os.environ.get('AP_LANG')
        try:
            os.environ['AP_LANG'] = 'en'
            self.assertEqual(i18n.system_lang(), 'en')
            os.environ['AP_LANG'] = 'zh'
            self.assertEqual(i18n.system_lang(), 'zh')
        finally:
            os.environ.pop('AP_LANG', None) if old is None else os.environ.__setitem__('AP_LANG', old)

    def test_english_is_the_default_everywhere(self):
        old = {k: os.environ.get(k) for k in ('AP_LANG', 'LANG', 'LC_ALL')}
        try:
            os.environ.pop('AP_LANG', None)
            os.environ['LANG'] = os.environ['LC_ALL'] = 'zh_CN.UTF-8'
            self.assertEqual(i18n.system_lang(), 'en')
        finally:
            for k, v in old.items():
                os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        ui = (HERE / 'ui.html').read_text(encoding='utf8')
        pilot = (HERE / 'pilot' / 'unlock.js').read_text(encoding='utf8')
        self.assertIn("let lang='en';", ui)
        self.assertIn("let zh=false", pilot)
        for code in (ui, pilot):
            self.assertNotIn('ap-lang', code)
            self.assertNotIn('navigator.language', code)
        self.assertIn("or 'en'", (HERE / 'app.py').read_text(encoding='utf8'))


class Samples(unittest.TestCase):
    """Run the fictional emails and check every message shown in English has no Chinese left."""

    def test_samples_in_english(self):
        from app import examples
        from store import Trial
        with tempfile.TemporaryDirectory() as tmp:
            t = Trial(Path(tmp) / 'out', Path(tmp) / 'state')
            try:
                reports = [t.import_mail(p.read_bytes(), 'example', False, True) for p in examples()]
                history = t.history()
            finally:
                t.close()
        self.assertEqual(len(reports), 20)
        self.assertEqual(sum(len(r['filesMade']) for r in reports), 8)
        self.assertEqual(sum(f['pages'] for r in reports for f in r['filesMade']), 21)
        self.assertEqual([n for n,r in enumerate(reports, 1) if r['needsReview']],
                         [3, 12, 13, 14, 15, 17, 19])
        shown = []
        for r in i18n.localize({'reports': reports}, 'en')['reports']:
            shown += r['warnings'] + r['errors'] + r['notes']
            for inv in r['invoices']:
                shown += inv['warnings'] + inv['evidence'] + [inv.get('result') or '']
        events = i18n.localize(history, 'en')['events']
        shown += [e['action'] for e in events] + [e['info'] for e in events]
        self.assertTrue(shown)
        self.assertEqual([s for s in shown if CJK.search(s)], [])


class Interface(unittest.TestCase):
    """The web page carries the same keys in both languages."""

    def test_ui_catalog(self):
        page = (HERE / 'ui.html').read_text('utf-8')
        script = page.split('<script>')[1]
        for lang in ('zh', 'en'):
            self.assertIn(lang + ':{title:', script)
        zh = script.split('\nzh:{', 1)[1].split('\nen:{', 1)[0]
        en = script.split('\nen:{', 1)[1].split('}}};', 1)[0]
        keys = lambda block: set(re.findall(r"(?:^|[{,]\s*)([A-Za-z]+):", block))
        self.assertEqual(keys(zh), keys(en))
        for block in (zh, en):
            names = re.findall(r"(?:^|[{,]\s*)([A-Za-z]+):", block)
            self.assertEqual(len(names), len(set(names)), 'duplicate translation key')
        used = set(re.findall(r"data-i18n(?:-ph|-aria)?=\"(\w+)\"", page)) | set(re.findall(r"\bt\('(\w+)'", script))
        self.assertEqual(used - keys(en), set())
        self.assertIn("'X-Lang':lang", script)
        chinese_in_en = [x for x in re.findall(r"'([^']*)'", en) if CJK.search(x)]
        self.assertEqual(chinese_in_en, ['中文'])  # only the language switch button


if __name__ == '__main__':
    unittest.main()
