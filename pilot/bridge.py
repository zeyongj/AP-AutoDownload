"""In-memory scanner adapter for Pyodide. No filesystem, network or external processes.

The browser renders the PDFs. This module reads MIME and plans page groups using
the same invoice and receipt rules as the desktop app. It never evaluates HTML.
"""
import base64
from decimal import Decimal
from email import policy
from email.parser import BytesParser
import hashlib
from html.parser import HTMLParser
import json
import re

from analyze import (CODE, HISTORY, INV, MARK, NUM_DATE, STMT, SUPPORT, UNKNOWN,
                     analyze, bank_alert, clean)
from claims import TYPES, analyze_claim

MAX_MAIL = 32 * 1024**2
MAX_PAGES = 80
HEADERS = ('Subject', 'From', 'To', 'Cc', 'Date', 'Message-ID')


def _plain(text):
    # Keep paragraph breaks, tabs and Unicode, discarding embedded controls.
    return re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u202a-\u202e\u2066-\u2069]',
                  '', str(text or '')).strip()


class _Visible(HTMLParser):
    """Plain text from HTML email, without constructing a browser DOM or fetching URLs."""
    skip = {'head', 'script', 'style', 'template', 'iframe', 'svg', 'noscript', 'object'}
    blocks = set('address section article br div dl dt dd h1 h2 h3 h4 h5 h6 hr li ol p pre table tr ul'.split())

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in self.skip:
            self.hidden += 1
        elif self.hidden == 0:
            if tag in self.blocks:
                self.parts.append('\n')
            elif tag in ('td', 'th'):
                self.parts.append(' | ')
            elif tag == 'img':
                self.parts.append(' [' + (dict(attrs).get('alt') or 'image') + '] ')

    def handle_endtag(self, tag):
        if tag in self.skip:
            self.hidden = max(0, self.hidden - 1)
        elif not self.hidden and tag in self.blocks:
            self.parts.append('\n')

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data.replace('\xa0', ' '))

    def text(self):
        return '\n'.join(s.strip() for s in ''.join(self.parts).splitlines() if s.strip())


def _kind(text):
    return next((k for k, rx in TYPES.items() if rx.search(text)), '')


def _body(msg, flags):
    plain = msg.get_body(preferencelist=('plain',))
    html = msg.get_body(preferencelist=('html',))
    body = _plain(plain.get_content()) if plain is not None else ''
    if html is not None:
        rich = html.get_content()
        if len(rich) > 2_000_000:
            raise ValueError('invalid')
        parser = _Visible()
        parser.feed(rich)
        parser.close()
        visible = _plain(parser.text())
        if bank_alert(visible):
            flags.add('bank')
        if '\ufffd' in visible:
            flags.add('invalid')
        body = body or visible
    if len(body) > 180_000 or '\ufffd' in body:
        flags.add('invalid')
    return body, (plain, html)


def _parts(msg, bodies, flags, depth=0):
    if depth > 7:
        raise ValueError('invalid')
    if msg.defects:
        flags.add('invalid')
    if msg.get_content_maintype() == 'message':
        flags.add('unsupported')
    elif msg.is_multipart():
        for child in msg.iter_parts():
            yield from _parts(child, bodies, flags, depth+1)
    elif msg not in bodies:
        yield msg


def _parse(raw):
    if not raw or len(raw) > MAX_MAIL:
        raise ValueError('invalid')
    msg = BytesParser(policy=policy.default).parsebytes(bytes(raw))
    headers = {name: _plain(', '.join(str(v) for v in msg.get_all(name, []))) for name in HEADERS}
    if (not any(headers[name] for name in ('From', 'Subject', 'Date', 'Message-ID'))
            or sum(map(len, headers.values())) > 20_000):
        raise ValueError('invalid')
    flags = set()
    body, bodies = _body(msg, flags)
    if any('\ufffd' in v for v in headers.values()):
        flags.add('invalid')
    if bank_alert(headers['Subject']) or bank_alert(body):
        flags.add('bank')
    attachments, names, seen = [], [], set()
    for n, part in enumerate(_parts(msg, bodies, flags), 1):
        if n > 60:
            raise ValueError('invalid')
        name = _plain(part.get_filename())[:160] or f'part-{n}'
        if name.casefold() in seen:
            name = f'[{n}] ' + name
        names.append(name)
        seen.add(name.casefold())
        mime = part.get_content_type()
        if mime.startswith('audio/'):
            flags.add('voice')
            continue
        data = part.get_payload(decode=True) or b''
        if part.defects or not data:
            flags.add('invalid')
            continue
        if b'%PDF-' in data[:1024]:
            # Avoid letting the renderer repair a truncated PDF and silently
            # publish only its surviving pages.
            if not data.rstrip().endswith(b'%%EOF'):
                flags.add('invalid')
                continue
            media = 'pdf'
        elif mime == 'application/pdf' or name.casefold().endswith('.pdf'):
            flags.add('invalid')
            continue
        elif mime.startswith('image/') or re.search(r'\.(?:png|jpe?g|webp|bmp|tiff?)$', name, re.I):
            media = 'image'
        else:
            flags.add('unsupported')
            continue
        attachments.append(dict(part=n, file=name, type=media,
                                inline=media == 'image' and part.get_content_disposition() != 'attachment',
                                base64=base64.b64encode(data).decode('ascii'),
                                sha=hashlib.sha256(data).hexdigest()))
    filename_kinds = (_kind(clean(name.replace('_', ' '))) for name in names)
    kind = (_kind(clean(headers['Subject'])) or next(filter(None, filename_kinds), '')
            or _kind(HISTORY.split(clean(body), 1)[0][:4000]))
    return dict(headers=headers, body=body, attachments=attachments, names=names,
                kind=kind, flags=sorted(flags))


