"""Outlook MSG fixtures built in memory, without Outlook or real email."""
import base64
import hashlib
from io import BytesIO
from struct import pack, pack_into, unpack_from
import unittest

from pypdf import PdfReader
from reportlab.pdfgen.canvas import Canvas

from pilot.bridge import parse_eml, plan

FREE, END = 0xffffffff, 0xfffffffe


def compound(fields, size=512):
    """Write CFB with MiniFAT and regular streams, and DIFAT when required."""
    sectors, fat, mini, links, entries = [], [], bytearray(), [], [bytearray(128)]

    def store(data):
        start = len(sectors)
        for i in range(0, len(data), size):
            sectors.append(data[i:i+size].ljust(size, b'\0'))
            fat.append(len(sectors) if i+size < len(data) else END)
        return start if data else END

    def directory(folder):
        indexes = []
        for name, value in sorted(folder.items(), key=lambda item: (len(item[0]), item[0].upper())):
            indexes.append(len(entries))
            entry = bytearray(128)
            entries.append(entry)
            text = name.encode('utf-16le')
            entry[:len(text)] = text
            storage = isinstance(value, dict)
            pack_into('<HBBIII', entry, 64, len(text)+2, 1 if storage else 2, 1, FREE, FREE, FREE)
            if storage:
                pack_into('<I', entry, 76, directory(value))
            elif len(value) >= 4096:
                pack_into('<IQ', entry, 116, store(value), len(value))
            else:
                pack_into('<IQ', entry, 116, len(links) if value else END, len(value))
                for i in range(0, len(value), 64):
                    mini.extend(value[i:i+64].ljust(64, b'\0'))
                    links.append(len(links)+1 if i+64 < len(value) else END)

        def tree(ids):
            if not ids:
                return FREE
            mid = len(ids)//2
            pack_into('<II', entries[ids[mid]], 68, tree(ids[:mid]), tree(ids[mid+1:]))
            return ids[mid]
        return tree(indexes)

    root = entries[0]
    root[:20] = 'Root Entry'.encode('utf-16le')
    pack_into('<HBBIII', root, 64, 22, 5, 1, FREE, FREE, directory(fields))
    root[80:96] = bytes.fromhex('0b0d020000000000c000000000000046')
    pack_into('<IQ', root, 116, store(mini), len(mini))
    mini_at = store(pack(f'<{len(links)}I', *links))
    nmini = len(sectors) - mini_at if mini else 0
    dir_at = store(b''.join(entries))
    ndir = len(sectors) - dir_at
    nfat, ndifat, capacity = 1, 0, size//4
    while len(fat)+nfat+ndifat > nfat*capacity:
        nfat += 1
        ndifat = (max(0, nfat-109)+capacity-2)//(capacity-1)
    first = len(sectors)
    fat.extend([0xfffffffd]*nfat + [0xfffffffc]*ndifat)
    sectors.append(pack(f'<{len(fat)}I', *fat).ljust(size*nfat, b'\xff'))
    ids = list(range(first, first+nfat))
    for i in range(ndifat):
        start = 109+i*(capacity-1)
        block = ids[start:start+capacity-1]
        following = first+nfat+i+1 if i+1 < ndifat else END
        sectors.append(pack(f'<{len(block)}I', *block).ljust(size-4, b'\xff')+pack('<I', following))
    header = bytearray(size)
    header[:8] = bytes.fromhex('d0cf11e0a1b11ae1')
    pack_into('<5H', header, 24, 62, 3 if size == 512 else 4, 0xfffe, 9 if size == 512 else 12, 6)
    pack_into('<9I', header, 40, 0 if size == 512 else ndir, nfat, dir_at, 0,
              4096, mini_at, nmini, first+nfat if ndifat else END, ndifat)
    header[76:512] = pack(f'<{min(nfat, 109)}I', *ids[:109]).ljust(436, b'\xff')
    return bytes(header) + b''.join(sectors)


def properties(values, header=8, recipients=0, attachments=0):
    fields, data = {}, bytearray(header)
    if header >= 24:
        pack_into('<4I', data, 8, recipients, attachments, recipients, attachments)
    for tag, value in values.items():
        if isinstance(value, str):
            value = value.encode('utf-16le')
        if not isinstance(value, int):
            fields['__substg1.0_' + tag] = value
            value = len(value) + 2 if tag.endswith('001f') else len(value)
        data.extend(pack('<IIQ', int(tag, 16), 6, value))
    fields['__properties_version1.0'] = bytes(data)
    return fields


def invoice_pdf():
    output = BytesIO()
    pdf = Canvas(output, pagesize=(612, 792), invariant=1)
    for i, text in enumerate(['INVOICE', 'Invoice #SAMPLE-501', 'Window maintenance', 'Total CAD $24.30']):
        pdf.drawString(55, 710-i*25, text)
    pdf.save()
    return output.getvalue()


def file_part(data=None, method=1):
    return properties({'37050003': method, '3707001f': 'sample.pdf',
                       '370e001f': 'application/pdf', '37010102': invoice_pdf() if data is None else data})


