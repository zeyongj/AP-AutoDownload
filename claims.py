"""Offline reimbursement evidence checks. No posting or authorization decisions.

Only explicit claim rows and paid receipt totals can establish a match. A page
count, a subject line, or a coincidentally identical sum cannot prove coverage.
The caller must keep the original evidence and enforce review and hold policy.
"""
from collections import Counter
from decimal import Decimal
import re
import unicodedata

from analyze import clean, get_date, HISTORY

TYPES = {
    'PETTY_CASH': re.compile(r'\bpetty[ -]*cash\b|零用金|备用金|小额现金', re.I),
    'EMPLOYEE_REIMBURSEMENT': re.compile(
        r'\b(?:(?:staff|employee|travel|expense|expenses|mileage)[ -]+(?:expense[ -]+)?reimbursement'
        r'|reimbursement (?:claim|form|request)|employee expense (?:claim|report))\b|员工报销|费用报销|差旅报销', re.I),
    'CHEQUE_REQUEST': re.compile(
        r'\b(?:(?:cheque|check)[ -]+(?:request|requisition)|request for (?:a )?(?:cheque|check))\b|支票申请', re.I),
}
_REFERENCE = r'[A-Za-z0-9][A-Za-z0-9_./-]{0,63}'
# Missing references must not turn generic headings into shared identifiers.
_RESERVED = {'ID', 'REF', 'NO', 'NO.', 'NUMBER', 'TOTAL', 'COUNT', 'DATE', 'CAD', 'USD', 'COPY', 'CASH'}
_REC = r'(?:receipt\b|收据|小票)\s*(?:(?:number|no\.?|id|ref\.?)(?=[\s:#])|编号|号码)?\s*[:#]*\s*'
_ROW = re.compile(r'^(?:\d+[.)] )?' + _REC + r'(' + _REFERENCE + r')\s*(?:[:|]|\s)\s*(.+)$', re.I)
_REF = re.compile(r'^(?:sales |payment |tax )?' + _REC + r'(' + _REFERENCE + r')$', re.I)
_COUNT = re.compile(r'^(?:receipt count|number of receipts|receipts attached|收据数量|收据张数)\s*:?\s*(\d{1,4})$', re.I)
_TOTAL = re.compile(
    r'^(?:grand total|total (?:reimbursement(?: amount)?|amount(?: due)?|expenses|claim(?:ed)?|paid|incl\.? tax)|'
    r'(?:reimbursement|claim|expense) total|amount (?:requested|to reimburse)|total|合计金额|报销总额|报销金额|总计|合计)'
    r'\s*:?\s*(.+)$', re.I)
_UNIT = r'CAD|USD|EUR|GBP|AUD|CNY|HKD|NZD|CHF|RMB|CDN|CA\$|US\$|C\$|€|£|美元|加元|人民币'
_UNITS = {'RMB':'CNY','CDN':'CAD','CA$':'CAD','C$':'CAD','US$':'USD',
          '€':'EUR','£':'GBP','美元':'USD','加元':'CAD','人民币':'CNY'}
_MONEY = re.compile(rf'(?:({_UNIT})\s*)?\$?\s*(\d{{1,3}}(?:,\d{{3}}){{1,4}}|\d{{1,15}})'
                    rf'(\.\d{{1,2}})?\s*({_UNIT})?', re.I)
_NUMBER = re.compile(r'[0-9]{1,15}(?:\.[0-9]{1,2})?')
_PAID = re.compile(r'^(?:payment |sales |tax )?receipt\b|^(?:收据|小票)', re.I)
_PAGES = re.compile(r'(?i)\bpage\s*(\d{1,4})\s*(?:of|/)\s*(\d{1,4})\b')


def _decimal(value):
    """Strict canonical input. No rounding, exponents, floats, credits or commas."""
    if not isinstance(value, str) or not _NUMBER.fullmatch(value):
        return None
    number = Decimal(value)
    return number if number > 0 else None


def _key(ref):
    if not isinstance(ref, str):
        return ''
    ref = unicodedata.normalize('NFKC', ref).strip().upper()
    return ref if ref not in _RESERVED and re.fullmatch(_REFERENCE, ref) else ''


