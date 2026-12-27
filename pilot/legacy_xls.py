"""Read passive BIFF8 records as in-memory nodes for the XLSX print layout.

There is no formula evaluator. Accept saved results and reject workbook
features that need a live link, a macro, or richer rendering than the grid.
"""
from decimal import Decimal
import re
from struct import pack, unpack_from
from xml.etree.ElementTree import Element, SubElement as add

if __package__:
    from .rich_layout import check, MAX_TEXT
    from .xlsx import parse_xlsx
else:
    from rich_layout import check, MAX_TEXT
    from xlsx import parse_xlsx


# Non-content metadata emitted by Office, Excel-compatible exporters and Calc.
# Unknown records are held. In particular there is no fallback for embedded
# objects, comments, graphs, macro sheets, conditional displays or FILEPASS.
_GLOBAL = {
    0x00e1, 0x00c1, 0x00e2, 0x005c, 0x0042, 0x0161, 0x01c0, 0x013d,
    0x009c, 0x003d, 0x0040, 0x008d, 0x000e, 0x01b7, 0x00da,
    0x0293, 0x0160, 0x008c, 0x01c1, 0x00ff, 0x0863, 0x0092, 0x005b,
    0x0162, 0x087c, 0x088c, 0x088e, 0x0894, 0x01ba,
}
_SHEET = {
    0x000c, 0x000f, 0x0011, 0x0010, 0x005f, 0x0080, 0x0081, 0x002a, 0x002b,
    0x0082, 0x0083, 0x0084, 0x0026, 0x0027, 0x0028, 0x0029, 0x00a1, 0x0055,
    0x0200, 0x023e, 0x001d, 0x0867, 0x020b, 0x00d7, 0x0041, 0x00a0,
    0x0099, 0x001a, 0x001b, 0x004d, 0x0051, 0x0201, 0x00be,
}


def _short(data, pos=0):
    return unpack_from('<H', data, pos)[0]


def _long(data, pos=0):
    return unpack_from('<I', data, pos)[0]


def _records(data, start, end, kind):
    check(start < end <= len(data))
    pos = start
    for index in range(50_000):
        code, size = unpack_from('<HH', data, pos)
        pos += 4
        check(size <= 8224 and pos + size <= end)
        payload = data[pos:pos+size]
        pos += size
        if index == 0:
            check(code == 0x809 and unpack_from('<HH', payload) == (0x600, kind))
        elif code in (0x0012, 0x0013, 0x0019, 0x0063, 0x00dd, 0x01af, 0x01bc):
            # Some writers emit explicit off/zero protection flags.
            check(payload == b'\0\0', 'unsupported')
        elif code == 0x0a:  # EOF
            check(not size)
            if kind == 5:
                yield code, pos
            else:
                check(not any(data[pos:end]))
            return
        else:
            yield code, payload
    raise ValueError('limit')


def _literal(value):
    # Prevent Excel XML escape notation in a binary string changing the text.
    return re.sub(r'_(?=x[0-9A-Fa-f]{4}_)', '_x005F_', value)


def _string(data, pos, short=False):
    count = data[pos] if short else _short(data, pos)
    pos += 1 if short else 2
    wide = data[pos]
    check(wide in (0, 1) and pos + 1 + count * (1 + wide) == len(data))
    return data[pos + 1:].decode('utf-16le' if wide else 'latin1')


