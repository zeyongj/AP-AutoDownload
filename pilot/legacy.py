"""Passive, bounded Word 97–2003 reader for the shared Office layout.

Read the active text pieces only. A binary document is not a plain text
file: unreferenced bytes can include earlier versions or unrelated data.
Never invoke Office, follow links or execute fields.
"""
import re
from struct import unpack_from

if __package__:
    from .outlook_msg import _compound
    from .rich_layout import MAX_TEXT, check
    from .legacy_xls import parse_xls
else:
    from outlook_msg import _compound
    from rich_layout import MAX_TEXT, check
    from legacy_xls import parse_xls


_METADATA = {'\x01compobj', '\x01ole', '\x05summaryinformation', '\x05documentsummaryinformation'}


def _u16(data, offset):
    return unpack_from('<H', data, offset)[0]


def _u32(data, offset):
    return unpack_from('<I', data, offset)[0]


def _read(data, start, length):
    check(0 <= start <= start + length <= len(data))
    return data[start:start + length]


def _pieces(text, clx, length, start):
    # CLX may begin with formatting runs. A single PlcPcd must follow them.
    pos = 0
    while pos < len(clx) and clx[pos] == 1:
        pos += 3 + _u16(clx, pos + 1)
    check(clx[pos] == 2)
    n = _u32(clx, pos + 1)
    check(pos + 5 + n == len(clx) and n % 12 == 4 and 16 <= n <= 12 * 8192 + 4)
    count = (n - 4) // 12
    cp = unpack_from(f'<{count + 1}I', clx, pos + 5)
    check(cp[0] == 0 and cp[-1] == length)
    descriptors = pos + 5 + 4 * (count + 1)
    decoded = []
    for i in range(count):
        size = cp[i + 1] - cp[i]
        fc = _u32(clx, descriptors + 8 * i + 2)
        check(size > 0 and fc < 0x80000000)
        if fc & 0x40000000:
            # Compressed pieces carry a doubled byte position. Word uses
            # the single-byte Western character mapping, not the system locale.
            offset = (fc & 0x3fffffff) // 2
            check(fc % 2 == 0 and offset >= start)
            decoded.append(_read(text, offset, size).decode('cp1252'))
        else:
            check(fc >= start)
            decoded.append(_read(text, fc, 2 * size).decode('utf-16le'))
    return ''.join(decoded)


def _check_character_runs(doc, bte):
    # Reject hidden text, revisions and strike-through instead of losing a
    # deletion or printing a hidden amount as if it were active.
    if not bte:
        return
    check(len(bte) % 8 == 4 and 12 <= len(bte) <= 8 * 4096 + 4)
    n = (len(bte) - 4) // 8
    for i in range(n):
        offset = _u32(bte, 4 * (n + 1 + i)) * 512
        page = _read(doc, offset, 512)
        runs = page[-1]
        check(1 <= runs <= 101)
        for addr in set(page[4 * (runs + 1):4 * (runs + 1) + runs]) - {0}:
            p = addr * 2
            props = _read(page, p + 1, page[p])
            pos = 0
            while pos < len(props):
                op = _u16(props, pos)
                pos += 2
                size = (1, 1, 2, 4, 2, 2, None, 3)[op >> 13]
                if size is None:
                    size = props[pos]
                    pos += 1
                value = _read(props, pos, size)
                if op in (0x0800, 0x0801, 0x0802, 0x083c, 0x0837, 0x2a53, 0x0818):
                    check(value == b'\0', 'unsupported')
                pos += size


def _doc_blocks(text):
    # Reject field codes, images, references and object placeholders. Only
    # regular cells (BEL terminator) and rows (extra BEL) are represented.
    check(not re.search(r'[\x00-\x06\x08\x0e-\x1d\x7f\u202a-\u202e\u2066-\u2069]', text),
          'unsupported')
    text = text.replace('\x0b', '\n').replace('\x1e', '\u2011').replace('\x1f', '')
    check(text.count('\x07') <= 14_000 and text.count('\r') <= 5_000)
    blocks = []
    for page in text.split('\x0c'):
        if blocks and blocks[-1]['type'] != 'break':
            blocks.append(dict(type='break'))
        for paragraph in page.split('\r'):
            if not paragraph.strip():
                continue
            parts = paragraph.split('\x07\x07')
            if len(parts) > 1:
                rows = []
                for row in parts[:-1]:
                    values = row.split('\x07')
                    check(1 <= len(values) <= 24 and all(value.strip() for value in values))
                    check(not rows or len(values) == len(rows[0]))
                    rows.append([dict(text=v, align='right' if re.fullmatch(
                        r'[A-Za-z$£€¥ ()+\-]*\d[\d.,%)]*', v.strip()) else 'left') for v in values])
                blocks.append(dict(type='table', rows=rows, border=True))
            value = parts[-1].strip()
            check('\x07' not in value)
            if value:
                title = not blocks and len(value) <= 96
                blocks.append(dict(type='p', text=value, bold=title, size=15 if title else 10))
            check(len(blocks) <= 5000)
    check(blocks)
    return blocks


def _doc(streams):
    doc = streams['worddocument']
    magic, version = unpack_from('<2H', doc)
    check(magic == 0xa5ec and version in (0xc1, 0xd9, 0x101, 0x10c, 0x112), 'unsupported')
    flags = _u16(doc, 10)
    check(not (flags & 0x8100), 'unsupported')  # still protected
    table_name = '1table' if flags & 0x0200 else '0table'
    check(streams.keys() <= {'worddocument', table_name})
    table = streams[table_name]
    check(_u16(doc, 32) == 14 and _u16(doc, 62) == 22)
    length = _u32(doc, 76)
    # Footnotes, headers, annotations, endnotes and textboxes cannot be
    # silently excluded or mistaken for text in the main story.
    check(0 < length <= MAX_TEXT and not any(doc[80:108]), 'unsupported')
    pairs = _u16(doc, 152)
    start = _u32(doc, 24)
    check(34 <= pairs <= 256 and 154 + 8 * pairs <= start <= len(doc))
    check(0 < _u32(doc, 64) <= len(doc))

    def section(i):
        offset, size = unpack_from('<II', doc, 154 + i * 8)
        return _read(table, offset, size) if size else b''

    _check_character_runs(doc, section(12))
    # Drawing anchors in either main or header story need a full Word renderer.
    check(not any(section(i) for i in (40, 41) if i < pairs), 'unsupported')
    text = _pieces(doc, section(33), length, start)
    check(text.endswith(('\r', '\x07\x07')))
    return _doc_blocks(text)


def parse_legacy(data, fmt):
    streams = _compound(data)
    # A macro project, embedded object, linked payload or protected package
    # must never be converted as just the visible text stream.
    for key in list(streams):
        if key in _METADATA:
            check(isinstance(streams.pop(key), bytes))
        elif key in ('data', 'objectpool') and not streams[key]:
            del streams[key]
    check(all(isinstance(value, bytes) for value in streams.values()))
    if fmt == 'doc':
        return _doc(streams)
    check(fmt == 'xls' and streams.keys() == {'workbook'})
    return parse_xls(streams['workbook'])
