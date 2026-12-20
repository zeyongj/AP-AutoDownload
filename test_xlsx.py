"""Exercise the common Office ZIP reader, spreadsheet parser and pagination."""
from io import BytesIO
import unittest
from zipfile import ZipFile, ZIP_DEFLATED

from PIL import Image

from pilot.office import convert

_NS = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
_REL = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
_TYPE = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml'


def _workbook(*sheets, props='', state='', extras=None):
    """Build a fictional XLSX with reversed paths to distinguish tab order."""
    entries, links, parts = [], [], {}
    for i, body in enumerate(sheets, 1):
        path = f'worksheets/sheet{1+len(sheets)-i}.xml'
        attrs = state if i == 1 else ''
        entries.append(f'<sheet name="Test {i}" sheetId="{i}" r:id="s{i}" {attrs}/>')
        links.append(f'<Relationship Id="s{i}" Target="{path}" Type="{_REL}/worksheet"/>')
        parts['xl/'+path] = f'<worksheet xmlns="{_NS}" xmlns:r="{_REL}">{body}</worksheet>'
    parts.update({
        '[Content_Types].xml': f'<Types><Override PartName="/xl/workbook.xml" ContentType="{_TYPE}"/></Types>',
        '_rels/.rels': f'<Relationships><Relationship Id="root" Type="{_REL}/officeDocument" '
                       'Target="xl/workbook.xml"/></Relationships>',
        'xl/workbook.xml': f'<workbook xmlns="{_NS}" xmlns:r="{_REL}">{props}'
                           f'<sheets>{"".join(entries)}</sheets></workbook>',
        'xl/_rels/workbook.xml.rels': f'<Relationships>{"".join(links)}</Relationships>',
    })
    parts.update(extras or {})
    output = BytesIO()
    with ZipFile(output, 'w', ZIP_DEFLATED) as z:
        for name, data in parts.items():
            z.writestr(name, data)
    return output.getvalue()


def _sheet(cells):
    return '<sheetData><row>'+cells+'</row></sheetData>'


def _pages(*args, **kwargs):
    return convert(_workbook(*args, **kwargs), 'xlsx')['pages']


