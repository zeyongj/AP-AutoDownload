"""Read bounded, static XLSX worksheets for the desktop and browser PDF renderers.

No spreadsheet engine is invoked. Formulas are never evaluated and their
presence is disclosed on the sheet. Missing evidence sends the whole file to
review rather than producing a partial or invented total.
"""
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP, localcontext
import re

_MAX_CELLS = 12_000
_MAX_CHARS = 180_000
_WORKBOOK = 'xl/workbook.xml'
_BUILTIN = {
    0: 'General', 1: '0', 2: '0.00', 3: '#,##0', 4: '#,##0.00',
    5: '$#,##0;($#,##0)', 6: '$#,##0;[Red]($#,##0)',
    7: '$#,##0.00;($#,##0.00)', 8: '$#,##0.00;[Red]($#,##0.00)',
    9: '0%', 10: '0.00%', 14: 'm/d/yy', 15: 'd-mmm-yy', 16: 'd-mmm',
    17: 'mmm-yy', 18: 'h:mm AM/PM', 19: 'h:mm:ss AM/PM', 20: 'h:mm',
    21: 'h:mm:ss', 22: 'm/d/yy h:mm', 37: '#,##0;(#,##0)',
    38: '#,##0;[Red](#,##0)', 39: '#,##0.00;(#,##0.00)',
    40: '#,##0.00;[Red](#,##0.00)', 41: '#,##0;(#,##0);"-"',
    42: '$#,##0;($#,##0);"$-"', 43: '#,##0.00;(#,##0.00);"-"',
    44: '$#,##0.00;($#,##0.00);"$-"', 45: 'mm:ss', 46: '[h]:mm:ss', 49: '@',
}
_MONTHS = 'January February March April May June July August September October November December'.split()
_DAYS = 'Monday Tuesday Wednesday Thursday Friday Saturday Sunday'.split()


def _require(ok, reason='unsupported'):
    if not ok:
        raise ValueError(reason)


def _int(s):
    _require(isinstance(s, str) and re.fullmatch(r'[0-9]{1,8}', s))
    return int(s)


def _flag(s):
    _require(s in (None, '0', 'false', '1', 'true'))
    return s in ('1', 'true')


def _point(ref):
    m = re.fullmatch(r'([A-Z]{1,3})([1-9][0-9]{0,6})', ref)
    _require(m)
    col = 0
    for ch in m[1]:
        col = 26 * col + ord(ch) - 64
    row = int(m[2])
    _require(row <= 1048576 and col <= 16384)
    return row, col