def reconcile(claim):
    """Recalculate three independent checks from evidence, ignoring supplied results.

    Monetary inputs are strings in a single explicitly identified currency.
    Each receipt must identify its source page. OCR uncertainty and ambiguous
    layouts veto passes. Distinct row references are mandatory on both sides.
    """
    flags = list(claim.get('flags') or [])
    if len(claim.get('formPages') or []) > 1:
        flags.append('MULTIPLE_FORMS')
    if claim.get('ocr'):
        flags.append('OCR')
    if not claim.get('formPages'):
        flags.append('NO_FORM')
    if not claim.get('payee'):
        flags.append('PAYEE')
    currency = claim.get('currency')
    if currency not in ('CAD', 'USD', 'EUR', 'GBP', 'AUD', 'CNY', 'HKD', 'NZD', 'CHF'):
        flags.append('CURRENCY')
    lines, receipts = claim.get('lines', []), claim.get('receipts', [])
    if not lines:
        flags.append('NO_LINES')
    if not receipts:
        flags.append('NO_RECEIPTS')
    expected = claim.get('expected')
    if expected is not None and (type(expected) is not int or not 0 <= expected <= 9999):
        flags.append('INVALID')
        expected = None
    if expected is not None and ((lines and len(lines) != expected) or len(receipts) != expected):
        flags.append('COUNT')
    for r in receipts:
        page = r.get('page')
        if type(page) is not int or page <= 0 or page in (claim.get('formPages') or []):
            flags.append('INVALID')

    def collect(rows):
        refs = Counter(_key(row.get('ref')) for row in rows)
        if '' in refs:
            flags.append('REFERENCE')
        if any(ref and n > 1 for ref, n in refs.items()):
            flags.append('DUPLICATE')
        if any(row.get('currency', currency) != currency for row in rows):
            flags.append('CURRENCY')
        values = [_decimal(row.get('amount')) for row in rows]
        if None in values:
            flags.append('INVALID')
        total = sum(values, Decimal('0.00')) if values and None not in values else None
        return refs, dict(zip((_key(row.get('ref')) for row in rows), values)), total

    left, wanted, form_sum = collect(lines)
    right, found, receipt_sum = collect(receipts)
    declared = _decimal(claim.get('total'))
    if declared is None:
        flags.append('MISSING_TOTAL')
    if left and '' not in left and '' not in right:
        if left - right:
            flags.append('MISSING')
        if right - left:
            flags.append('EXTRA')
    if 'CURRENCY' in flags:
        # Never sum mixed or unidentified currencies for presentation or comparison.
        form_sum = receipt_sum = None
    if 'DUPLICATE' not in flags and 'CURRENCY' not in flags:
        if any(k and wanted[k] is not None and found[k] is not None and wanted[k] != found[k]
               for k in wanted.keys() & found.keys()):
            flags.append('AMOUNT')
    if declared is not None and any(s is not None and s != declared for s in (form_sum, receipt_sum)):
        flags.append('TOTAL')

    def verdict(problems, verified):
        if 'OCR' in flags:
            return 'review'
        if any(issue in flags for issue in problems):
            return 'fail'
        if not verified or any(f in flags for f in ('UNREADABLE', 'NO_FORM', 'AMBIGUOUS',
                                                     'MULTIPLE_FORMS', 'INVALID')):
            return 'review'
        return 'pass'

    included = verdict(('DUPLICATE', 'COUNT', 'MISSING', 'EXTRA'),
                       bool(lines and receipts and left == right and '' not in left))
    equal = verdict(('AMOUNT',), included == 'pass' and form_sum is not None and receipt_sum is not None)
    total = verdict(('TOTAL',), included == 'pass' and declared is not None and
                    form_sum is not None and receipt_sum is not None)
    return dict(claim, issues=list(dict.fromkeys(flags)),
                checks={'included': included, 'amounts': equal, 'total': total},
                formSum='' if form_sum is None else f'{form_sum:.2f}',
                receiptSum='' if receipt_sum is None else f'{receipt_sum:.2f}')


def _field(rows, label, flags):
    pattern = re.compile(r'^(?:' + label + r')\s*(?:[:#]+|\s)\s*(.+)$', re.I)
    values = {m[1].strip() for line in rows
              if (':' in line or '#' in line or not _kind(line)) and (m := pattern.fullmatch(line))}
    if len(values) == 1:
        value = values.pop()
        if 0 < len(value) <= 150:
            return value
    if values:
        flags.append('AMBIGUOUS')
    return ''


def _money(text, units, flags):
    m = _MONEY.fullmatch(text)
    if not m:
        flags.append('INVALID')
        return ''
    for unit in (m[1], m[4]):
        if unit:
            units.add(_UNITS.get(unit.upper(), unit.upper()))
    v = _decimal(m[2].replace(',', '') + (m[3] or ''))
    if v is None:
        flags.append('INVALID')
        return ''
    return f'{v:.2f}'


def _totals(rows, units, flags):
    totals = []
    for line in rows:
        if re.match(r'(?i)^total (?:tax(?:es)?|gst|pst|hst|items?|savings|discount)\b', line):
            continue
        m = _TOTAL.fullmatch(line)
        if m:
            totals.append(_money(m[1], units, flags))
    return totals


def _suggestions(rows, page):
    """OCR can place labels and values on different lines. Never sum these hints."""
    hints = []
    for i, row in enumerate(rows):
        if re.fullmatch(r'(?i)(?:grand |order )?total(?: paid| amount)?[: $]*|总计[: ]*', row):
            value = rows[i+1] if i+1 < len(rows) else ''
        elif m := _TOTAL.fullmatch(row):
            value = m[1]
        else:
            continue
        amount = _money(value, set(), [])
        if amount:
            hints.append({'page': page, 'amount': amount})
    return hints[:12]


