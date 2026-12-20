"""Convert static WordprocessingML to the shared print layout, without Word.

The package reader owns ZIP, XML and relationship validation. Only data from
the document and its embedded parts is used. Do not execute fields or macros.
"""
import re

_W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
_R = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
_A = '{http://schemas.openxmlformats.org/drawingml/2006/main}'
_WP = '{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}'
_MAIN = 'word/document.xml'
_HEX = re.compile('[0-9A-Fa-f]{6}')
_UNSAFE = {_W + key for key in (
    'altChunk', 'object', 'pict', 'control', 'txbxContent', 'subDoc',
    'del', 'ins', 'moveFrom', 'moveTo', 'delText', 'cellDel', 'cellIns',
    'footnoteReference', 'endnoteReference', 'commentReference',
    'dataBinding', 'sym', 'hMerge', 'pPrChange', 'rPrChange', 'tcPrChange',
)}
_MARKERS = {_W + key for key in (
    'bookmarkStart', 'bookmarkEnd', 'proofErr', 'permStart', 'permEnd',
    'customXmlPr', 'sdtPr', 'sdtEndPr', 'lastRenderedPageBreak', 'annotationRef',
)}
_WRAPPERS = {_W + key for key in ('sdt', 'sdtContent', 'hyperlink', 'customXml', 'smartTag')}


def _require(value):
    if not value:
        raise ValueError('unsupported')


def _limit(n, maximum):
    if n > maximum:
        raise ValueError('limit')


def _value(node, key, default=None, attribute='val'):
    child = node.find(_W + key) if node is not None else None
    return default if child is None else child.get(_W + attribute, default)


def _on(node, key):
    prop = node.find(_W + key) if node is not None else None
    return prop is not None and prop.get(_W + 'val', '1') not in ('0', 'false', 'off', 'none')


def _int(value):
    _require(isinstance(value, str) and re.fullmatch(r'-?\d{1,9}', value))
    return int(value)


def _points(value):
    return max(0, min(_int(value) / 20, 144))


def _color(props, key, attr='val'):
    value = _value(props, key, '', attr)
    return '#' + value.lower() if _HEX.fullmatch(value) else None


def _character(props):
    out = {}
    if props is not None:
        for tag, name in (('b', 'bold'), ('i', 'italic'), ('u', 'underline'),
                          ('vanish', 'hidden'), ('webHidden', 'webHidden'),
                          ('strike', 'strike'), ('dstrike', 'dstrike')):
            if props.find(_W + tag) is not None:
                out[name] = _on(props, tag)
        if _value(props, 'sz'):
            out['size'] = max(6, min(48, _int(_value(props, 'sz')) / 2))
        if _value(props, 'color'):
            out['color'] = _color(props, 'color') or '#000000'
    return out


def _paragraph(props):
    out = {}
    if props is not None:
        alignment = _value(props, 'jc')
        if alignment:
            out['align'] = {'center': 'center', 'right': 'right', 'end': 'right'}.get(alignment, 'left')
        for tag in ('before', 'after'):
            val = _value(props, 'spacing', None, tag)
            if val is not None:
                out[tag] = _points(val)
        indent = _value(props, 'ind', None, 'start') or _value(props, 'ind', None, 'left')
        if indent:
            out['indent'] = _points(indent)
        if _color(props, 'shd', 'fill'):
            out['bg'] = _color(props, 'shd', 'fill')
        if props.find(_W + 'pageBreakBefore') is not None:
            out['break'] = _on(props, 'pageBreakBefore')
        num = props.find(_W + 'numPr')
        if num is not None and _value(num, 'numId'):
            out['list'] = (_value(num, 'numId'), _int(_value(num, 'ilvl', '0')))
    return out


def _cached_field(instruction):
    # Print saved results only. Never read linked files, execute instructions
    # or invent a value for a dynamic field that has no cached display text.
    _limit(len(instruction), 4096)
    _require(re.match(r'^\s*(?:=|(?:PAGE|NUMPAGES|SECTIONPAGES|DATE|TIME|CREATEDATE|'
                      r'SAVEDATE|PRINTDATE|REF|PAGEREF|MERGEFIELD|DOCPROPERTY|SEQ|'
                      r'HYPERLINK|FORMTEXT|FILENAME|AUTHOR|TITLE|SUBJECT)\b)', instruction, re.I))


def _borders(props, tag):
    borders = props.find(_W + tag) if props is not None else None
    if borders is not None:
        return any(e.get(_W + 'val') not in ('none', 'nil') for e in borders)
    return None