class SpreadsheetTests(unittest.TestCase):
    value = '<c><v>99</v></c>'

    def test_merged_styled_shared_and_inline_text_across_tabs(self):
        first = """
          <cols><col min="1" max="1" width="36"/></cols>
          <sheetData>
            <row r="3"><c r="A3" t="s" s="1"><v>0</v></c></row>
            <row r="4"><c r="A4" t="inlineStr"><is><t>材料</t></is></c><c r="B4"><v>2</v></c></row>
            <row r="5"><c r="B5"><v>3</v></c></row>
          </sheetData>
          <mergeCells><mergeCell ref="A3:B3"/><mergeCell ref="A4:A5"/></mergeCells>
        """
        extras = {
            'xl/sharedStrings.xml': '<sst><si><r><t>Service </t></r><r><rPr><i/></rPr>'
                                    '<t>order</t></r><rPh><t>phonetic only</t></rPh></si></sst>',
            'xl/styles.xml': '<styleSheet><fonts><font/><font><b/><color rgb="FFFFFFFF"/></font></fonts>'
                             '<fills><fill/><fill><patternFill><fgColor rgb="FF224466"/></patternFill></fill></fills>'
                             '<cellXfs><xf/><xf fontId="1" fillId="1"><alignment horizontal="center"/>'
                             '</xf></cellXfs></styleSheet>',
        }
        pages = _pages(first, _sheet(self.value), extras=extras)
        self.assertEqual([p['text'] for p in pages],
                         ['Worksheet 1 · Test 1\nService order\n材料 2\n3', 'Worksheet 2 · Test 2\n99'])
        ops = pages[0]['ops']
        self.assertTrue(any(op[0]=='box' and op[5]=='#224466' for op in ops))
        self.assertTrue(any(op[0]=='text' and op[4]=='order' and op[-1]==(1|2|8) for op in ops))

    def test_saved_formula_money_percent_date_padding_and_epoch(self):
        styles = """
          <styleSheet><numFmts>
            <numFmt numFmtId="164" formatCode="[$$-409]#,##0.00;[Red]($#,##0.00)"/>
            <numFmt numFmtId="165" formatCode="yyyy-mm-dd"/>
            <numFmt numFmtId="166" formatCode="00000"/>
          </numFmts><cellXfs><xf/><xf numFmtId="164"/><xf numFmtId="165"/>
            <xf numFmtId="10"/><xf numFmtId="166"/><xf numFmtId="22"/></cellXfs></styleSheet>
        """
        extras = {'xl/styles.xml':styles}
        sheet = _sheet('<c s="1"><f>SUM(1,2)</f><v>-1234.50</v></c>'
                       '<c s="2"><v>45678</v></c><c s="3"><v>0.055</v></c>'
                       '<c s="4"><v>15</v></c><c s="5"><v>45678.25</v></c>')
        text = _pages(sheet, extras=extras)[0]['text']
        self.assertIn('not recalculated',text)
        self.assertIn('($1,234.50) 2025-01-21 5.50% 00015 1/21/25 6:00',text)
        date = _pages(_sheet('<c s="2"><v>0</v></c>'), props='<workbookPr date1904="1"/>',extras=extras)
        self.assertIn('1904-01-01',date[0]['text'])
        with self.assertRaisesRegex(ValueError,'office'):
            _pages(_sheet('<c s="2"><v>60</v></c>'),extras=extras)

    def test_pagination_repeats_header_without_duplicate_rows_or_missing_amounts(self):
        header = '<row><c t="str"><v>Description</v></c><c t="str"><v>Amount</v></c></row>'
        rows = ''.join(f'<row><c t="str"><v>Item {i}</v></c><c><v>{i}.17</v></c></row>' for i in range(130))
        pages = _pages('<sheetData>'+header+rows+'</sheetData>')
        self.assertGreater(len(pages), 3)
        self.assertTrue(all(any(op[0]=='text' and op[4]=='Amount' for op in p['ops']) for p in pages))
        body = '\n'.join(p['text'] for p in pages)
        self.assertEqual(body.count('Description'),1)
        self.assertEqual(body.splitlines()[2:], [f'Item {i} {i}.17' for i in range(130)])

    def test_static_artwork_and_rejection_of_missing_image(self):
        image = BytesIO()
        Image.new('RGB',(120,62),'navy').save(image,format='PNG')
        body = _sheet(self.value)+'<drawing r:id="d"/>'
        parts = {
            'xl/worksheets/_rels/sheet1.xml.rels':
                '<Relationships><Relationship Id="d" Target="../drawings/drawing1.xml"/></Relationships>',
            'xl/drawings/drawing1.xml':
                f'<wsDr xmlns:r="{_REL}"><oneCellAnchor><from><col>0</col><row>0</row></from>'
                '<pic><blipFill><blip r:embed="im"/></blipFill></pic></oneCellAnchor></wsDr>',
            'xl/drawings/_rels/drawing1.xml.rels':
                '<Relationships><Relationship Id="im" Target="../media/logo.png"/></Relationships>',
            'xl/media/logo.png': image.getvalue(),
        }
        page = _pages(body, extras=parts)[0]
        self.assertTrue(any(op[0]=='image' for op in page['ops']))
        self.assertIn('99',page['text'])
        del parts['xl/media/logo.png']
        with self.assertRaisesRegex(ValueError,'office'):
            _pages(body,extras=parts)

    def test_incomplete_or_external_formulas_and_invalid_values_hold_whole_workbook(self):
        for bad in ('<c><f>1+2</f></c>', '<c><f>1+2</f><v/></c>', '<c t="e"><v>#N/A</v></c>',
                    '<c><f>[1]Costs!A1</f><v>100</v></c>', '<c t="s"><v>7</v></c>',
                    '<c><v>NaN</v></c>', '<c><v>3E+999</v></c>'):
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError,'office'):
                _pages(_sheet(self.value),_sheet(bad))
        with self.assertRaisesRegex(ValueError,'office'):
            _pages(_sheet('<c><f>1+2</f><v>3</v></c>'),props='<calcPr calcMode="manual"/>')

    def test_hidden_financial_data_charts_and_active_parts_require_review(self):
        body = _sheet(self.value)
        for bad, options in (
            (body,dict(state='state="veryHidden"')),
            (body.replace('<row>','<row hidden="1">'),{}),
            ('<cols><col min="1" max="1" hidden="1"/></cols>'+body,{}),
            (body,dict(extras={'xl/charts/chart1.xml':'<chart/>'})),
            (body,dict(extras={'xl/externalLinks/link.xml':'<externalLink/>'})),
            (body,dict(extras={'xl/vbaProject.bin':b'fixture'})),
            (body,dict(extras={'xl/worksheets/other.xml':'<unlisted/>'})),
        ):
            with self.subTest(bad=bad,opts=options), self.assertRaisesRegex(ValueError,'office'):
                _pages(bad,**options)

    def test_conflicting_cells_hidden_amounts_and_escaped_strings(self):
        sheet = _sheet(self.value)
        hidden = {'xl/styles.xml':'<styleSheet><fonts><font><color rgb="FFFFFFFF"/></font></fonts>'
                                   '<cellXfs><xf/></cellXfs></styleSheet>'}
        for bad, options in (
            (sheet+sheet, {}),
            (_sheet('<c><v>42</v><v>43</v></c>'), {}),
            (_sheet('<c><v>0</v><is><t>100</t></is></c>'), {}),
            (sheet, dict(extras=hidden)),
        ):
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError,'office'):
                _pages(bad, **options)
        string = _sheet('<c t="str"><v>_x0041__x000D__x005F_x0041_</v></c>')
        self.assertIn('A\n_x0041_', _pages(string)[0]['text'])

    def test_sparse_input_wrong_addresses_and_merged_data_loss_are_bounded(self):
        sheet = _sheet(self.value)
        for bad in (sheet.replace('</row>','<c r="XFD1"><v>100</v></c></row>'),
                    sheet.replace('</row>','<c r="A1"><v>200</v></c></row>'),
                    sheet.replace('</sheetData>','<row r="1048576">'+self.value+'</row></sheetData>'),
                    sheet+'<mergeCells><mergeCell ref="A1:XFD1048576"/></mergeCells>',
                    _sheet(self.value*2)+'<mergeCells><mergeCell ref="A1:B1"/></mergeCells>',
                    sheet+'<mergeCells><mergeCell ref="A1:B1"/><mergeCell ref="B1:C1"/></mergeCells>'):
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError,'office'):
                _pages(bad)
        with self.assertRaisesRegex(ValueError,'office'):
            _pages(*([sheet]*21))


if __name__ == '__main__':
    unittest.main()
