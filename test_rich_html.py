"""Offline synthetic rich-email fixtures shared by the print adapters."""
import base64
import unittest
from unittest.mock import patch

from pilot.rich_html import parse_html, wants_html
from pilot.rich_layout import Layout, letter_layout, plain


class RichHTML(unittest.TestCase):
    def test_invoice_table_preserves_currency_and_outlook_styles(self):
        source = """<html><head><style><!--
            p.MsoNormal { font-size:12pt; margin:0 }
            table.invoice th {background-color:rgb(4, 55, 99);color:#fff}
            .amount {text-align:right;font-weight:700;color:navy}
            --></style></head><body><p class=MsoNormal>Fees <b>this month</b> only</p>
            <table class=invoice border=1>
            <thead><tr><th width='70%'>Description<th>Amount</thead>
            <tr><td>水费 &amp; service<td class=amount style='color: #034'>CAD 1,002.30
            <tr><td colspan='2'><i>Credit</i> (55.00)</td></tr></table></body></html>"""
        self.assertTrue(wants_html(source))
        self.assertFalse(wants_html('<p>Plain letter</p>'))
        p, table = parse_html(source,{})
        self.assertEqual(plain(p),'Fees this month only')
        self.assertEqual(p['runs'][0]['size'],12)
        self.assertTrue(p['runs'][1]['bold'])
        self.assertEqual(table['header'],1)
        self.assertGreater(table['widths'][0],table['widths'][1])
        head, expense, credit = table['rows']
        self.assertEqual(head[0]['bg'],'#043763')
        self.assertEqual(head[0]['runs'][0]['color'],'#ffffff')
        self.assertEqual(expense[1]['align'],'right')
        self.assertEqual(expense[1]['runs'],[dict(bold=True,color='#003344',text='CAD 1,002.30')])
        self.assertTrue(credit[0]['runs'][0]['italic'])
        self.assertEqual(credit[0]['span'],2)
        data = Layout().render([p,table])
        self.assertIn('水费 & service CAD 1,002.30', data['pages'][0]['text'])

    def test_only_local_mime_images_and_safe_static_link_labels_reach_pdf(self):
        source = """<style>@import url(https://example.invalid); p{color:red}</style>
            <script>somethingPrivate()</script>
            <iframe src='https://example.invalid'>iframe text</iframe>
            <div hidden>private</div><span style='display:none'>private</span>
            <a href='file:///private' onclick='somethingPrivate()'>See original</a>
            <img alt=Banner width=40 src='cid:LOCAL'>
            <img src='https://example.invalid/tracker' alt='Logo'>
            <img alt='Missing' src='cid:missing'>"""
        png = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jRZkAAAAASUVORK5CYII=')
        with patch('socket.socket') as net:
            blocks = parse_html(source,{'local':png})
            letter = letter_layout(blocks,{'Subject':'Bill'})
            net.assert_not_called()
        self.assertEqual(letter['cids'],['local'])
        self.assertEqual(blocks[1]['width'],30)
        self.assertEqual(len(letter['images']),1)
        self.assertTrue(blocks[0]['runs'][0]['underline'])
        self.assertIn('[Logo] [Missing]', letter['pages'][0]['text'])
        for term in ('private','somethingPrivate','https://','file:', 'iframe text'):
            self.assertNotIn(term,str(letter))

    def test_nested_layout_unwraps_without_dropping_rows(self):
        parts = parse_html("""<table border=0><tr><td>Start
            <table><tr><td rowspan=2>INV-200</td><td>Labor</td><td>100.00</td></tr>
            <tr><td>Tax</td><td>5.00</td></tr></table>End</td></tr></table>""",{})
        self.assertEqual([b['type'] for b in parts],['p','table','p'])
        page = Layout().render(parts)['pages'][0]
        self.assertEqual(page['text'],'Start\nINV-200 Labor 100.00\nTax 5.00\nEnd')

    def test_quoted_notice_list_and_explicit_page_break(self):
        parts = parse_html("""<ol start=3><li>Labor<li>Tax</ol><blockquote>Prior<br>message</blockquote>
              <p style='page-break-before:always'>Final</p>""",{})
        self.assertGreater(parts[2]['indent'],0)
        first, last = Layout().render(parts)['pages']
        self.assertEqual(first['text'],'3. Labor\n4. Tax\nPrior\nmessage')
        self.assertEqual(last['text'],'Final')

    def test_long_table_keeps_all_values_once_with_repeated_header(self):
        body = ''.join('<tr><td>Item %d</td><td>%d.75</td></tr>' % (i,i) for i in range(100))
        source = '<table><tr><th>Item</th><th>Cost</th></tr>'+body+'</table>'
        pages = Layout().render(parse_html(source,{}))['pages']
        self.assertGreater(len(pages),2)
        for page in pages:
            self.assertTrue(any(op[0]=='text' and op[4]=='Cost' for op in page['ops']))
        self.assertEqual(sum(len(p['text'].splitlines()) for p in pages),101)
        self.assertTrue(pages[-1]['text'].endswith('Item 99 99.75'))

    def test_limits_and_unrepresentable_financial_content_fail_closed(self):
        for html in ('<div>'*80,'<img src="cid:x">'*81,
                     '<table><tr><td colspan=9999999>fee</td></tr></table>',
                     '<table><tr><td rowspan=4>fee</td></tr></table>',
                     '<p>Old total <s>452.00</s></p>',
                     '<span style="text-decoration:line-through">$100</span>',
                     '<input value="321.00">','<svg><text>Amount</text></svg>'):
            with self.subTest(html=html[:40]), self.assertRaisesRegex(ValueError,'^(unsupported|limit)$'):
                parse_html(html,{'x':b'png'})