def parse_eml(raw):
    """Return a JSON-safe representation. Parsing errors never include source text."""
    try:
        return _parse(raw)
    except Exception:
        raise ValueError('invalid') from None


def _intact(mail, pages):
    """Check renderer provenance before using its 1-based page references."""
    if len(pages) > MAX_PAGES:
        return False
    attachments = {a['part']: a for a in mail['attachments']}
    counts, previous = {}, 0
    for idx, p in enumerate(pages, 1):
        part = p['part']
        src = attachments.get(part)
        if (not src or part < previous or p['id'] != idx or p['sha'] != src['sha']
                or p['file'] != src['file'] or p['page'] != counts.get(part, 0) + 1
                or len(p['text']) > 110_000):
            return False
        previous = part
        counts[part] = p['page']
    # Only a small inline signature can be discarded by the image renderer.
    return all(a['part'] in counts or (a['type'] == 'image' and a['inline'])
               for a in attachments.values())


def _digest(values):
    return hashlib.sha256(json.dumps(values, separators=(',', ':')).encode()).hexdigest()


def _package(mode, label, ids, pages, record=None):
    # A renamed attachment is identical evidence. Revisions keep the business
    # key but change the evidence fingerprint. No PII goes into these identifiers.
    evidence = _digest([(pages[i-1]['sha'], pages[i-1]['page']) for i in ids])
    number = record['number'] if record else ''
    if record:
        fields = (record['buyer'], record.get('vendor') or label, number)
        identity = _digest([mode] + [clean(s).casefold() for s in fields])
    else:
        identity = _digest([mode, evidence])
    return dict(mode=mode, label=label, ids=ids, number=number,
                identity=identity, evidence=evidence)


def _result(labels, reason='', plans=None, checks=None):
    status = 'review' if reason else 'ready' if plans else 'classified'
    return dict(labels=sorted(set(labels)) or [UNKNOWN], status=status,
                reason=reason, checks=checks, plans=plans or [])


_SUBJECT_NUMBER = re.compile(r'(?:\binv(?:oice)?\b\.?|发票)\s*[-–—]?\s*'
                             + MARK + '(' + CODE + r')(?![\w./-])', re.I)
_MISSING_FIELDS = {'number': '票号', 'vendor': '供应商', 'date': '开票日期', 'currency': '币种'}


def _review_number(subject, number, first_page):
    """A subject can corroborate an isolated table cell, never replace evidence."""
    refs = [ref for ref in _SUBJECT_NUMBER.findall(clean(subject)) if re.search(r'\d', ref)]
    if number:
        return number if all(ref.casefold() == number.casefold() for ref in refs) else ''
    if len(refs) != 1 or re.fullmatch(NUM_DATE + r'|\d+\.\d{2}', refs[0]):
        return ''
    lines = clean(first_page).splitlines()[:24]
    if lines.count(refs[0]) != 1:
        return ''
    # In a multi-column PDF the number may follow the other columns' values.
    # Require an explicit number label above the matching standalone cell.
    before = lines[:lines.index(refs[0])]
    if any(re.fullmatch(r'(?:invoice|inv\.?)\s*(?:#|number|no\.?)\s*:?|发票号码?', line, re.I)
           for line in before):
        return refs[0]
    return ''