def _suggest_payee(rows):
    for i, row in enumerate(rows):
        if not re.fullmatch(r'(?i)(?:(?:make )?che(?:que|ck) )?payable to *:?|payee *:?|收款人 *:?', row):
            continue
        candidates = rows[i+1:i+3]
        if candidates and _kind(candidates[0]):
            candidates = candidates[1:]
        if not candidates:
            continue
        name = candidates[0].strip()
        if re.fullmatch(r"[\w,.'’ -]{2,100}", name) and not re.search(
                r'(?i)\d|\b(?:account|project|for|date|amount|form|paid|number|no|total)\b', name):
            return name
    return ''


def _kind(text):
    return next((name for name, pattern in TYPES.items() if pattern.search(text)), None)


def analyze_claim(subject, body, pages):
    """Classify one request and collect its labelled evidence before UI text truncation."""
    pages = [(p, clean(p.get('text', '')).splitlines()) for p in pages]
    forms = [(p, rows, k) for p, rows in pages if (k := _kind('\n'.join(rows[:20])))]
    subject_kind = _kind(subject)
    kinds = [k for _, _, k in forms]
    if subject_kind:
        kinds.append(subject_kind)
    if not kinds:
        body_kind = _kind(HISTORY.split(body, 1)[0][:4000])
        if not body_kind:
            return None
        kinds = [body_kind]
    kind = next(name for name in TYPES if name in kinds)
    flags, units, lines, receipts, hints = [], set(), [], [], []
    if len(set(kinds) - {'CHEQUE_REQUEST'}) > 1:
        flags.append('AMBIGUOUS')
    if not forms:
        flags.append('NO_FORM')
    form_pages = [p['id'] for p, _, _ in forms]
    # A total with a bare '$' on one receipt cannot inherit the currency of
    # a different attachment. Only its own labelled amounts or unit qualify.
    def page_currency(rows):
        codes = set()
        for line in rows:
            if match := re.fullmatch(r'(?i)(?:currency|币种)\s*:\s*(' + _UNIT + r')', line):
                code = match[1].upper()
                codes.add(_UNITS.get(code, code))
        return codes
    rows = forms[0][1] if forms else []
    payee = _field(rows, r'payee(?: name)?|payable to|(?:make )?che(?:que|ck) payable to|pay to(?: the order of)?|'
                         r'employee(?: name)?|claimant|recipient|reimburse to|收款人|员工姓名|报销人', flags)
    if not payee and any(p.get('ocr') for p, _, _ in forms):
        payee = _suggest_payee(rows)
    number = _field(rows, r'(?:claim|request|form|cheque request|reimbursement)(?: (?:id|no\.?|number))?'
                          r'|申请编号|申请单号|报销单号', flags)
    if number and not _key(number):
        flags.append('AMBIGUOUS')
        number = ''
    buyer = _field(rows, r'buyer|bill to|company|entity|property|employer|付款单位|购方|公司名称', flags)
    date, date_warning = get_date(rows)
    if date_warning:
        flags.append('AMBIGUOUS')
    units.update(page_currency(rows))
    amounts = _totals(rows, units, flags)
    if len(amounts) > 1:
        flags.append('AMBIGUOUS')
    total = amounts[0] if len(amounts) == 1 else ''
    counts = []
    for line in rows:
        if m := _COUNT.fullmatch(line):
            counts.append(int(m[1]))
        elif m := _ROW.fullmatch(line):
            lines.append({'ref': m[1], 'amount': _money(m[2], units, flags)})
        elif _PAID.search(line):
            flags.append('AMBIGUOUS')
    if len(counts) > 1:
        flags.append('AMBIGUOUS')
    expected = counts[0] if len(counts) == 1 else None
    if len(units) != 1:
        flags.append('CURRENCY')

    for p, page in pages:
        if not page:
            flags.append('UNREADABLE')
        for line in page:
            if (m := _PAGES.search(line)) and (m[1] != '1' or m[2] != '1'):
                flags.append('AMBIGUOUS')
        if p['id'] in form_pages:
            continue
        refs = [m[1] for line in page if (m := _REF.fullmatch(line))]
        receipt_units = page_currency(page)
        totals = _totals(page, receipt_units, flags)
        if totals and len(receipt_units) != 1:
            flags.append('CURRENCY')
        units.update(receipt_units)
        if len(refs) > 1 or len(totals) > 1:
            flags.append('AMBIGUOUS')
        if not refs and not any(_PAID.search(line) for line in page):
            flags.append('UNREADABLE')
        if p.get('ocr') or len(refs) != 1 or len(totals) != 1:
            hints.extend(_suggestions(page, p['id']))
        receipts.append(dict(page=p['id'], ref=refs[0] if len(refs) == 1 else '',
                             amount=totals[0] if len(refs) == len(totals) == 1 else ''))
    if len(units) != 1:
        flags.append('CURRENCY')
    return reconcile(dict(kind=kind, payee=payee, number=number, buyer=buyer, date=date,
                          currency=next(iter(units)) if len(units) == 1 else '', total=total,
                          formPages=form_pages, lines=lines, receipts=receipts, expected=expected, hints=hints,
                          ocr=any(p.get('ocr') for p, _ in pages), flags=list(dict.fromkeys(flags))))
