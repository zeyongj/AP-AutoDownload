"""Synthetic Word 97 and BIFF8 streams, from CFB through marked review PDF."""
from hashlib import sha256
from pathlib import Path
from struct import pack, pack_into
from tempfile import TemporaryDirectory
import unittest

from documents import make_review_copy
from pilot.bridge import parse_eml
from pilot.office import convert, kind
from test_documents import attach, message
from test_global_express import checked
from test_outlook_msg import compound


def word(*, body='Repairs\x07$125.75\x07\x07\r', table=1, extra=None):
    """CLX references two discontiguous text pieces, with an unused old draft."""
    title = b'Invoice DEMO-190\r'
    wide = body.encode('utf-16le')
    length = len(title) + len(wide)//2
    stream = bytearray(4096)
    pack_into('<HH', stream, 0, 0xa5ec, 0xc1)
    pack_into('<H', stream, 10, table << 9)
    pack_into('<II', stream, 24, 1024, 2048+len(wide))
    pack_into('<H', stream, 32, 14)
    pack_into('<HI', stream, 62, 22, len(stream))
    pack_into('<I', stream, 76, length)
    pack_into('<H', stream, 152, 93)
    stream[1024:1024+len(title)] = title
    stream[1500:1506] = b'OLD999'
    stream[2048:2048+len(wide)] = wide
    pieces = (pack('<III', 0, len(title), length) +
              pack('<HIH', 0, 0x40000000 | (1024*2), 0) + pack('<HIH', 0, 2048, 0))
    clx = pack('<BI', 2, len(pieces)) + pieces
    pack_into('<II', stream, 154+8*33, 0, len(clx))
    return compound({'WordDocument': bytes(stream), f'{table}Table': clx, **(extra or {})})


def record(tag, data=b''):
    return pack('<HH', tag, len(data)) + data


def workbook(*, hidden=False, extra=b''):
    """Two worksheets in a different physical order than their visible tabs."""
    def start(kind):
        return record(0x809, pack('<HH', 0x600, kind)+bytes(12))

    def tab(name, offset):
        return record(0x85, pack('<IHBB', offset, int(hidden), len(name), 0) + name)

    end = record(0x0a)
    header = (start(5) + record(0x31, pack('<4H', 200, 0, 0x7fff, 400)+bytes(8)) +
              record(0xe0, pack('<HH', 0, 2)+bytes(16)) +
              record(0xfc, pack('<IIHB', 1, 1, 6, 0)+b'Sup') + record(0x3c, b'\0ply'))
    # FORMULA has a saved numeric value and a ptgNum token.
    cached = pack('<HHHd6xHBd', 0, 0, 0, 100.50, 9, 0x1f, 100.50)
    labour = start(0x10) + record(0x06, cached) + end
    materials = (start(0x10) + record(0xfd, pack('<HHHI', 0, 0, 0, 0)) +
                 record(0x27e, pack('<HHHI', 0, 1, 0, (2525 << 2) | 3)) + extra + end)
    first = len(header + tab(b'Materials', 0) + tab(b'Labour', 0) + end)
    stream = (header + tab(b'Materials', first+len(labour)) + tab(b'Labour', first) +
              end + labour + materials)
    return compound({'Workbook': stream})


def packet(schedule):
    msg = message('Please see the attached breakdown.', subject='Invoice DEMO-190')
    attach(msg, schedule, 'Schedule.XLS', 'application/octet-stream')
    attach(msg, word(), 'Invoice.DOC', 'application/msword')
    msg.set_boundary('synthetic-office-190')
    return msg.as_bytes()


class BinaryOffice(unittest.TestCase):
    def test_piece_table_reads_only_current_text_in_both_encodings(self):
        self.assertEqual(kind('file', 'application/msword'), 'doc')
        for table in (0, 1):
            with self.subTest(table=table):
                pages = convert(word(table=table, body='维修\r\fSecond page\r'), 'doc')['pages']
                self.assertEqual(len(pages), 2)
                self.assertIn('DEMO-190', pages[0]['text'])
                self.assertIn('维修', pages[0]['text'])
                self.assertIn('Second page', pages[1]['text'])
                self.assertNotIn('OLD999', str(pages))

    def test_xls_preserves_tab_order_continued_strings_scaled_amounts_and_cache_notice(self):
        self.assertEqual(kind('file', 'application/vnd.ms-excel'), 'xls')
        first, second = convert(workbook(), 'xls')['pages']
        for text in ('Materials', 'Supply', '25.25'):
            self.assertIn(text, first['text'])
        for text in ('Labour', '100.50', 'not recalculated'):
            self.assertIn(text, second['text'])

    def test_global_copy_invoice_first_both_worksheets_then_email(self):
        raw = packet(workbook())
        mail = parse_eml(raw)
        self.assertFalse(mail['flags'])
        self.assertEqual([a['office']['format'] for a in mail['attachments']], ['xls', 'doc'])
        self.assertEqual(mail['attachments'][1]['sha'], sha256(word()).hexdigest())
        with TemporaryDirectory() as folder:
            data, count, screen = make_review_copy(raw, Path(folder))
        self.assertEqual(count, 4)
        reader = checked(data)
        self.assertEqual(len(reader.pages), 4)
        for page, marker in zip(reader.pages, ('$125.75', '25.25', '100.50', 'attached breakdown')):
            self.assertIn(marker, page.extract_text())
            self.assertIn(marker, '\n'.join(screen))
        self.assertNotIn('OLD999', '\n'.join(screen))

    def test_unrepresentable_content_does_not_produce_a_partial_copy(self):
        for data, fmt in ((word(body='Text\x13FIELD\r'), 'doc'),
                          (word(extra={'Macros': {'VBA': b'placeholder'}}), 'doc'),
                          (word()[:-512], 'doc'), (workbook(hidden=True), 'xls'),
                          (workbook(extra=record(0x5d)), 'xls'), (word(), 'xls')):
            with self.subTest(fmt=fmt, length=len(data)), self.assertRaisesRegex(ValueError, 'office'):
                convert(data, fmt)
        raw = packet(workbook(hidden=True))
        self.assertIn('office', parse_eml(raw)['flags'])
        with TemporaryDirectory() as folder, self.assertRaises(ValueError):
            make_review_copy(raw, Path(folder))