def message(*parts, body='Please see the invoice.', html=None, nested=False):
    fields = {'001a001f': 'IPM.Note', '0037001f': 'Office correspondence' if nested else 'Invoice SAMPLE-501',
              '0c1a001f': 'Office', '5d01001f': 'office@example.invalid',
              '00390040': 134100000000000000, '1035001f': '<example@example.invalid>'}
    if body is not None:
        fields['1000001f'] = body
    if html is not None:
        fields['10130102'] = html.encode('utf8')
    folder = properties(fields, 24 if nested else 32, recipients=1, attachments=len(parts))
    folder['__recip_version1.0_#00000000'] = properties({
        '0c150003': 1, '3001001f': 'Accounts', '39fe001f': 'ap@example.invalid'})
    for i, part in enumerate(parts):
        folder[f'__attach_version1.0_#{i:08x}'] = part
    return folder


def attached(letter):
    return properties({'37050003': 5, '3701000d': letter})


class OutlookMessage(unittest.TestCase):
    def test_outlook_unicode_invoice_reaches_same_screen_and_planner(self):
        raw = compound(message(file_part(), body='Invoice attached. 建筑维修'))
        mail = parse_eml(raw)
        self.assertEqual(mail['flags'], [])
        self.assertEqual(mail['body'], 'Invoice attached. 建筑维修')
        self.assertEqual(mail['headers']['From'], 'Office <office@example.invalid>')
        self.assertEqual(mail['headers']['To'], 'Accounts <ap@example.invalid>')
        self.assertIn('2025', mail['headers']['Date'])
        part, = mail['attachments']
        data = base64.b64decode(part['base64'])
        self.assertEqual(data, invoice_pdf())
        self.assertEqual(part['sha'], hashlib.sha256(data).hexdigest())
        pdf = PdfReader(BytesIO(data), strict=True)
        page = dict(part=part['part'], id=1, page=1, text=pdf.pages[0].extract_text(),
                    sha=part['sha'], file=part['file'], image=False, ocr=False)
        self.assertEqual(plan(mail, [page], True)['status'], 'ready')

    def test_html_fallback_and_alternate_payment_warning(self):
        html = '<p>Earlier reply</p><script>hidden</script><img alt="Logo" src="https://example.invalid/">'
        mail = parse_eml(compound(message(file_part(), body=None, html=html)))
        self.assertEqual(mail['body'], 'Earlier reply\n[Logo]')
        mail = parse_eml(compound(message(file_part(), html='<b>Updated bank details</b>')))
        self.assertIn('bank', mail['flags'])

    def test_embedded_conversation_and_nested_evidence(self):
        body = message(nested=True, body='Earlier discussion')
        mail = parse_eml(compound(message(file_part(), attached(body))))
        self.assertEqual(mail['thread']['body'], 'Earlier discussion')
        self.assertEqual(len(mail['attachments']), 1)
        self.assertEqual(mail['flags'], [])
        extra = message(file_part(), nested=True)
        mail = parse_eml(compound(message(file_part(), attached(extra))))
        self.assertIn('unsupported', mail['flags'])

    def test_multi_sector_payload_roundtrip(self):
        pdf = b'%PDF-' + bytes(range(256))*900 + b'%%EOF'
        for size in (512, 4096):
            mail = parse_eml(compound(message(file_part(pdf)), size))
            self.assertEqual(base64.b64decode(mail['attachments'][0]['base64']), pdf)

    def test_invoice_over_header_fat_capacity(self):
        pdf = b'%PDF-' + b'a' * (7 * 1024**2) + b'%%EOF'
        raw = compound(message(file_part(pdf)))
        self.assertGreater(unpack_from('<I', raw, 72)[0], 0)
        self.assertEqual(parse_eml(raw)['attachments'][0]['sha'], hashlib.sha256(pdf).hexdigest())

    def test_invisible_or_missing_alternate_body_is_never_silently_omitted(self):
        empty = message(file_part(), body=None, html='<script>hidden</script>')
        self.assertIn('invalid', parse_eml(compound(empty))['flags'])
        lost = message(file_part(), html='Updated bank details')
        del lost['__substg1.0_10130102']
        with self.assertRaisesRegex(ValueError, '^invalid$'):
            parse_eml(compound(lost))

    def test_only_supported_local_attachments_and_readable_body(self):
        missing = message(file_part())
        del missing['__attach_version1.0_#00000000']
        for fields in (missing, message(file_part(b'')), message(file_part(), body=None),
                       message(file_part(method=7)), message(file_part(method=6)),
                       message(attached(message(attached(message(nested=True)), nested=True)))):
            with self.assertRaisesRegex(ValueError, '^invalid$'):
                parse_eml(compound(fields))
        damaged = parse_eml(compound(message(file_part(b'%PDF-truncated'))))
        self.assertIn('invalid', damaged['flags'])

    def test_corrupt_chain_or_duplicate_directory_entry_fails_without_output(self):
        raw = compound(message(file_part()))
        fat_at = (unpack_from('<I', raw, 76)[0]+1)*512
        dir_at = unpack_from('<I', raw, 48)[0]
        mini_at = unpack_from('<I', raw, 60)[0]
        for offset, value in [(fat_at+dir_at*4, dir_at), ((mini_at+1)*512, 0),
                              ((dir_at+1)*512+128+68, 1), (72, 0xfffffff0)]:
            damaged = bytearray(raw)
            pack_into('<I', damaged, offset, value)
            with self.assertRaisesRegex(ValueError, '^invalid$'):
                parse_eml(bytes(damaged))
