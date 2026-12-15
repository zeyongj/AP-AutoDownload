"""Rebuild fictional EML examples 7–20 from scratch with no external files.

Run with Python 3.12 and this project's requirements. Output is deterministic
for a given toolchain. No real mail, contacts, fonts or payment data are used.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from email import policy
from email.message import EmailMessage
from io import BytesIO
from pathlib import Path
import wave

from reportlab.pdfgen.canvas import Canvas


ROOT = Path(__file__).resolve().parents[1]
BUYER = 'Fernridge Property Group'
VENDOR = 'Asterfield Mechanical'
SITE = 'Silverleaf Court'
INK, GREEN, MUTED, RULE = '#173549', '#116C5B', '#516E7C', '#D6E3E6'


def document(vendor, kind, code, *, rows, currency='CAD', tax='0.00',
             site=SITE, notes=(), pages='1 of 1', date='2026-12-09'):
    """A one-page source document. Simulate a missing continuation with pages."""
    stream = BytesIO()
    c = Canvas(stream, pagesize=(612, 792), invariant=1, pageCompression=0)
    c.setTitle(f'{kind} {code} | Fictional training copy')
    c.setAuthor('Auto Download fixtures')
    c.setCreator('tools/build_examples.py')

    def text(x, y, value, size=11, color=INK, bold=False, right=False):
        font = 'Helvetica-Bold' if bold else 'Helvetica'
        c.setFillColor(color)
        c.setFont(font, size)
        draw = c.drawRightString if right else c.drawString
        draw(x, y, value)

    def line(y):
        c.setStrokeColor(RULE)
        c.line(44, y, 568, y)

    text(44, 746, 'AUTO DOWNLOAD    /    TRAINING FILE', 10, GREEN, True)
    text(568, 746, f'Page {pages}', 10, MUTED, right=True)
    line(729)
    text(44, 674, f'{kind} {code}', 26, bold=True)
    text(44, 632, f'Vendor: {vendor}', 13, GREEN, True)
    text(44, 606, f'Bill to: {BUYER}')
    text(44, 584, f'Property: {site}')
    text(44, 562, f'Date: {date}')
    c.setFillColor(INK)
    c.rect(44, 492, 524, 32, fill=1, stroke=0)
    text(57, 504, 'DESCRIPTION', 9, '#FFFFFF', True)
    text(555, 504, f'AMOUNT ({currency})', 9, '#FFFFFF', True, right=True)
    subtotal = Decimal('0.00')
    for i, (item, amount) in enumerate(rows):
        charge = Decimal(amount)
        subtotal += charge
        y = 462 - 34 * i
        text(57, y, item)
        text(555, y, f'{charge:,.2f}', right=True)
        line(y-12)
    if kind == 'INVOICE':
        text(555, 338, f'Subtotal   {currency} {subtotal:,.2f}', 11, MUTED, right=True)
        text(555, 315, f'Tax   {currency} {Decimal(tax):,.2f}', 11, MUTED, right=True)
    label = {'INVOICE': 'Invoice total', 'CREDIT NOTE': 'Credit issued',
             'STATEMENT': 'Closing balance', 'SERVICE ORDER': 'Approved work value'}[kind]
    c.setFillColor('#E9F6F0')
    c.rect(44, 250, 524, 45, fill=1, stroke=0)
    text(555, 267, f'{label}   {currency} {subtotal + Decimal(tax):,.2f}',
         14, GREEN, True, right=True)
    if notes:
        text(44, 202, 'NOTES', 10, MUTED, True)
        for i, note in enumerate(notes):
            text(44, 178 - i * 19, note)
    line(76)
    text(44, 55, 'FICTIONAL SAMPLE    /    NO PAYMENT TO BE MADE', 9, '#9D5125', True)
    text(568, 55, code, 9, MUTED, right=True)
    c.showPage()
    c.save()
    return stream.getvalue()


def tone():
    """A 250 ms 500 Hz triangle tone. No recording or speech."""
    stream = BytesIO()
    with wave.open(stream, 'wb') as audio:
        audio.setparams((1, 1, 8000, 0, 'NONE', 'not compressed'))
        audio.writeframes(bytes(128 + (abs(i % 16 - 8) - 4) * 5 for i in range(2000)))
    return stream.getvalue()


def fixture(number, sender, subject, body, *attachments):
    msg = EmailMessage(policy=policy.SMTP)
    msg['Subject'] = subject
    msg['From'] = f'{sender} <billing@{sender.split()[0].lower()}.invalid>'
    msg['To'] = 'AP training <ap@example.invalid>'
    msg['Date'] = datetime(2026, 12, 11, 8, number, tzinfo=timezone(timedelta(hours=-8)))
    msg['Message-ID'] = f'<fixture-{number}@example.invalid>'
    msg.set_content(body + '\n\nFictional training copy. No transaction will take place.\n')
    for name, payload in attachments:
        main, sub = ('audio', 'wav') if name.endswith('.wav') else ('application', 'pdf')
        msg.add_attachment(payload, maintype=main, subtype=sub, filename=name)
    if attachments:
        msg.set_boundary(f'auto-download-fixture-{number}')
    return msg.as_bytes()


def build():
    """Return {relative name: complete EML bytes}, ordered by scenario number."""
    files = {}

    def add(n, slug, *args):
        files[f'{n}-{slug}.eml'] = fixture(n, *args)

    nord, alpine, harbor = 'Northvale Plumbing', 'Alpenwood Supply', 'Harborpath Electric'
    order = document(nord, 'SERVICE ORDER', 'WO-143', notes=['For invoice 000817.'],
                     rows=[('Replace pressure valve, labour and materials', '1000')], date='2026-12-07')
    cad = document(nord, 'INVOICE', '000817', notes=['Service order WO-143'],
                   rows=[('Pressure valve', '640'), ('Installation', '360')], tax='50')
    add(7, 'work-order-first', nord, 'Silverleaf Court | Service call WO-143',
        'The signed service order is first. The second file is the bill for that visit.',
        ('WO-143.pdf', order), ('000817.pdf', cad))
    eur = document(alpine, 'INVOICE', '000817', rows=[('Replacement sensors', '450')], currency='EUR')
    add(8, 'other-vendor', alpine, 'Sensors for Silverleaf Court | EUR',
        'Please record our bill in EUR. Our customer reference is 000817.', ('000817.pdf', eur))

    def usd(no, area, cost):
        return document(harbor, 'INVOICE', no, currency='USD', site='Westwind Annex',
                        rows=[(f'Lighting inspection, {area}', cost)])

    add(9, 'same-name', harbor, 'Westwind Annex | Two lighting bills',
        'Both attachments are named billing.pdf. Each is a separate service call.',
        ('billing.pdf', usd('HE-301', 'lobby', '320')), ('billing.pdf', usd('HE-302', 'garage', '280')))

    def service(labour, tax):
        return document(VENDOR, 'INVOICE', 'AM-0058',
                        rows=[('Fan belt', '120'), ('Replacement labour', labour)], tax=tax)

    original = service('230', '17.50')
    add(10, 'original', VENDOR, 'Fan belt replacement | AM-0058',
        'Please find the bill for the rooftop fan repair.', ('AM-0058.pdf', original))
    add(11, 'resend', VENDOR, 'Following up on AM-0058',
        'When can we expect payment? The same bill is enclosed for reference.',
        ('December copy.pdf', original))
    add(12, 'revision', VENDOR, 'Corrected labour charge | AM-0058',
        'The labour charge changed. Please reconcile this correction against the earlier copy.',
        ('AM-0058-revised.pdf', service('260', '19')))
    bank = document(harbor, 'INVOICE', 'HE-305', rows=[('Lamp replacement', '160')],
                    notes=['Updated bank details require independent verification.',
                           'No account details are included in this example.'])
    add(13, 'remittance-change', harbor, 'Silverleaf Court | HE-305',
        'Our service report is included in the invoice notes.', ('HE-305.pdf', bank))
    add(14, 'body-only', 'Bayrush Services', '物业保洁费单据 BK-0088',
        '您好，费用明细如下。\n\n发票号码：BK-0088\n供应商：青溪示例保洁公司\n'
        '购方：澄湾示例物业公司\n物业：澄湾苑\n开票日期：2026-12-09\n'
        '项目：公共区域保洁\n价税合计：人民币 688.00\n\n虚构单据，仅供本地测试。')
    ambiguous = document(nord, 'SERVICE ORDER', 'WO-992', rows=[('Drain inspection', '95')],
                         notes=['The invoice reference was omitted.'])
    add(15, 'unassigned-order', nord, 'Service records | Drains',
        'Two bills and one work order are attached. Please confirm which call it belongs to.',
        ('NP-314.pdf', document(nord, 'INVOICE', 'NP-314', rows=[('Drain cleaning', '180')])),
        ('NP-315.pdf', document(nord, 'INVOICE', 'NP-315', rows=[('Drain repair', '225')])),
        ('WO-992.pdf', ambiguous))
    statement = document(VENDOR, 'STATEMENT', 'ST-104', date='2026-12-10',
                         rows=[('Opening balance', '0'), ('Invoice AM-0062', '210'),
                               ('Invoice AM-0063', '315')])
    add(16, 'mixed-statement', VENDOR, 'Statement of account and bill AM-0063',
        'The statement lists two charges. Only the latest bill is enclosed.',
        ('statement.pdf', statement),
        ('AM-0063.pdf', document(VENDOR, 'INVOICE', 'AM-0063',
                                 rows=[('Fan balancing', '300')], tax='15')))
    unclear = document(alpine, 'INVOICE', 'AS-200', rows=[('Cable assembly', '85')], currency='$')
    add(17, 'ambiguous-currency', alpine, 'Cable assembly | AS-200',
        'The billing currency needs confirmation.', ('AS-200.pdf', unclear))
    credit = document(nord, 'CREDIT NOTE', 'CN-004', rows=[('Returned parts', '-105')],
                      notes=['Applied to prior bill 000817.'])
    add(18, 'credit', nord, 'Credit note for returned parts',
        'Please reconcile this credit against the original parts charge.', ('CN-004.pdf', credit))
    incomplete = document(harbor, 'INVOICE', 'HE-306', pages='1 of 2',
                          rows=[('Meter test', '195')], notes=['See page 2 for test results.'])
    add(19, 'missing-page', harbor, 'HE-306 | Meter test',
        'Please check that both pages of the service record are present.', ('HE-306.pdf', incomplete))
    add(20, 'voicemail', 'Silverleaf Office', 'Voicemail from the site office',
        'The attached WAV contains a short synthetic tone. There is no recorded voice.',
        ('training-tone.wav', tone()))
    return files


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT / 'examples')
    args = parser.parse_args()
    args.output.mkdir(exist_ok=True, parents=True)
    for filename, payload in build().items():
        dest = args.output / filename
        if dest.is_symlink():
            raise SystemExit(f'Refusing to write through symlink {dest}')
        dest.write_bytes(payload)