def _invoice_review(labels, report, pages, subject):
    """Offer a preview-only proposal. No proposal ever enters automatic plans."""
    result = _result(labels, 'invoice')
    if (len(report['invoices']) != 1 or report['warnings'] or set(labels) - {INV, *SUPPORT}
            or any(p.get('image') or not clean(p['text']) for p in pages)):
        return result
    inv = report['invoices'][0]
    ordered = inv['pages'] + inv['support']
    if (not inv['pages'] or sorted(ordered) != [p['id'] for p in pages]
            or not inv['amount'] or Decimal(inv['amount']) <= 0):
        return result
    # Only the analyzer's exact missing-field warnings are recoverable. New
    # warnings, conflicts, sequence gaps and uncertain associations stay blocked.
    missing = [key for key in _MISSING_FIELDS if not inv[key]]
    if set(inv['warnings']) != {'未可靠识别' + _MISSING_FIELDS[key] for key in missing}:
        return result
    if not inv['buyer']:
        missing.append('buyer')
    number = _review_number(subject, inv['number'], pages[ordered[0] - 1]['text'])
    if number:
        candidate = _package('invoice', INV, ordered, pages, dict(inv, number=number))
        result['review'] = dict(missing=missing, number=number, amount=inv['amount'],
                                currency=inv['currency'], candidate=candidate)
    return result


def plan(mail, pages, express=False):
    """Plan every package together. A blocked message never returns a partial plan."""
    headers, body = mail['headers'], mail['body']
    flags = set(mail['flags'])
    kind = mail['kind']
    if not _intact(mail, pages):
        return _result([kind or UNKNOWN], 'missing')
    if not kind:
        for page in pages:
            kind = _kind('\n'.join(clean(page['text']).splitlines()[:20]))
            if kind:
                break
    labels = [kind] if kind else []
    if 'voice' in flags:
        labels.append('VOICE')
        if kind or pages:
            flags.add('unsupported')
    if any(bank_alert(p['text'], include_forms=False) for p in pages):
        flags.add('bank')
    for reason in ('invalid', 'unsupported', 'bank'):
        if reason in flags:
            return _result(labels, reason)

    ids = [p['id'] for p in pages]
    if kind and express is True:
        # Explicit opt-in for the three request families only. No OCR,
        # reconciliation, matching, sorting or inference of receipt amounts.
        if not ids or not any(a['type'] == 'pdf' for a in mail['attachments']):
            return _result(labels, 'missing')
        return _result(labels, plans=[_package('express', kind, ids, pages)])

    # Machine-read values are hints. A scan may improve the classification
    # but can never pass all three receipt controls or generate a normal PDF.
    scanned = any(p.get('ocr') or p.get('ocrUsed') or p.get('ocrSkipped') for p in pages)
    if kind and scanned:
        return _result(labels, 'scan', checks=dict(included='review', amounts='review', total='review'))
    if kind:
        claim = analyze_claim(headers['Subject'], body, pages)
        if not claim:
            return _result(labels, 'claim' if pages else 'missing')
        checks = claim['checks']
        if (claim['issues'] or set(checks.values()) != {'pass'} or len(claim['formPages']) != 1
                or not all(claim.get(k) for k in ('number', 'buyer', 'payee', 'date'))):
            reason = 'missing' if not pages else 'scan' if claim['ocr'] else 'claim'
            return _result(labels, reason, checks=checks)
        form = claim['formPages']
        ordered = form + [i for i in ids if i not in form]
        return _result([claim['kind']], plans=[
            _package('reviewed', claim['kind'], ordered, pages, claim)], checks=checks)

    report = analyze(headers['Subject'], body, pages, headers['From'])
    labels.extend(report['labels'])
    if 'VOICE' in labels and UNKNOWN in labels:
        labels.remove(UNKNOWN)
    if scanned:
        return _result(labels, 'scan')
    if report['warnings']:
        return _result(labels, 'invoice' if INV in labels else 'ambiguous')
    if not report['invoices']:
        return _result(labels, 'ambiguous' if UNKNOWN in labels else '')
    packages, used = [], set()
    for inv in report['invoices']:
        if inv['warnings'] or not inv['pages'] or not inv['buyer']:
            return _invoice_review(labels, report, pages, headers['Subject'])
        ordered = inv['pages'] + inv['support']
        used.update(ordered)
        packages.append(_package('invoice', INV, ordered, pages, inv))
    # Statements stay distinct from the payable document. Do not discard
    # unassigned receipts, quotes or other possible supporting evidence.
    if any(i not in used and report['kinds'][i] != STMT for i in ids):
        return _result(labels, 'ambiguous')
    return _result(labels, plans=packages)