def _date_value(value, fmt, epoch1904):
    _require(0 <= value < 3_000_000)
    seconds = int((value * 86400).to_integral_value(rounding=ROUND_HALF_UP))
    days, rest = divmod(seconds, 86400)
    hour, rest = divmod(rest, 3600)
    minute, second = divmod(rest, 60)
    # Excel treats 1900 as a leap year. There is no matching Gregorian date.
    _require(epoch1904 or days != 60)
    epoch = date(1904, 1, 1) if epoch1904 else date(1899, 12, 31)
    d = epoch + timedelta(days=days - int(not epoch1904 and days > 60))
    fmt = fmt.lower()
    parts = re.findall(r'am/pm|\[h\]|y+|m+|d+|h+|s+|.', fmt)
    result = []
    for i, token in enumerate(parts):
        if token == 'am/pm':
            result.append('PM' if hour >= 12 else 'AM')
        elif token == '[h]':
            result.append(str(seconds // 3600))
        elif token in ('yy', 'yyyy'):
            result.append(str(d.year)[-len(token):])
        elif token in ('ddd', 'dddd'):
            result.append(_DAYS[d.weekday()][:3 if token == 'ddd' else None])
        elif token in ('mmm', 'mmmm'):
            result.append(_MONTHS[d.month-1][:3 if token == 'mmm' else None])
        elif token in ('h', 'hh', 'm', 'mm', 'd', 'dd', 's', 'ss'):
            clock = ('h' in fmt or 's' in fmt) and (
                i >= 2 and parts[i-2] in ('h', 'hh', '[h]') or
                i+2 < len(parts) and parts[i+2] in ('s', 'ss'))
            shown = {'h': (hour % 12 or 12) if 'am/pm' in fmt else hour,
                     'm': minute if clock else d.month, 'd': d.day, 's': second}[token[0]]
            result.append(str(shown).zfill(len(token)))
        else:
            _require(token in ' /-.:,年月日时分秒')
            result.append(token)
    return ''.join(result)


def _number(raw, fmt, epoch1904):
    _require(len(raw) <= 48 and re.fullmatch(r'-?(?:[0-9]+(?:[.][0-9]*)?|[.][0-9]+)(?:[Ee][+-]?[0-9]{1,3})?',raw))
    value = Decimal(raw)
    _require(abs(value) < 10**20 and value.as_tuple().exponent >= -24)
    if fmt.lower() in ('general', '@'):
        return format(value, 'f')
    sections = fmt.split(';')
    _require(len(sections) <= 4)
    section = 2 if not value and len(sections) >= 3 else int(value < 0 and len(sections) >= 2)
    fmt = sections[section]
    # Drop alignment padding and colour instructions, retain currency symbols.
    fmt = re.sub(r'_.|\* |\[(?:red|black|blue|cyan|green|magenta|white|yellow)\]', '', fmt, flags=re.I)
    fmt = re.sub(r'\[\$([^]\-]*)(?:-[a-fA-F0-9]+)?\]', r'\1', fmt)
    fmt = re.sub(r'\\(.)', r'\1', fmt).replace('"', '').strip()
    if re.search(r'(?i)^[hmsdy\[]', fmt) and not re.search('[#0]', fmt):
        return _date_value(value, fmt, epoch1904)
    if not value and re.fullmatch(r'[$£€¥ ]*-\?*', fmt):
        return fmt.rstrip('?')
    match = re.fullmatch(r'([^0#]*)([0#]+(?:,[0#]{3})?)(?:[.]([0#]+))?([^0#]*)', fmt)
    _require(match)
    prefix, whole, decimals, suffix = match.groups()
    # Do not guess at scientific, fractional, scaled or conditional formats.
    _require(re.fullmatch(r'[A-Za-z$£€¥% ()+\-]*', prefix + suffix) and fmt.count('%') <= 1)
    if value < 0:
        if section == 0:
            prefix = '-' + prefix
        else:
            _require('-' in prefix + suffix or '(' in prefix and ')' in suffix)
    if '%' in fmt:
        value *= 100
    decimals = decimals or ''
    _require(len(decimals) <= 12 and len(whole) <= 30, 'limit')
    with localcontext() as context:
        context.prec = 48
        rounded = abs(value).quantize(Decimal(1).scaleb(-len(decimals)), rounding=ROUND_HALF_UP)
    integer, _, fraction = format(rounded, 'f').partition('.')
    integer = integer.zfill(whole.count('0'))
    if ',' in whole:
        integer = format(int(integer), ',')
    fraction = fraction.rstrip('0').ljust(len(decimals.rstrip('#')), '0')
    return prefix + integer + ('.'+fraction if fraction else '') + suffix


def _rgb(node, palette):
    if node is None:
        return None
    rgb = node.get('rgb', '')[-6:]
    if node.get('theme') is not None:
        rgb = palette.get(_int(node.get('theme')), '')
    if not re.fullmatch('[0-9a-fA-F]{6}', rgb):
        return None
    tint = float(node.get('tint', '0'))
    _require(-1 <= tint <= 1)
    def channel(offset):
        c = int(rgb[offset:offset+2], 16)
        return round(c*(1-abs(tint)) + 255*max(0,tint))
    return '#' + ''.join(f'{channel(i):02x}' for i in (0, 2, 4))


def _font(node, palette):
    props = {}
    if node is not None:
        for field, attr in [('b','bold'), ('i','italic'), ('u','underline')]:
            item = node.find('{*}'+field)
            if item is not None:
                props[attr] = item.get('val') not in ('0', 'false','none')
        strike = node.find('{*}strike')
        _require(strike is None or not _flag(strike.get('val','1')))
        size = node.find('{*}sz')
        if size is not None:
            val = float(size.get('val','10'))
            _require(0 < val <= 409)
            props['size'] = min(26, max(8, val))
        color = _rgb(node.find('{*}color'),palette)
        if color:
            props['color'] = color
    return props


class _Styles:
    def __init__(self, book):
        self.formats = _BUILTIN.copy()
        self.fonts, self.fills, self.xfs = [], [], []
        self.palette = {0:'FFFFFF', 1:'000000'}
        if 'xl/theme/theme1.xml' in book.names:
            theme = book.xml('xl/theme/theme1.xml')
            for i, token in enumerate('lt1 dk1 lt2 dk2 accent1 accent2 accent3 accent4 accent5 accent6'.split()):
                rgb = theme.find('.//{*}clrScheme/{*}'+token+'/*')
                if rgb is not None:
                    self.palette[i] = rgb.get('lastClr',rgb.get('val',''))
        if 'xl/styles.xml' in book.names:
            root = book.xml('xl/styles.xml')
            for fmt in root.findall('{*}numFmts/{*}numFmt'):
                code = fmt.get('formatCode','')
                _require(len(code) <= 256, 'limit')
                self.formats[_int(fmt.get('numFmtId'))] = code
            self.fonts = root.findall('{*}fonts/{*}font')
            self.fills = root.findall('{*}fills/{*}fill')
            self.xfs = root.findall('{*}cellXfs/{*}xf')

    def get(self, index):
        if not self.xfs:
            _require(index == 0)
            return {}, {}, 'General'
        _require(index < len(self.xfs))
        xf = self.xfs[index]
        font, fill = _int(xf.get('fontId','0')), _int(xf.get('fillId','0'))
        _require((not font or font < len(self.fonts)) and (not fill or fill < len(self.fills)))
        props = _font(self.fonts[font],self.palette) if self.fonts else {}
        attrs = {}
        if self.fills:
            bg = _rgb(self.fills[fill].find('{*}patternFill/{*}fgColor'),self.palette)
            if bg:
                attrs['bg'] = bg
        align = xf.find('{*}alignment')
        if align is not None and align.get('horizontal') in ('left','right','center'):
            attrs['align'] = align.get('horizontal')
        return props, attrs, self.formats.get(_int(xf.get('numFmtId','0')))


def _unescape(text):
    # Decode once. A literal _x0041_ is stored as _x005F_x0041_.
    text = re.sub(r'_x([0-9A-Fa-f]{4})_', lambda m: chr(int(m[1],16)), text)
    _require(not re.search(r'[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\u202a-\u202e\u2066-\u2069]', text))
    return text.replace('\r\n','\n').replace('\r','\n')


def _string(source, props, palette):
    _require(source is not None)
    _require(len(source) <= 256, 'limit')
    runs = []
    for item in source:
        tag = item.tag.rsplit('}',1)[-1]
        if tag == 'r':
            style = _font(item.find('{*}rPr'),palette)
            node = item.find('{*}t')
        elif tag == 't':
            style, node = {}, item
        else:
            # Phonetic guides are separate from the stored text.
            _require(tag in ('rPh', 'phoneticPr'))
            continue
        _require(node is not None)
        text = _unescape(node.text or '')
        if text:
            runs.append(dict(props, **style, text=text))
    return runs


def _cell(c, style, styles, shared, epoch1904):
    props, attrs, fmt = styles.get(style)
    kind = c.get('t','n')
    _require(len(c.findall('{*}f')) <= 1)
    _require(len(c.findall('{*}is')) == int(kind == 'inlineStr'))
    _require(len(c.findall('{*}v')) <= int(kind != 'inlineStr'))
    raw = c.findtext('{*}v') or ''
    formula = c.find('{*}f')
    if formula is not None:
        # A missing result is different from zero. Never fetch linked sources.
        _require(raw.strip() and not re.search(r'(?i)\[(?:\d+|[^\]]+[.]xls[xmb]?)\]|\||\b(?:webservice|rtd|hyperlink)\s*\(', formula.text or ''))
    if kind == 's':
        i = _int(raw)
        _require(i < len(shared))
        runs = _string(shared[i], props, styles.palette)
    elif kind == 'inlineStr':
        runs = _string(c.find('{*}is'), props, styles.palette)
    else:
        if kind == 'n' and raw:
            _require(fmt)
            raw = _number(raw, fmt, epoch1904)
            attrs.setdefault('align','right')
        elif kind == 'b':
            _require(raw in ('0','1'))
            raw = 'TRUE' if raw == '1' else 'FALSE'
        elif kind in ('str','d'):
            raw = _unescape(raw)
        elif kind != 'n':
            raise ValueError('unsupported')  # Includes Excel error cells.
        runs = [dict(props,text=raw)] if raw else []
    if runs:
        # Do not turn hidden amounts into visible approval evidence.
        background = attrs.get('bg', '#ffffff')
        _require(all(run.get('color') != background for run in runs if run['text'].strip()))
        attrs['runs'] = runs
    return attrs


def _pictures(book, path, xml, budget):
    """Keep static embedded artwork at its anchor, never over printed data."""
    placements = {}
    for drawing in xml.findall('{*}drawing'):
        rid = next((v for k,v in drawing.attrib.items() if k.endswith('}id')),None)
        part = book.rels(path).get(rid)
        _require(part and part.startswith('xl/drawings/') and part not in budget['used'])
        budget['used'].add(part)
        rels = book.rels(part)
        for anchor in book.xml(part):
            _require(anchor.tag.rsplit('}',1)[-1] in ('oneCellAnchor', 'twoCellAnchor'))
            _require(len(anchor.findall('{*}pic')) == 1 and not any(
                node.tag.rsplit('}',1)[-1] in ('graphicFrame','sp','grpSp','srcRect','cxnSp')
                for node in anchor.iter()))
            pos = (_int(anchor.findtext('{*}from/{*}row'))+1, _int(anchor.findtext('{*}from/{*}col'))+1)
            _require(pos not in placements)
            images = anchor.findall('{*}pic/{*}blipFill/{*}blip')
            _require(len(images) == 1)
            target = next((v for k,v in images[0].attrib.items() if k.endswith('}embed')),None)
            asset = rels.get(target)
            _require(asset and asset.startswith('xl/media/') and asset.lower().endswith(('.png','.jpg','.jpeg')))
            budget['used'].add(asset)
            pic = book.read(asset)
            budget['art'] += len(pic)
            _require(budget['art'] <= 12*1024**2 and len(placements) < 32, 'limit')
            _require(pic.startswith((b'\x89PNG\r\n\x1a\n',b'\xff\xd8')))
            placements[pos] = dict(data=pic,height=88)
    return placements


def _sheet(book, path, styles, shared, epoch1904, budget):
    """Compact only the unused margins. Never trust the dimension hint."""
    xml = book.xml(path)
    _require(xml.tag.rsplit('}',1)[-1] == 'worksheet')
    _require(not any(node.tag.rsplit('}',1)[-1] in {
        'legacyDrawing', 'oleObjects', 'controls', 'picture', 'protectedRanges',
        'customSheetViews', 'webPublishItems', 'headerFooter', 'conditionalFormatting'
    } for node in xml))
    defaults = xml.find('{*}sheetFormatPr')
    _require(defaults is None or not _flag(defaults.get('zeroHeight')))
    widths, col_style, cells = {}, {}, {}
    for col in xml.findall('{*}cols/{*}col'):
        lo, hi = _int(col.get('min')), _int(col.get('max'))
        _require(1 <= lo <= hi <= 16384)
        width = float(col.get('width','12'))
        _require(not _flag(col.get('hidden')) and 0 < width <= 256)
        # Ignore unused tails (Excel often sets a default through XFD).
        budget['cols'] += hi-lo+1
        _require(budget['cols'] <= 327680, 'limit')
        for i in range(lo,hi+1):
            widths[i] = max(4, min(width, 60))
            col_style[i] = col.get('style','0')
    has_formula = False
    last_row = 0
    _require(len(xml.findall('{*}sheetData')) == 1)
    data = xml.find('{*}sheetData')
    _require(len(data) <= 5000, 'limit')
    for row in data:
        _require(row.tag.rsplit('}',1)[-1] == 'row')
        _require(not _flag(row.get('hidden')) and float(row.get('ht','15')) > 0)
        r = _int(row.get('r',str(last_row + 1)))
        _require(last_row < r <= 1048576)
        last_row, last_col = r, 0
        for c in row.findall('{*}c'):
            cr, col = _point(c.get('r')) if 'r' in c.attrib else (r,last_col+1)
            _require(cr == r and last_col < col <= 16384)
            last_col = col
            budget['cells'] += 1
            _require(budget['cells'] <= _MAX_CELLS,'limit')
            style = _int(c.get('s',row.get('s',col_style.get(col,'0'))))
            cell = _cell(c,style,styles,shared,epoch1904)
            has_formula |= c.find('{*}f') is not None
            runs = cell.get('runs',[])
            budget['text'] += sum(len(run['text']) for run in runs)
            _require(budget['text'] <= _MAX_CHARS and len(runs) <= 256,'limit')
            cells[(r,col)] = cell

    for pos,image in _pictures(book, path, xml, budget).items():
        cells.setdefault(pos,{})['image'] = image
    used = [pos for pos,cell in cells.items() if cell.get('runs') or cell.get('image')]
    if not used:
        return None, False
    covered = set()
    for region in xml.findall('{*}mergeCells/{*}mergeCell'):
        corners = region.get('ref','').split(':')
        _require(len(corners)==2)
        top, left = _point(corners[0])
        bottom, right = _point(corners[1])
        _require(top <= bottom and left <= right)
        span, rowspan = right-left+1, bottom-top+1
        _require(span <= 24 and rowspan <= 1000 and span*rowspan <= _MAX_CELLS,'limit')
        for r in range(top,bottom+1):
            for col in range(left,right+1):
                pos = (r,col)
                _require(pos not in covered and 'span' not in cells.get(pos,{}))
                if pos != (top,left):
                    entry = cells.get(pos,{})
                    _require(not entry.get('runs') and not entry.get('image'))
                    covered.add(pos)
                    _require(len(covered) <= _MAX_CELLS, 'limit')
        cells.setdefault((top,left),{}).update(span=span,rowspan=rowspan)
        used.extend(((top,left),(bottom,right)))

    rows, cols = zip(*used)
    start, end = min(rows), max(rows)
    left, right = min(cols), max(cols)
    budget['render'] += (end-start+1)*(right-left+1)
    _require(end-start < 1000 and right-left < 24 and budget['render'] <= _MAX_CELLS, 'limit')
    grid = [[cells.get((r,c),{}) for c in range(left,right+1) if (r,c) not in covered]
            for r in range(start,end+1)]
    header = (len(grid) > 1 and len(grid[0]) > 1 and
              all(cell.get('runs') and cell.get('rowspan',1) == 1 and
                  not any(re.search(r'\d',run['text']) for run in cell['runs']) for cell in grid[0]))
    sizes = [widths.get(i,12) for i in range(left,right+1)]
    return dict(type='table', rows=grid, widths=sizes, header=int(header), border=True),has_formula


def parse_xlsx(book):
    """Return every sheet in workbook order. Hold unsupported workbooks as a unit."""
    _require(not any(name.lower().startswith((
        'xl/vbaproject', 'xl/external', 'xl/connections', 'xl/querytables/', 'xl/pivot',
        'xl/charts', 'xl/embeddings/', 'xl/activex/', 'xl/ctrlprops/',
        'xl/macrosheets/', 'xl/dialogsheets/', 'xl/slicers/', 'xl/comments'
    )) for name in book.names))
    workbook = book.xml(_WORKBOOK)
    _require(workbook.tag.rsplit('}',1)[-1] == 'workbook' and workbook.find('{*}externalReferences') is None)
    _require(len(workbook.findall('{*}sheets')) == 1)
    sheets = workbook.findall('{*}sheets/{*}sheet')
    _require(1 <= len(sheets) <= 20,'limit')
    rels = book.rels(_WORKBOOK)
    props = workbook.find('{*}workbookPr')
    epoch1904 = props is not None and _flag(props.get('date1904'))
    calc = workbook.find('{*}calcPr')
    shared = (book.xml('xl/sharedStrings.xml').findall('{*}si')
              if 'xl/sharedStrings.xml' in book.names else [])
    styles = _Styles(book)
    budget = dict(cells=0,text=0,render=0,cols=0,art=0,used=set())
    blocks, seen = [], set()
    titles = set()
    for sheet in sheets:
        title = _unescape(sheet.get('name',''))
        _require(title.casefold() not in titles and '\n' not in title)
        titles.add(title.casefold())
        _require(0 < len(title) <= 64 and sheet.get('state','visible') == 'visible')
        rid = next((v for k,v in sheet.attrib.items() if k.endswith('}id')), None)
        path = rels.get(rid)
        _require(path and path in book.names and path not in seen and path.startswith('xl/worksheets/'))
        seen.add(path)
        table, formula = _sheet(book,path,styles,shared,epoch1904,budget)
        if formula:
            _require(calc is None or (calc.get('calcMode') != 'manual' and
                                      _flag(calc.get('calcCompleted','1'))))
        if blocks:
            blocks.append({'type':'break'})
        blocks.append({'type':'p','runs':[{'text':f'Worksheet {len(seen)} · {title}','bold':True,'size':14,'color':'#173963'}], 'after':6})
        if formula:
            blocks.append({'type':'p','text':'Stored formula values • not recalculated', 'after':6})
        blocks.append(table or {'type':'p','text':'Empty worksheet'})
    _require(budget['text'] and all(
        path in seen for path in book.names if re.fullmatch(r'xl/worksheets/[^/]+[.]xml', path)))
    _require(all(path in budget['used'] for path in book.names
                 if re.fullmatch(r'xl/(?:drawings|media)/[^/]+', path)))
    return blocks