def _shared(chunks):
    """SST continuation records have an encoding flag only within text."""
    block = 0
    pos = 0

    def take(n):
        nonlocal block, pos
        if pos == len(chunks[block]):
            block += 1
            pos = 0
        check(pos + n <= len(chunks[block]))
        pos += n
        return chunks[block][pos-n:pos]

    total, count = unpack_from('<II', take(8))
    check(count <= total <= 12000)
    result, chars = [], 0
    for _ in range(count):
        remaining = _short(take(2))
        width = take(1)[0]
        # Reject rich runs and phonetic overlays rather than discarding markings.
        check(width in (0, 1))
        chars += remaining
        check(chars <= MAX_TEXT)
        pieces = []
        while remaining:
            if pos == len(chunks[block]):
                width = take(1)[0]
                check(width in (0, 1))
            n = min(remaining, (len(chunks[block])-pos) // (width+1))
            check(n)
            pieces.append(take(n * (width+1)).decode('utf-16le' if width else 'latin1'))
            remaining -= n
        result.append(''.join(pieces))
    check(block == len(chunks)-1 and pos == len(chunks[block]))
    return result


def _point(row, col):
    check(0 <= row <= 65535 and 0 <= col <= 255)
    return (chr(64 + col // 26) if col >= 26 else '') + chr(65 + col % 26) + str(row+1)


def _rk(data, pos):
    packed = _long(data, pos)
    if packed & 2:
        number = unpack_from('<i', data, pos)[0] >> 2
    else:
        number = unpack_from('<d', pack('<II', 0, packed & ~3))[0]
    return str(Decimal(str(number)).scaleb(-2) if packed & 1 else number)


def _drawings(data, group=False):
    # Calc emits an empty drawing group and a single non-printing root shape
    # even for a plain worksheet. Do not allow another shape or any image.
    expected = ([0xf000, 0xf006, 0xf00b, 0xf11e] if group else
                [0xf002, 0xf008, 0xf003, 0xf004, 0xf009, 0xf00a])
    pos = 0
    for tag in expected:
        flags, actual, size = unpack_from('<HHI', data, pos)
        pos += 8
        check(actual == tag and pos + size <= len(data))
        if flags & 15 == 15:
            check(pos + size == len(data))
        else:
            pos += size
    check(pos == len(data))


class _Book:
    def __init__(self):
        self.parts = {}
        self.links = {}
        self.strings = []
        self.cells = self.text = self.merges = 0
        self.workbook = self.parts['xl/workbook.xml'] = Element('workbook')
        self.tabs = add(self.workbook, 'sheets')
        self.styles = self.parts['xl/styles.xml'] = Element('styleSheet')
        self.formats = add(self.styles, 'numFmts')
        self.fonts = add(self.styles, 'fonts')
        self.xfs = add(self.styles, 'cellXfs')

    @property
    def names(self):
        return self.parts.keys()

    def xml(self, path):
        return self.parts[path]

    def rels(self, path):
        return self.links

    def cell(self, rows, r, c, style, text, kind='n', formula=False):
        self.cells += 1
        self.text += len(text)
        check(self.cells <= 12000 and self.text <= MAX_TEXT and style < len(self.xfs))
        if r not in rows:
            rows[r] = Element('row', r=str(r+1))
        node = add(rows[r], 'c', r=_point(r, c), s=str(style), t=kind)
        if formula:
            add(node, 'f')  # Print the cached result notice. Never copy formula code.
        add(node, 'v').text = _literal(text)

    def font(self, data):
        if len(self.fonts) == 4:  # FONT index 4 is reserved.
            add(self.fonts, 'font')
        check(len(self.fonts) < 1024 and len(data) >= 16)
        size, flags, color, weight = unpack_from('<4H', data)
        check(not flags & 8 and color != 9)  # strikeout or white
        font = add(self.fonts, 'font')
        add(font, 'sz', val=str(size / 20))
        if flags & 2:
            add(font, 'i')
        if weight >= 600:
            add(font, 'b')
        if data[10]:
            add(font, 'u')

    def style(self, data):
        check(len(self.xfs) < 4096 and len(data) == 20)
        font, fmt = unpack_from('<HH', data)
        node = add(self.xfs, 'xf', fontId=str(font), numFmtId=str(fmt))
        align = {1: 'left', 2: 'center', 3: 'right'}.get(data[6] & 7)
        if align:
            add(node, 'alignment', horizontal=align)

    def sheet(self, stream, start, stop, title):
        rid = str(len(self.links)+1)
        path = self.links[rid] = 'xl/worksheets/sheet' + rid + '.xml'
        add(self.tabs, 'sheet', name=_literal(title), attrib={'{r}id': rid})
        root = self.parts[path] = Element('worksheet')
        cols = add(root, 'cols')
        grid = add(root, 'sheetData')
        merged = add(root, 'mergeCells')
        rows = {}
        for code, data in _records(stream, start, stop, 0x10):
            if code == 0x0208:  # ROW
                check(len(data) == 16 and not data[12] & 32 and _short(data, 6) & 0x7fff)
            elif code == 0x007d:  # COLINFO
                low, high, width, _, flags = unpack_from('<5H', data)
                check(len(cols) < 256 and low <= high <= 256 and width > 0 and not flags & 1)
                add(cols, 'col', min=str(low+1), max=str(high+1), width=str(width / 256))
            elif code == 0x0225:
                check(not _short(data) & 2)  # default hidden rows
            elif code == 0x000d:
                check(_short(data) != 0)  # manual recalculation
            elif code in (0x0014, 0x0015):
                check(not data or _string(data, 0) in ('', '&P', '&F'))
            elif code == 0x00ec:
                _drawings(data)
            elif code == 0x00e5:
                count = _short(data)
                self.merges += count
                check(self.merges <= 2000 and len(data) == count*8+2)
                for i in range(count):
                    top, bottom, left, right = unpack_from('<4H', data, 2 + i*8)
                    add(merged, 'mergeCell', ref=_point(top,left)+':'+_point(bottom,right))
            elif code == 0x00bd:  # MULRK
                r, first = unpack_from('<HH', data)
                last = _short(data, len(data)-2)
                check(first <= last <= 255 and len(data) == 6 + (last-first+1)*6)
                for col in range(first, last+1):
                    pos = 4+(col-first)*6
                    self.cell(rows, r, col, _short(data,pos), _rk(data,pos+2))
            elif code in (0x00fd, 0x027e, 0x0203, 0x0204, 0x0205, 0x0006):
                r, c, xf = unpack_from('<HHH', data)
                kind = 'n'
                if code == 0x00fd:  # LABELSST
                    check(len(data) == 10)
                    value, kind = self.strings[_long(data, 6)], 'str'
                elif code == 0x0204:  # LABEL
                    value, kind = _string(data, 6), 'str'
                elif code == 0x027e:  # RK
                    check(len(data) == 10)
                    value = _rk(data, 6)
                elif code == 0x0205:  # BOOLERR
                    check(len(data) == 8 and data[6] <= 1 and not data[7])
                    value, kind = str(data[6]), 'b'
                else:  # NUMBER or a formula with a cached numeric result
                    if code == 0x0006:
                        check(len(data) > 22 and _short(data, 20) == len(data)-22)
                        check(data[12:14] != b'\xff\xff')
                    else:
                        check(len(data) == 14)
                    value = str(unpack_from('<d', data, 6)[0])
                self.cell(rows, r, c, xf, value, kind, code == 0x0006)
            else:
                check(code in _SHEET, 'unsupported')
        grid.extend(rows[n] for n in sorted(rows))


def parse_xls(stream):
    book = _Book()
    tabs, sst = [], []
    previous = None
    for code, data in _records(stream, 0, len(stream), 5):
        if code == 0x0a:
            end = data
        elif code == 0x85:  # visible worksheet only
            check(len(tabs) < 20 and _short(data, 4) == 0)
            tabs.append((_long(data), _string(data, 6, True)))
        elif code == 0x22:
            check(_short(data) in (0, 1))
            add(book.workbook, 'workbookPr', date1904=str(_short(data)))
        elif code == 0x31:
            book.font(data)
        elif code == 0x41e:
            fmt = _string(data, 2)
            check(len(book.formats) < 4096 and len(fmt) <= 256)
            add(book.formats, 'numFmt', numFmtId=str(_short(data)), formatCode=fmt)
        elif code == 0xe0:
            book.style(data)
        elif code == 0xfc:  # SST
            check(not sst)
            sst = [data]
        elif code == 0x3c:
            check(sst and previous in (0xfc, 0x3c))
            sst.append(data)
        elif code == 0x1ae:  # SUPBOOK marker for references within this file
            check(len(data) == 4 and _short(data, 2) == 0x0401)
        elif code == 0x17:
            check(len(data) == 2+6*_short(data))
            check(all(_short(data, off) == 0 for off in range(2, len(data), 6)))
        elif code == 0xeb:
            _drawings(data, True)
        else:
            check(code in _GLOBAL, 'unsupported')
        previous = code
    check(tabs)
    if sst:
        book.strings = _shared(sst)
    # Validate physical boundaries independently of workbook tab order.
    starts = sorted(offset for offset, _ in tabs)
    check(len(set(starts)) == len(tabs) and starts[0] == end)
    ends = dict(zip(starts, starts[1:] + [len(stream)]))
    for offset, title in tabs:
        book.sheet(stream, offset, ends[offset], title)
    return parse_xlsx(book)
