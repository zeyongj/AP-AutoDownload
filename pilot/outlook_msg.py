"""Read ordinary Outlook Unicode MSG files in memory, without Outlook or COM.

Only mail with a readable body and self-contained attachment bytes is eligible.
The result goes through the same MIME, screening and document checks as EML.
"""
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from email.parser import HeaderParser
from email.utils import format_datetime, formataddr
import re
from struct import unpack_from

_MAGIC = bytes.fromhex('d0cf11e0a1b11ae1')
_FREE, _END, _FAT, _DIFAT = 0xffffffff, 0xfffffffe, 0xfffffffd, 0xfffffffc
_MAX_FILE = 32 * 1024**2
_MAX_DIRECTORY = 16384
_MAX_PARTS = 60


def _require(ok):
    if not ok:
        raise ValueError('invalid')


def _u32(data, offset):
    return unpack_from('<I', data, offset)[0]


def _compound(raw):
    """Read a bounded CFB v3 or v4 directory. Reject aliases and chain cycles."""
    _require(512 <= len(raw) <= _MAX_FILE and raw[:8] == _MAGIC)
    version, order, shift, mini_shift = unpack_from('<4H', raw, 26)
    _require((version, shift) in ((3, 9), (4, 12)) and order == 0xfffe and mini_shift == 6)
    size = 1 << shift
    count = len(raw) // size - 1
    _require(count > 0 and len(raw) % size == 0 and _u32(raw, 56) == 4096)
    occupied = bytearray(count)

    def sector(index):
        _require(index < count and not occupied[index])
        occupied[index] = 1
        return raw[(index+1)*size:(index+2)*size]

    # A large MSG can extend its list of FAT sectors past the header's 109.
    nfat, difat, ndifat = _u32(raw, 44), _u32(raw, 68), _u32(raw, 72)
    # At 32 MiB a v3 file needs at most 512 FAT sectors and four DIFAT
    # sectors. Set that limit before expanding any directory of sector IDs.
    capacity = size//4
    _require(0 < nfat <= min(count, _MAX_FILE//size//capacity))
    _require(ndifat == (max(nfat-109, 0) + capacity-2)//(capacity-1))
    fat_ids = list(unpack_from('<109I', raw, 76))
    difat_ids = []
    for _ in range(ndifat):
        difat_ids.append(difat)
        block = sector(difat)
        fat_ids.extend(unpack_from(f'<{size//4-1}I', block))
        difat = _u32(block, size-4)
    _require(difat in (_END, _FREE) and nfat <= len(fat_ids))
    fat_ids = fat_ids[:nfat]
    fat = b''.join(sector(i) for i in fat_ids)
    _require(len(fat) >= 4 * count and all(_u32(fat, 4*i) == _FAT for i in fat_ids))
    _require(all(_u32(fat, 4*i) == _DIFAT for i in difat_ids))

    def chain(start, length, *, mini=False):
        # The v3 directory has no byte count. Every other stream has an exact
        # number of sectors. Bound the directory before traversing its tree.
        unit, table = (64, mini_fat) if mini else (size, fat)
        limit = min(_MAX_DIRECTORY * 128, len(raw)) if length is None else length
        _require(0 <= limit <= len(raw) and (limit or start in (_END, _FREE, 0)))
        if limit == 0:
            return b''
        data = bytearray()
        index = start
        while index != _END:
            _require(len(data) < limit and (index+1)*4 <= len(table))
            if mini:
                _require(index < len(mini_used) and not mini_used[index])
                mini_used[index] = 1
                data.extend(mini_stream[index*64:(index+1)*64])
            else:
                data.extend(sector(index))
            index = _u32(table, 4*index)
        if length is not None:
            _require(length <= len(data) < length + unit)
            del data[length:]
        return data

    directory = chain(_u32(raw, 48), None)
    _require(directory and directory[66] == 5)
    if version == 4:
        _require(len(directory) == size * _u32(raw, 40))
    mini_fat = chain(_u32(raw, 60), size * _u32(raw, 64))
    mini_stream = chain(_u32(directory, 116), unpack_from('<Q', directory, 120)[0])
    mini_used = bytearray(len(mini_stream) // 64)

    # Traverse sibling trees iteratively. Each entry must have one owner.
    root = {}
    pending = [(_u32(directory, 76), root, 0)]
    seen = {0}
    while pending:
        index, folder, depth = pending.pop()
        if index == _FREE:
            continue
        _require(depth <= 8 and index < len(directory)//128 and index not in seen)
        seen.add(index)
        entry = directory[index*128:(index+1)*128]
        length, kind = unpack_from('<HB', entry, 64)
        _require(2 < length <= 64 and length % 2 == 0 and entry[length-2:length] == b'\0\0')
        name = entry[:length-2].decode('utf-16le').lower()
        _require('\0' not in name and name not in folder)
        left, right, child = unpack_from('<III', entry, 68)
        pending.extend(((left, folder, depth), (right, folder, depth)))
        if kind == 1:
            folder[name] = {}
            pending.append((child, folder[name], depth+1))
        else:
            _require(kind == 2 and child == _FREE)
            start, length = unpack_from('<IQ', entry, 116)
            folder[name] = bytes(chain(start, length, mini=length < 4096))
    _require(all(i in seen or not directory[i*128+66] for i in range(len(directory)//128)))
    return root


def _props(folder, header):
    data = folder['__properties_version1.0']
    _require(len(data) >= header and (len(data)-header) % 16 == 0)
    result = {}
    for offset in range(header, len(data), 16):
        tag, _, value = unpack_from('<IIQ', data, offset)
        _require(tag not in result)
        result[tag] = value
    return result


def _value(folder, tag, limit):
    raw = folder.get('__substg1.0_' + tag, b'')
    _require(isinstance(raw, bytes) and len(raw) <= limit)
    return raw


def _decode(raw, codepage):
    if raw.startswith((b'\xff\xfe', b'\xfe\xff')):
        return raw.decode('utf-16')
    if raw.startswith(b'\xef\xbb\xbf'):
        return raw.decode('utf-8-sig')
    if not codepage:
        try:
            return raw.decode('utf-8')
        except UnicodeDecodeError:
            codepage = 1252
    codec = {1200: 'utf-16le', 1201: 'utf-16be', 65001: 'utf-8', 20127: 'ascii',
             28591: 'latin-1', 54936: 'gb18030'}.get(codepage, f'cp{codepage}')
    return raw.decode(codec)


def _message(folder, remaining, *, nested=False):
    props = _props(folder, 24 if nested else 32)
    page = props.get(0x3ffd0003, 0) & 0xffffffff

    def text(key, part=folder, limit=20000):
        wide = _value(part, key+'001f', 2*limit + 2)
        value = wide.decode('utf-16le') if wide else _decode(_value(part, key+'001e', 2*limit), page)
        value = value.rstrip('\0')
        _require(len(value) <= limit and '\0' not in value)
        return value

    _require(text('001a').casefold() == 'ipm.note')
    attachments, recipients = [], []
    for name, part in sorted(folder.items()):
        if name.startswith(('__attach', '__recip')):
            _require(isinstance(part, dict) and re.fullmatch(r'__(attach|recip)_version1\.0_#[0-9a-f]{8}', name))
            (attachments if name.startswith('__attach') else recipients).append(part)
    expected = unpack_from('<II', folder['__properties_version1.0'], 16)
    _require(expected == (len(recipients), len(attachments)) and len(recipients) <= 512)
    remaining[0] -= len(attachments)
    _require(remaining[0] >= 0)

    mail = EmailMessage()
    original = HeaderParser().parsestr(text('007d', limit=256000), headersonly=True)

    def address(display, addr):
        return formataddr((display, addr)) if '@' in addr else display or addr

    def recipients_for(kind):
        values = []
        for person in recipients:
            if _props(person, 8).get(0x0c150003, 0) & 0xffffffff == kind:
                values.append(address(text('3001', person), text('39fe', person) or text('3003', person)))
        return ', '.join(values)

    sender = text('5d02') or text('5d01') or text('0065') or text('0c1f')
    date = ''
    stamp = props.get(0x00390040) or props.get(0x0e060040)
    if stamp:
        date = format_datetime(datetime(1601, 1, 1, tzinfo=timezone.utc) + timedelta(microseconds=stamp//10))
    fields = {
        'Subject': text('0037'), 'Message-ID': text('1035'),
        'From': address(text('0042') or text('0c1a'), sender),
        'To': recipients_for(1) or text('0e04'), 'Cc': recipients_for(2) or text('0e03'),
        'Date': date,
    }
    for name, fallback in fields.items():
        value = fallback if name == 'Subject' and fallback else original.get(name) or fallback
        if value:
            _require(len(value) <= 20000)
            mail[name] = ' '.join(value.splitlines())

    for tag in (0x1000001f, 0x1000001e, 0x1013001f, 0x1013001e, 0x10130102):
        if props.get(tag, 0) & 0xffffffff > 2:
            _require(f'__substg1.0_{tag:08x}' in folder)
    plain = text('1000', limit=180000)
    rich = text('1013', limit=2_000_000)
    binary = _value(folder, '10130102', 4_000_000)
    if binary:
        _require(not rich)
        rich = _decode(binary, props.get(0x3fde0003, page) & 0xffffffff).rstrip('\0')
        _require('\0' not in rich and len(rich) <= 2_000_000)
    _require(plain.strip() or rich.strip())  # RTF-only messages cannot be screened.
    if plain.strip():
        mail.set_content(plain, cte='8bit')
        if rich:
            mail.add_alternative(rich, subtype='html', cte='8bit')
    else:
        mail.set_content(rich, subtype='html', cte='8bit')

    # Each scope may contain at most one attached message, one level deep.
    has_embedded = False
    for part in attachments:
        attributes = _props(part, 8)
        method = attributes[0x37050003] & 0xffffffff
        name = text('3707', part) or text('3704', part) or text('3001', part)
        embedded = part.get('__substg1.0_3701000d')
        data = _value(part, '37010102', _MAX_FILE)
        if method == 5:
            _require(not nested and not has_embedded and not data and isinstance(embedded, dict))
            has_embedded = True
            mail.add_attachment(_message(embedded, remaining, nested=True), filename=name or 'attached.eml')
            continue
        # Linked, cloud and OLE attachments have no self-contained document.
        _require(method == 1 and data and embedded is None)
        _require(len(data) == (attributes[0x37010102] & 0xffffffff))
        mime = text('370e', part).partition(';')[0].strip().lower()
        if not re.fullmatch(r'[a-z0-9.+-]+/[a-z0-9.+-]+', mime):
            mime = 'application/octet-stream'
        cid = text('3712', part).strip('<>')
        inline = mime.startswith('image/') and cid and ('cid:'+cid in rich or '[cid:'+cid+']' in plain)
        major, minor = mime.split('/')
        mail.add_attachment(data, maintype=major, subtype=minor, cte='binary',
                            disposition='inline' if inline else 'attachment',
                            filename=name or 'attachment', cid=f'<{cid}>' if cid else None)
    return mail


def parse_msg(raw):
    """Only materialize a single locally attached conversation."""
    return _message(_compound(raw), [_MAX_PARTS])
