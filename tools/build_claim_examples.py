"""Create six fictional, byte-stable reimbursement and cheque request emails.

Use Python 3.12 with the pinned project dependencies. All sources are local and
defined here. Each message contains one form followed by its available receipts.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from email import policy
from email.message import EmailMessage
from io import BytesIO
from pathlib import Path

from reportlab.pdfgen.canvas import Canvas

ROOT = Path(__file__).resolve().parents[1]
BUYER = 'Fernridge Property Group'
DATE = '2026-12-15'
INK, NAVY, MUTED, RULE = '#16304A', '#11233D', '#47607A', '#D8E2EB'
GREEN, MINT, BLUE = '#086857', '#E4F6EF', '#2058B7'


@dataclass(frozen=True)
class Case:
    filename: str
    title: str
    ref: str
    payee: str
    subject: str
    net: tuple[int, int]
    missing_last: bool = False
    swap_lines: bool = False
    overstate: bool = False


CASES = (
    Case('21-petty-cash.eml', 'PETTY CASH', 'PC-101', 'Ellis Lindenvale',
         'Petty cash | Supplies for the site office', (10, 12)),
    Case('22-employee-review.eml', 'EMPLOYEE REIMBURSEMENT', 'ER-102', 'Morgan Starvale',
         'Employee reimbursement | December office supplies', (20, 32)),
    Case('23-cheque-request.eml', 'CHEQUE REQUEST', 'CQ-103', 'Thistlewave Co-op',
         'Cheque request | Community room materials', (35, 22)),
    Case('24-missing-receipt.eml', 'PETTY CASH', 'PC-104', 'Taylor Lakefield',
         'Petty cash | Supplies for the front desk', (18, 24), missing_last=True),
    Case('25-line-mismatch.eml', 'EMPLOYEE REIMBURSEMENT', 'ER-105', 'Rowan Fernward',
         'Employee reimbursement | Printing and stationery', (25, 40), swap_lines=True),
    Case('26-incorrect-total.eml', 'CHEQUE REQUEST', 'CQ-106', 'Rainbirch Workshop',
         'Cheque request | Meeting supplies', (12, 28), overstate=True),
)


def package(case: Case, number: int) -> bytes:
    """Build the form and evidence separately so the deliberate errors are testable."""
    stream = BytesIO()
    canvas = Canvas(stream, pagesize=(612, 792), invariant=1, pageCompression=0)
    canvas.setTitle(f'{case.title} {case.ref} | Fictional copy')
    canvas.setAuthor('Auto Download samples')
    canvas.setCreator('tools/build_claim_examples.py')

    def text(x, y, label, size=11, color=INK, *, bold=False, right=False):
        canvas.setFont('Helvetica-Bold' if bold else 'Helvetica', size)
        canvas.setFillColor(color)
        draw = canvas.drawRightString if right else canvas.drawString
        draw(x, y, label)

    def rule(y):
        canvas.setStrokeColor(RULE)
        canvas.line(44, y, 568, y)

    def box(y, h, color):
        canvas.setFillColor(color)
        canvas.roundRect(44, y, 524, h, 7, fill=1, stroke=0)

    def frame(page, section):
        text(44, 741, 'FERNRIDGE   /   ACCOUNTS PAYABLE', 10, GREEN, bold=True)
        text(568, 741, section, 10, MUTED, right=True)
        rule(725)
        rule(82)
        text(44, 59, 'TRAINING SAMPLE   /   NO PAYMENT DUE', 9, '#98400B', bold=True)
        text(568, 59, f'Sheet {page:02d} / {2 if case.missing_last else 3:02d}', 9, MUTED, right=True)

    # Decimal arithmetic avoids introducing synthetic rounding variances.
    items = ('Stationery and binders', 'Printing and copies')
    shops = ('Bluefinch Paper Supply', 'Glenberry Print Studio')
    refs = [f'R-{number}1', f'R-{number}2']
    taxes = [Decimal(n) * Decimal('0.05') for n in case.net]
    amounts = [n + tax for n, tax in zip(case.net, taxes)]
    lines = amounts[::-1] if case.swap_lines else amounts
    total = sum(lines) + (Decimal('1.00') if case.overstate else Decimal('0.00'))

    frame(1, '01    /    REQUEST FORM')
    text(44, 671, case.title, 24, NAVY, bold=True)
    text(44, 640, f'Request #: {case.ref}', 13, BLUE, bold=True)
    box(504, 108, '#F1F5FA')
    text(60, 585, f'Payee: {case.payee}', 13, bold=True)
    text(60, 559, f'Buyer: {BUYER}')
    text(60, 531, f'Date: {DATE}')
    box(434, 35, NAVY)
    text(59, 447, 'EXPENSE', 10, '#FFFFFF', bold=True)
    text(551, 447, 'REFERENCE AND AMOUNT', 10, '#FFFFFF', bold=True, right=True)
    text(549, 531, 'Receipt count: 2', right=True)
    for i, item in enumerate(items):
        text(59, 403 - i * 44, item)
    for i, amount in enumerate(lines):
        y = 403 - i * 44
        text(551, y, f'Receipt {refs[i]} CAD {amount:.2f}', bold=True, right=True)
        rule(y - 15)
    box(261, 53, MINT)
    text(551, 282, f'Total reimbursement: CAD {total:.2f}', 15, GREEN, bold=True, right=True)
    text(44, 195, 'REVIEW', 10, MUTED, bold=True)
    text(44, 172, 'Compare each listed amount with the enclosed evidence before filing.', color=MUTED)
    canvas.showPage()

    for i in range(1 if case.missing_last else 2):
        frame(i + 2, '02    /    SUPPORTING DOCUMENT')
        text(44, 670, f'RECEIPT #{refs[i]}', 25, NAVY, bold=True)
        text(44, 632, shops[i], 16, GREEN, bold=True)
        text(44, 603, f'Date: 2026-12-{12+i}', 11, MUTED)
        box(503, 35, NAVY)
        text(59, 516, 'ITEM', 10, '#FFFFFF', bold=True)
        text(551, 516, 'PRICE', 10, '#FFFFFF', bold=True, right=True)
        text(59, 474, items[i])
        text(551, 474, f'CAD {case.net[i]:.2f}', right=True)
        rule(457)
        text(551, 418, f'Subtotal CAD {case.net[i]:.2f}', 12, MUTED, right=True)
        text(551, 388, f'GST CAD {taxes[i]:.2f}', 12, MUTED, right=True)
        box(298, 54, MINT)
        text(551, 319, f'Total CAD {amounts[i]:.2f}', 16, GREEN, right=True, bold=True)
        canvas.showPage()
    canvas.save()
    return stream.getvalue()


def build() -> dict[str, bytes]:
    messages = {}
    for case in CASES:
        number = int(case.filename.split('-', 1)[0])
        msg = EmailMessage(policy=policy.SMTP)
        msg['Subject'] = case.subject
        msg['From'] = 'Fernridge Office <office@fernridge.invalid>'
        msg['To'] = 'AP training <ap@example.invalid>'
        msg['Date'] = datetime(2026, 12, 15, 9, number, tzinfo=timezone(timedelta(hours=-8)))
        msg['Message-ID'] = f'<claim-sample-{number}@example.invalid>'
        msg.set_content(f'Please review the attached {case.title.lower()} form {case.ref} '
                        'and compare the supporting documents with the items listed.\n\n'
                        'Fictional training copy. No payment is authorized.\n')
        msg.add_attachment(package(case, number), maintype='application', subtype='pdf',
                           filename=f'{case.ref}.pdf')
        msg.set_boundary(f'auto-download-claim-{number}')
        messages[case.filename] = msg.as_bytes()
    return messages


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT / 'examples')
    args = parser.parse_args()
    args.output.mkdir(exist_ok=True, parents=True)
    for filename, data in build().items():
        dest = args.output / filename
        if dest.is_symlink():
            raise SystemExit(f'Refusing to write through symlink {dest}')
        dest.write_bytes(data)