def _children(parent, depth=0):
    """Content controls can wrap paragraphs, tables, rows, cells or runs."""
    _limit(depth, 16)
    for child in parent:
        if child.tag == _W+'fldSimple':
            _cached_field(child.get(_W+'instr', ''))
            _require(any((e.text or '').strip() for e in child.iter(_W+'t')))
            yield from _children(child, depth + 1)
        elif child.tag in _WRAPPERS:
            yield from _children(child, depth + 1)
        elif child.tag not in _MARKERS:
            yield child


class _Word:
    def __init__(self, book):
        self.book = book
        self.relations = {}
        self.characters = self.pictures = self.runs = self.cells = 0
        self.styles = {}
        self.default = {}
        self.defaults = ({}, {})
        if 'word/styles.xml' in book.names:
            root = book.xml('word/styles.xml')
            self.defaults = (
                _paragraph(root.find(f'{_W}docDefaults/{_W}pPrDefault/{_W}pPr')),
                _character(root.find(f'{_W}docDefaults/{_W}rPrDefault/{_W}rPr')),
            )
            for style in root.findall(_W + 'style'):
                kind, name = style.get(_W + 'type'), style.get(_W + 'styleId')
                if kind not in ('paragraph', 'character') or not name:
                    continue
                _require(name not in self.styles)
                if style.get(_W + 'default') in ('1', 'true', 'on'):
                    self.default[kind] = name
                self.styles[name] = (_value(style, 'basedOn'),
                                     _paragraph(style.find(_W + 'pPr')),
                                     _character(style.find(_W + 'rPr')))
        self.numbering = {}
        self.counters = {}
        if 'word/numbering.xml' in book.names:
            root = book.xml('word/numbering.xml')
            abstracts = {a.get(_W+'abstractNumId'): a for a in root.findall(_W+'abstractNum')}
            for num in root.findall(_W+'num'):
                self.numbering[num.get(_W+'numId')] = (abstracts.get(_value(num, 'abstractNumId')), num)

    def style(self, name):
        para, font = {}, {}
        chain = []
        while name in self.styles:
            _limit(len(chain), 24)
            name, p, f = self.styles[name]
            chain.append((p, f))
        for p, f in reversed(chain):
            para.update(p)
            font.update(f)
        return para, font

    def label(self, key):
        """Number simple lists from their source definitions, never a guessed total."""
        num, level = key
        _require(num in self.numbering and 0 <= level <= 8)
        abstract, instance = self.numbering[num]
        _require(abstract is not None)
        path = f"[@{_W}ilvl='{level}']"
        override = instance.find(_W+'lvlOverride'+path)
        spec = override.find(_W+'lvl') if override is not None else None
        if spec is None:
            spec = abstract.find(_W+'lvl'+path)
        _require(spec is not None)
        fmt = _value(spec, 'numFmt')
        if fmt == 'bullet':
            return '• '
        if fmt == 'none':
            return ''
        start = _int(_value(override, 'startOverride', _value(spec, 'start', '1')))
        values = self.counters.setdefault(num, {})
        for deeper in range(level+1, 9):
            values.pop(deeper, None)
        count = values.get(level, (start-1, ''))[0]+1
        if fmt in ('decimal', 'decimalZero'):
            label = str(count).zfill(2 if fmt == 'decimalZero' else 1)
        elif fmt in ('lowerLetter', 'upperLetter') and 1 <= count <= 26:
            label = chr(ord('A' if fmt == 'upperLetter' else 'a') + count-1)
        else:
            raise ValueError('unsupported')
        values[level] = count, label
        text = _value(spec, 'lvlText', '%'+str(level+1)+'.')
        _limit(len(text), 80)
        for n, (_, rendered) in values.items():
            text = text.replace('%'+str(n+1), rendered)
        _require(not re.search(r'%\d', text))
        return text + ' '

    def resolve(self, source, key):
        if source not in self.relations:
            self.relations[source] = self.book.rels(source)
        path = self.relations[source].get(key)
        _require(path and path in self.book.names)
        return path

    def picture(self, drawing, source, align):
        # Only ordinary embedded, uncropped raster artwork. The image reader
        # separately enforces decoded pixel dimensions before drawing.
        images = list(drawing.iter(_A + 'blip'))
        _require(len(images) == 1 and not images[0].get(_R+'link'))
        _require(not any(v not in ('0', '0%') for e in drawing.iter(_A+'srcRect')
                         for v in e.attrib.values()))
        for elem in drawing.iter(_A+'xfrm'):
            _require(elem.get('rot', '0') == '0' and not {'flipH','flipV'}.intersection(elem.attrib))
        path = self.resolve(source, images[0].get(_R+'embed'))
        _require(path.startswith('word/media/'))
        data = self.book.read(path)
        self.pictures += len(data)
        _limit(self.pictures, 16 * 1024**2)
        _require(data.startswith((b'\x89PNG\r\n\x1a\n', b'\xff\xd8\xff')))
        extent = drawing.find('.//' + _WP + 'extent')
        _require(extent is not None)
        width, height = (_int(extent.get(attr)) / 12700 for attr in ('cx','cy'))
        _require(width > 0 and height > 0)
        return dict(type='image', data=data, width=width, height=height, align=align)

    def paragraph(self, node, source):
        props = node.find(_W + 'pPr')
        para_style, font_style = self.style(_value(props, 'pStyle', self.default.get('paragraph')))
        para = {**self.defaults[0], **para_style, **_paragraph(props)}
        base = {**self.defaults[1], **font_style}
        if para.pop('break', False):
            yield {'type': 'break'}
        numbering = para.pop('list', None)
        runs = []
        if numbering and numbering[0] != '0':
            runs.append(dict(text=self.label(numbering)))
            para.setdefault('indent', (numbering[1]+1)*12)
        field = None
        instruction = ''
        for run in _children(node):
            if run.tag == _W+'pPr':
                continue
            _require(run.tag == _W+'r')
            rpr = run.find(_W+'rPr')
            _, char_style = self.style(_value(rpr, 'rStyle', self.default.get('character')))
            font = {**base, **char_style, **_character(rpr)}
            # A crossed-out amount must never be reproduced as a payable amount.
            unsupported = [font.pop(k, False) for k in ('hidden', 'webHidden', 'strike', 'dstrike')]
            for el in _children(run):
                if el.tag == _W+'rPr':
                    continue
                if el.tag == _W+'fldChar':
                    typ = el.get(_W+'fldCharType')
                    if typ == 'begin' and field is None:
                        field = 'instruction'
                        instruction = ''
                    elif typ == 'separate' and field == 'instruction':
                        _cached_field(instruction)
                        field = 'cached'
                    elif typ == 'end' and field == 'displayed':
                        field = None
                    else:
                        raise ValueError('unsupported')
                    continue
                if el.tag == _W+'instrText':
                    _require(field == 'instruction')
                    instruction += el.text or ''
                    _limit(len(instruction), 4096)
                    continue
                _require(field != 'instruction' and not any(unsupported))
                if el.tag == _W+'drawing' or (el.tag == _W+'br' and el.get(_W+'type') == 'page'):
                    if runs:
                        yield dict(type='p', runs=runs, **para)
                        runs = []
                    if el.tag == _W+'drawing':
                        yield self.picture(el, source, para.get('align', 'left'))
                    else:
                        yield {'type': 'break'}
                    continue
                if el.tag == _W+'t':
                    text = el.text or ''
                elif el.tag in (_W+'br', _W+'cr'):
                    _require(el.get(_W+'type') != 'column')
                    text = '\n'
                elif el.tag in (_W+'tab', _W+'ptab'):
                    text = '\t'
                elif el.tag == _W+'noBreakHyphen':
                    text = '‑'
                elif el.tag == _W+'softHyphen':
                    continue
                else:
                    raise ValueError('unsupported')
                if text:
                    if field == 'cached' and text.strip():
                        field = 'displayed'
                    self.runs += 1
                    _limit(self.runs, 25000)
                    self.characters += len(text)
                    _limit(self.characters, 300000)
                    runs.append(dict(text=text, **font))
        _require(field is None)
        if runs or (node.find('.//'+_W+'drawing') is None and node.find('.//'+_W+'br') is None):
            yield dict(type='p', runs=runs or [dict(text='')], **para)

    def cell(self, block, source, depth):
        props = block.find(_W + 'tcPr')
        _require(props is None or props.find(_W+'textDirection') is None)
        cell, runs = {}, []
        border = _borders(props, 'tcBorders')
        if border is not None:
            cell['border'] = border
        if _color(props,'shd','fill'):
            cell['bg'] = _color(props,'shd','fill')
        for child in _children(block):
            if child.tag == _W+'tcPr':
                continue
            if child.tag == _W+'tbl':
                # Flatten only text-only nested tables. Preserve all values in
                # row order and never discard an image, merge or explicit break.
                inner = self.table(child, source, depth+1)
                for row in inner['rows']:
                    if runs:
                        runs.append(dict(text='\n'))
                    for index, item in enumerate(row):
                        _require('image' not in item and 'rowspan' not in item)
                        if index:
                            runs.append(dict(text=' | '))
                        runs.extend(item.get('runs', ()))
                continue
            _require(child.tag == _W+'p')
            for part in self.paragraph(child, source):
                if part['type'] == 'image':
                    _require('image' not in cell)
                    cell['image'] = part
                    continue
                _require(part['type'] == 'p')
                if not any(r['text'] for r in part['runs']):
                    continue
                if runs:
                    runs.append(dict(text='\n'))
                for attr in ('align','bg'):
                    if attr in part:
                        cell.setdefault(attr, part[attr])
                runs.extend(part['runs'])
        if runs:
            cell['runs'] = runs
        return cell

    def table(self, block, source, depth=0):
        _limit(depth, 3)
        widths = [_int(col.get(_W+'w', '0')) for col in block.findall(f'{_W}tblGrid/{_W}gridCol')]
        _limit(len(widths), 64)
        rows, head, columns, merges = [], 0, len(widths), {}
        for row in _children(block):
            if row.tag in (_W+'tblGrid', _W+'tblPr'):
                continue
            _require(row.tag == _W+'tr')
            props = row.find(_W+'trPr')
            _require(not _on(props, 'hidden'))
            repeated = _on(props, 'tblHeader') and head == len(rows)
            col = _int(_value(props,'gridBefore','0'))
            after = _int(_value(props,'gridAfter','0'))
            _require(0 <= col <= 64 and 0 <= after <= 64)
            cells = [{} for _ in range(col)]
            active = {}
            for tc in _children(row):
                if tc.tag in (_W+'trPr',_W+'tblPrEx'):
                    continue
                _require(tc.tag == _W+'tc')
                self.cells += 1
                _limit(self.cells, 6000)
                pr = tc.find(_W+'tcPr')
                span = _int(_value(pr, 'gridSpan', '1'))
                _require(span >= 1)
                _limit(col+span, 64)
                cell = self.cell(tc, source, depth)
                if span > 1:
                    cell['span'] = span
                vertical = pr.find(_W+'vMerge') if pr is not None else None
                if vertical is not None and vertical.get(_W+'val','continue') == 'continue':
                    previous = merges.get(col)
                    _require(previous is not None and previous.get('span',1) == span)
                    _require(not cell.get('runs') and 'image' not in cell)
                    previous['rowspan'] = previous.get('rowspan',1)+1
                    active[col] = previous
                else:
                    if vertical is not None:
                        _require(vertical.get(_W+'val') == 'restart')
                        active[col] = cell
                    cells.append(cell)
                col += span
            width = col + after
            _limit(width, 64)
            if not columns:
                columns = width
            _require(columns and width == columns)
            cells.extend({} for _ in range(after))
            if cells:
                rows.append(cells)
                head += int(repeated)
            else:
                # A continuation-only row has no material to print.
                for previous in active.values():
                    previous['rowspan'] -= 1
            merges = active
        _require(rows)
        borders = _borders(block.find(_W+'tblPr'), 'tblBorders')
        return dict(type='table', rows=rows, header=head if head < len(rows) else 0,
                    border=borders is not False,
                    widths=widths if widths and min(widths) > 0 else [1]*columns)

    def section(self, section, source):
        for node in section.iter():
            _require(node.tag not in _UNSAFE)
            if node.tag == _W+'cols':
                _require(_int(node.get(_W+'num','1')) == 1)
        for child in _children(section):
            if child.tag == _W+'p':
                yield from self.paragraph(child, source)
                props = child.find(f'{_W}pPr/{_W}sectPr')
                if props is not None and _value(props, 'type') != 'continuous':
                    yield {'type':'break'}
            elif child.tag == _W+'tbl':
                yield self.table(child, source)
            else:
                _require(child.tag == _W+'sectPr')

    def margins(self, body, kind):
        """Preserve referenced header/footer material once in reading order."""
        paths = set()
        for ref in body.iter(_W+kind+'Reference'):
            path = self.resolve(_MAIN, ref.get(_R+'id'))
            if path in paths:
                continue
            paths.add(path)
            _limit(len(paths), 8)
            margin = self.book.xml(path)
            _require(margin.tag == _W+('hdr' if kind == 'header' else 'ftr'))
            yield from self.section(margin, path)

    def parse(self):
        root = self.book.xml(_MAIN)
        _require(root.tag == _W+'document')
        body = root.find(_W+'body')
        _require(body is not None and len(root.findall(_W+'body')) == 1)
        blocks = []
        for section in (self.margins(body, 'header'), self.section(body, _MAIN),
                        self.margins(body, 'footer')):
            for block in section:
                _limit(len(blocks), 5000)
                if block['type'] == 'break' and (not blocks or blocks[-1]['type'] == 'break'):
                    continue
                blocks.append(block)
        if blocks and blocks[-1]['type'] == 'break':
            blocks.pop()
        _require(self.characters or self.pictures)
        return blocks


def parse_docx(book):
    """Read static content in a validated Word package into print blocks."""
    return _Word(book).parse()
