"""Synthetic WordprocessingML fixtures shared by the two print workflows."""
import base64
import unittest
import xml.etree.ElementTree as ET

from pilot.docx import parse_docx


NS = ('xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
      'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
      'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
      'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"')
DOC = 'word/document.xml'
LOGO = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk'
                        '+A8AAQUBAScY42YAAAAASUVORK5CYII=')
PIC = ('<w:r><w:drawing><wp:inline><wp:extent cx="635000" cy="317500"/>'
       '<a:graphic><a:graphicData><a:blip r:embed="logo"/></a:graphicData></a:graphic>'
       '</wp:inline></w:drawing></w:r>')


def para(text):
    return '<w:p><w:r><w:t>' + text + '</w:t></w:r></w:p>'


class Book:
    """Tests start after package validation and relationship resolution."""
    def __init__(self, body):
        self.parts = {DOC: f'<w:document {NS}><w:body>{body}</w:body></w:document>'}
        self.names = self.parts.keys()
        self.references = {}

    def read(self, path):
        return self.parts[path]

    def xml(self, path):
        return ET.fromstring(self.read(path))

    def rels(self, source):
        return self.references.get(source, {})


class WordLayoutTests(unittest.TestCase):
    def test_style_cascade_and_right_aligned_amount(self):
        book = Book("""
          <w:p><w:pPr><w:pStyle w:val="Heading"/></w:pPr>
          <w:r><w:t>INVOICE </w:t></w:r>
          <w:r><w:rPr><w:b w:val="false"/><w:u w:val="single"/></w:rPr><w:t>WX-07</w:t></w:r>
          </w:p>
          <w:sdt><w:sdtContent><w:p><w:pPr><w:jc w:val="right"/></w:pPr>
          <w:hyperlink r:id="unused"><w:r><w:t>Total CAD 120.45</w:t></w:r></w:hyperlink>
          </w:p></w:sdtContent></w:sdt>""")
        book.parts['word/styles.xml'] = f"""<w:styles {NS}>
          <w:docDefaults><w:rPrDefault><w:rPr><w:sz w:val="22"/></w:rPr></w:rPrDefault></w:docDefaults>
          <w:style w:styleId="Base" w:type="paragraph"><w:rPr>
          <w:b/><w:color w:val="2468AB"/></w:rPr></w:style>
          <w:style w:styleId="Heading" w:type="paragraph"><w:basedOn w:val="Base"/>
          <w:pPr><w:jc w:val="center"/><w:spacing w:after="180"/></w:pPr>
          <w:rPr><w:sz w:val="36"/></w:rPr></w:style></w:styles>"""
        heading, total = parse_docx(book)
        self.assertEqual((heading['align'], heading['after']), ('center', 9))
        self.assertEqual(heading['runs'][0], dict(text='INVOICE ', size=18, bold=True, color='#2468ab'))
        self.assertEqual(heading['runs'][1], dict(text='WX-07', size=18, bold=False, color='#2468ab',
                                                underline=True))
        self.assertEqual(total['align'], 'right')
        self.assertEqual(total['runs'], [dict(text='Total CAD 120.45', size=11)])

    def test_text_line_and_explicit_page_breaks(self):
        body = ('<w:p><w:r><w:t>Quote Q4</w:t><w:br/><w:t>日期</w:t><w:tab/><w:t>2026-10-01</w:t>'
                '<w:br w:type="page"/><w:t>Service order</w:t></w:r></w:p>'
                '<w:p><w:pPr><w:pageBreakBefore/></w:pPr><w:r><w:t>Terms</w:t></w:r></w:p>')
        blocks = parse_docx(Book(body))
        self.assertEqual([b['type'] for b in blocks], ['p', 'break', 'p', 'break', 'p'])
        self.assertEqual(''.join(r['text'] for r in blocks[0]['runs']), 'Quote Q4\n日期\t2026-10-01')
        self.assertEqual(blocks[-1]['runs'][0]['text'], 'Terms')

    def test_tables_keep_all_values_spans_colors_and_cell_alignment(self):
        table = parse_docx(Book(f"""
          <w:tbl>
          <w:tblGrid><w:gridCol w:w="2400"/><w:gridCol w:w="2000"/><w:gridCol w:w="1600"/></w:tblGrid>
          <w:tr><w:trPr><w:tblHeader/></w:trPr>
          <w:tc><w:tcPr><w:gridSpan w:val="2"/><w:shd w:fill="DAE4FB"/></w:tcPr>
          {para('Item')}</w:tc><w:tc>{para('Cost')}</w:tc></w:tr>
          <w:tr><w:tc><w:tcPr><w:vMerge w:val="restart"/></w:tcPr>{para('Room A')}</w:tc>
          <w:tc>{para('Repair')}{para('Door')}</w:tc>
          <w:tc><w:p><w:pPr><w:jc w:val="right"/></w:pPr><w:r><w:t>$13.80</w:t></w:r></w:p></w:tc></w:tr>
          <w:tr><w:tc><w:tcPr><w:vMerge/></w:tcPr><w:p/></w:tc>
          <w:tc>{para('Parts')}</w:tc><w:tc>{para('$1.02')}</w:tc></w:tr>
          </w:tbl>"""))[0]
        self.assertEqual(table['header'], 1)
        self.assertEqual(table['widths'], [2400, 2000, 1600])
        title, first, second = table['rows']
        self.assertEqual((title[0]['span'], title[0]['bg']), (2, '#dae4fb'))
        self.assertEqual(first[0]['rowspan'], 2)
        self.assertEqual(''.join(r['text'] for r in first[1]['runs']), 'Repair\nDoor')
        self.assertEqual(first[2]['align'], 'right')
        self.assertEqual(len(second), 2)
        self.assertEqual(second[1]['runs'][0]['text'], '$1.02')

    def test_local_picture_uses_own_header_relationships_and_footer_cache(self):
        source = (para('Statement') + '<w:sectPr><w:headerReference r:id="header"/>'
                  '<w:footerReference r:id="footer"/></w:sectPr>')
        book = Book(source)
        header, footer, logo = 'word/header1.xml', 'word/footer1.xml', 'word/media/company.png'
        book.references[DOC] = {'header': header, 'footer': footer}
        book.references[header] = {'logo': logo}
        book.parts[logo] = LOGO
        book.parts[header] = f'<w:hdr {NS}><w:p>{PIC}</w:p>{para("Example Vendor")}</w:hdr>'
        book.parts[footer] = f"""<w:ftr {NS}><w:p>
          <w:r><w:fldChar w:fldCharType="begin"/></w:r>
          <w:r><w:instrText> PAGE </w:instrText></w:r>
          <w:r><w:fldChar w:fldCharType="separate"/></w:r>
          <w:r><w:t>1</w:t></w:r><w:r><w:fldChar w:fldCharType="end"/></w:r>
          </w:p></w:ftr>"""
        picture, vendor, body, cached = parse_docx(book)
        self.assertEqual(picture, dict(type='image', width=50, height=25, data=LOGO, align='left'))
        self.assertEqual([p['runs'][0]['text'] for p in [vendor, body, cached]],
                         ['Example Vendor', 'Statement', '1'])
        del book.references[header]['logo']
        with self.assertRaisesRegex(ValueError, '^unsupported$'):
            parse_docx(book)

    def test_cached_fields_and_borderless_logo_table(self):
        body = f"""
          <w:tbl><w:tblPr><w:tblBorders><w:left w:val="nil"/><w:right w:val="none"/>
          </w:tblBorders></w:tblPr><w:tr>
          <w:tc><w:p>{PIC}</w:p></w:tc>
          <w:tc><w:p><w:fldSimple w:instr="MERGEFIELD Amount">
          <w:r><w:t>CAD 19.32</w:t></w:r></w:fldSimple></w:p></w:tc></w:tr></w:tbl>"""
        book = Book(body)
        book.references[DOC] = {'logo': 'word/media/image1.png'}
        book.parts['word/media/image1.png'] = LOGO
        table, = parse_docx(book)
        self.assertFalse(table['border'])
        self.assertEqual(table['rows'][0][0]['image']['data'], LOGO)
        self.assertEqual(table['rows'][0][1]['runs'], [dict(text='CAD 19.32')])

    def test_numbered_list_entries_use_source_start(self):
        def item(text):
            return ('<w:p><w:pPr><w:numPr><w:ilvl w:val="0"/><w:numId w:val="10"/>'
                    '</w:numPr></w:pPr><w:r><w:t>' + text + '</w:t></w:r></w:p>')
        book = Book(item('Labour')+item('Parts'))
        book.parts['word/numbering.xml'] = f"""<w:numbering {NS}>
          <w:abstractNum w:abstractNumId="1"><w:lvl w:ilvl="0"><w:start w:val="1"/>
          <w:numFmt w:val="decimal"/><w:lvlText w:val="%1)"/></w:lvl></w:abstractNum>
          <w:num w:numId="10"><w:abstractNumId w:val="1"/>
          <w:lvlOverride w:ilvl="0"><w:startOverride w:val="5"/></w:lvlOverride></w:num>
          </w:numbering>"""
        blocks = parse_docx(book)
        self.assertEqual([b['runs'][0]['text'] for b in blocks], ['5) ', '6) '])

    def test_unsupported_content_rejects_whole_document(self):
        for extra in [
            '<w:altChunk r:id="external"/>',
            '<w:p><w:r><w:object/></w:r></w:p>',
            '<w:p><w:r><w:rPr><w:vanish/></w:rPr><w:t>180</w:t></w:r></w:p>',
            '<w:p><w:r><w:rPr><w:strike/></w:rPr><w:t>180</w:t></w:r></w:p>',
            '<w:p><w:r><w:footnoteReference/></w:r></w:p>',
            '<w:p><w:r><w:fldChar w:fldCharType="begin"/></w:r></w:p>',
            '<w:p><w:fldSimple w:instr="DATE"><w:r/></w:fldSimple></w:p>',
            '<w:p><w:fldSimple w:instr="INCLUDETEXT sample"><w:r><w:t>Old</w:t></w:r></w:fldSimple></w:p>',
            f'<w:p>{PIC}</w:p>',
            '<w:del>' + para('Deleted invoice') + '</w:del>',
            '<w:tbl><w:tr><w:tc><w:tcPr><w:vMerge/></w:tcPr><w:p/></w:tc></w:tr></w:tbl>',
        ]:
            with self.subTest(extra=extra), self.assertRaisesRegex(ValueError, '^unsupported$'):
                parse_docx(Book(para('Initial balance')+extra))

    def test_resource_limits_and_style_cycle(self):
        book = Book('<w:p><w:pPr><w:pStyle w:val="Loop"/></w:pPr></w:p>')
        book.parts['word/styles.xml'] = f"""<w:styles {NS}><w:style w:styleId="Loop"
          w:type="paragraph"><w:basedOn w:val="Loop"/></w:style></w:styles>"""
        for doc in (book, Book(para('A' * 300001)),
                    Book('<w:tbl><w:tr><w:tc><w:tcPr><w:gridSpan w:val="9999999"/>'
                         '</w:tcPr><w:p/></w:tc></w:tr></w:tbl>')):
            with self.assertRaisesRegex(ValueError, '^limit$'):
                parse_docx(doc)


if __name__ == '__main__':
    unittest.main()
