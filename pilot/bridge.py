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
from itertools import islice
import json
import re

from analyze import (CODE, HISTORY, INV, MARK, NUM_DATE, QUOTE, STMT, SUPPORT, UNKNOWN,
                     analyze, bank_alert, clean, get_money, page_info)
from claims import TYPES, analyze_claim
if __package__:
    from . import office, rich_html, rich_layout, protected
else:
    import office, rich_html, rich_layout, protected

MAX_MAIL = 32 * 1024**2
MAX_PAGES = 80
MAX_PARTS = 60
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
        self.cids = {}
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in self.skip:
            self.hidden += 1
        elif self.hidden == 0:
            if tag in self.blocks:
                self.parts.append('\n')
            elif tag in ('td', 'th'):
                self.parts.append(' | ')
            elif tag in ('img', 'v:imagedata'):
                image = dict(attrs)
                src = (image.get('src') or '').strip()
                if src[:4].lower() == 'cid:':
                    self.cids[src[4:]] = _plain(image.get('alt'))[:160]
                if tag == 'img':
                    self.parts.append(' [' + (image.get('alt') or 'image') + '] ')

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
    cids = dict.fromkeys(re.findall(r'\[cid:([^\s<>\[\]]{1,255})\]', body, re.I))
    if html is not None:
        rich = html.get_content()
        if len(rich) > 2_000_000:
            raise ValueError('invalid')
        parser = _Visible()
        parser.feed(rich)
        parser.close()
        cids.update(parser.cids)
        visible = _plain(parser.text())
        if bank_alert(visible):
            flags.add('bank')
        if '\ufffd' in visible:
            flags.add('invalid')
        body = body or visible
    if len(body) > 180_000 or '\ufffd' in body:
        flags.add('invalid')
    return body, (plain, html), {key.lower(): value for key,value in cids.items()}


def _parts(msg, bodies, flags, depth=0):
    if depth > 7:
        raise ValueError('invalid')
    if msg.defects:
        flags.add('invalid')
    if depth and msg.get_content_type() == 'message/rfc822':
        # A correspondence attachment has a separate body and CID namespace.
        # Never walk through it as if its files belonged to the outer email.
        yield msg
    elif msg.get_content_maintype() == 'message':
        flags.add('unsupported')
    elif msg.is_multipart():
        for child in msg.iter_parts():
            yield from _parts(child, bodies, flags, depth+1)
    elif msg not in bodies:
        yield msg


def _letter(msg, flags):
    headers = {name: _plain(', '.join(str(v) for v in msg.get_all(name, []))) for name in HEADERS}
    if (not any(headers[name] for name in ('From', 'Subject', 'Date', 'Message-ID'))
            or sum(map(len, headers.values())) > 20_000):
        raise ValueError('invalid')
    body, bodies, cids = _body(msg, flags)
    if any('\ufffd' in v for v in headers.values()):
        flags.add('invalid')
    if bank_alert(headers['Subject']) or bank_alert(body):
        flags.add('bank')
    return dict(headers=headers, body=body), bodies, cids


def rich_message(html_part, headers, pictures):
    """Generate a static drawing list. Keep only referenced, inline raster art."""
    if html_part is None:
        return None
    html = html_part.get_content()
    if not isinstance(html,str) or not rich_html.wants_html(html):
        return None
    images = {}
    for cid,data in pictures:
        if cid.lower() in images:
            raise ValueError('invalid')
        images[cid.lower()]=data
    blocks = rich_html.parse_html(html,images)
    if not blocks:
        return None
    # Read the exact paragraphs and rows chosen for printing, without
    # generated headers, repeated table headings or visual line wrapping.
    rows = []
    for block in blocks:
        if block['type'] == 'table':
            rows.extend(' '.join(map(rich_layout.plain, row)) for row in block['rows'])
        else:
            rows.append(rich_layout.plain(block))
    text = _plain('\n'.join(rows))
    if len(text) > 180_000:
        raise ValueError('invalid')
    return dict(rich_layout.letter_layout(blocks,headers), bodyText=text)


def _pdf_part(part):
    mime = part.get_content_type()
    return (mime == 'application/pdf' or (mime == 'application/octet-stream'
            and (part.get_filename() or '').lower().endswith('.pdf')))


def _binary_eml(part):
    return (part.get_content_type() == 'application/octet-stream'
            and (part.get_filename() or '').lower().endswith('.eml'))


def _attached_letter(part):
    if _binary_eml(part):
        data = part.get_payload(decode=True)
        if not data or len(data) > MAX_MAIL or part.defects:
            return None
        nested = BytesParser(policy=policy.default).parsebytes(data)
        if nested.defects or not nested.get('From') or not (nested.get('Subject') or nested.get('Date')):
            return None
        return nested
    # Never guess at encoded message/rfc822 payloads.
    if (part.is_multipart() and len(part.get_payload()) == 1
            and part.get('Content-Transfer-Encoding', '7bit').lower() in ('7bit', '8bit', 'binary')):
        return part.get_payload(0)
    return None


def _parse(raw, global_copy=False, passwords=None, browser=False):
    if not raw or len(raw) > MAX_MAIL:
        raise ValueError('invalid')
    is_msg = raw[:8] == b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1'
    if is_msg:
        if __package__:
            from .outlook_msg import parse_msg
        else:  # Pyodide loads the modules in a flat virtual directory.
            from outlook_msg import parse_msg
        msg = parse_msg(raw)
    else:
        msg = BytesParser(policy=policy.default).parsebytes(bytes(raw))
    flags = set()
    mail, bodies, refs = _letter(msg, flags)
    if global_copy:
        # Wider MIME support is restricted to transient, watermarked copies.
        # The filing planner also rejects this marker if called by mistake.
        mail['copyOnly'] = True
    rich_parts = {'body': (mail,bodies[1])}
    if is_msg and not mail['body']:
        flags.add('invalid')
    parts = [(part, 'body', refs) for part in islice(_parts(msg, bodies, flags), MAX_PARTS + 1)]
    if len(parts) > MAX_PARTS:
        raise ValueError('invalid')
    # Some mail exporters put the attached RFC 822 bytes in a generic
    # binary part. Only expand those inside review-only workflows.
    two_pdfs = sum(_pdf_part(p) for p, _, _ in parts) == 2
    wrappers = [p for p, _, _ in parts if p.get_content_type() == 'message/rfc822'
                or ((two_pdfs or global_copy) and _binary_eml(p))]
    packet = two_pdfs and len(wrappers) == 1
    if len(wrappers) > 1:
        flags.add('unsupported')
    elif wrappers:
        nested = _attached_letter(wrappers[0])
        if nested is None:
            flags.add('unsupported')
        else:
            thread, bodies, refs = _letter(nested, flags)
            header_size = sum(len(v) for m in (mail, thread) for v in m['headers'].values())
            if ((not thread['body'] and not global_copy)
                    or len(mail['body']) + len(thread['body']) > 180_000 or header_size > 20_000):
                flags.add('invalid')
            mail['thread'] = thread
            if packet:
                mail['reviewPacket'] = True
            rich_parts['thread'] = (thread,bodies[1])
            nested_parts = islice(_parts(nested, bodies, flags), MAX_PARTS + 1 - len(parts))
            parts.extend((part, 'thread', refs) for part in nested_parts)
            if len(parts) > MAX_PARTS:
                raise ValueError('invalid')

    attachments, names, seen = [], [], set()
    converted_pages = converted_size = 0
    embedded = set()
    has_nested_pdf = False
    for n, (part, scope, refs) in enumerate(parts, 1):
        name = _plain(part.get_filename())[:160] or f'part-{n}'
        if name.casefold() in seen:
            name = f'[{n}] ' + name
        names.append(name)
        seen.add(name.casefold())
        mime = part.get_content_type()
        if mime == 'message/rfc822' or ((packet or global_copy) and _binary_eml(part)):
            if scope == 'thread':
                flags.add('unsupported')
            continue
        nested_pdf = not global_copy and packet and scope == 'thread' and _pdf_part(part)
        if nested_pdf and has_nested_pdf:
            flags.add('unsupported')
            continue
        if scope == 'thread' and not (global_copy or mime.startswith('image/') or nested_pdf):
            flags.add('unsupported')
            continue
        if mime.startswith('audio/'):
            flags.add('voice')
            continue
        data = part.get_payload(decode=True) or b''
        if part.defects or not data:
            flags.add('invalid')
            continue
        conversion = None
        fmt = office.kind(name,mime)
        if fmt:
            if 'office' in flags or converted_pages>=MAX_PAGES:
                flags.add('office')
                continue
            try:
                data = protected.open_office(data, fmt, name, passwords if global_copy else None)
                conversion = office.convert(data,fmt)
                converted_pages += len(conversion['pages'])
                converted_size += len(json.dumps(conversion,ensure_ascii=False))
                if converted_pages > MAX_PAGES or converted_size > 26000000:
                    raise ValueError('limit')
            except protected.PasswordRequired:
                if global_copy and passwords is not None:
                    raise
                flags.add('password')
                continue
            except Exception:
                flags.add('office')
                continue
            media = 'pdf'
        elif b'%PDF-' in data[:1024]:
            # Avoid letting the renderer repair a truncated PDF and silently
            # publish only its surviving pages.
            if not data.rstrip().endswith(b'%%EOF'):
                flags.add('invalid')
                continue
            if global_copy and passwords is not None and not browser:
                data = protected.open_pdf(data, name, passwords)
            media = 'pdf'
        elif mime == 'application/pdf' or name.casefold().endswith('.pdf'):
            flags.add('invalid')
            continue
        elif mime.startswith('image/') or re.search(r'\.(?:png|jpe?g|webp|bmp|tiff?)$', name, re.I):
            media = 'image'
        else:
            flags.add('unsupported')
            continue
        inline = media == 'image' and part.get_content_disposition() in (None, 'inline')
        item = dict(part=n, file=name, type=media, inline=inline,
                    base64=base64.b64encode(data).decode('ascii'),
                    sha=hashlib.sha256(data).hexdigest())
        if global_copy and scope == 'thread':
            item['nested'] = True
        if nested_pdf:
            if media != 'pdf' or conversion:
                flags.add('unsupported')
                continue
            item['nested'] = has_nested_pdf = True
        if conversion:
            item.update(office=conversion,convertedPages=len(conversion['pages']))
        cid = str(part.get('Content-ID', '')).strip()
        if cid.startswith('<') and cid.endswith('>'):
            cid = cid[1:-1]
        if (inline and mime.startswith('image/') and cid.lower() in refs
                and re.fullmatch(r'[^\s<>\[\]]{1,255}', cid)):
            if (scope, cid.lower()) in embedded:
                flags.add('invalid')
            embedded.add((scope, cid.lower()))
            item.update(embedded=scope, cid=cid, alt=refs[cid.lower()] or '')
        elif scope == 'thread' and not (global_copy or nested_pdf):
            flags.add('unsupported')
            continue
        attachments.append(item)
    for scope,(letter,html_part) in rich_parts.items():
        try:
            rich = rich_message(html_part,letter['headers'],(
                (a['cid'],base64.b64decode(a['base64'])) for a in attachments if a.get('embedded')==scope))
            if rich:
                letter['printedBody'] = rich.pop('bodyText')
                if bank_alert(letter['printedBody']):
                    flags.add('bank')
                letter['rich'] = rich
                for item in attachments:
                    if item.get('embedded')==scope and item['cid'].lower() in rich['cids']:
                        item['inLetter'] = True
        except Exception:
            flags.add('layout')
    # An attached discussion or signature must not select an expense workflow.
    filenames = (a['file'] for a in attachments if 'embedded' not in a) if 'thread' in mail else names
    filename_kinds = (_kind(clean(name.replace('_', ' '))) for name in filenames)
    headers, body = mail['headers'], mail.get('printedBody', mail['body'])
    kind = (_kind(clean(headers['Subject'])) or next(filter(None, filename_kinds), '')
            or _kind(HISTORY.split(clean(body), 1)[0][:4000]))
    return dict(mail, attachments=attachments, names=names, kind=kind, flags=sorted(flags))


def parse_eml(raw, *, global_copy=False, passwords=None, browser=False):
    """Return a JSON-safe representation. Parsing errors never include source text."""
    try:
        return _parse(raw, global_copy=global_copy, passwords=passwords, browser=browser)
    except protected.PasswordRequired:
        raise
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
    # Inline art may be placed with a letter instead of receiving a page ID.
    return all((a['part'] in counts and counts[a['part']] == a.get('convertedPages',counts[a['part']]))
               or (a['type'] == 'image' and a['inline'])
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


_OPTIONAL_FIELDS = {'未可靠识别' + field for field in (*_MISSING_FIELDS.values(), '发票合计')}
_OPTIONAL_FIELDS.update({'日期的月日顺序不明确', '开票日期无效'})
_SCAN_TITLE = re.compile(r'\binvoice\b|\binv\b(?=[ .:#-]*\d)|发票', re.I)
_MIXED_TITLE = re.compile(
    r'\b(?:invoices|statements?|credit|receipts?|quotes?|quotations?|estimates?|pro[ -]?forma|'
    r'orders?|payment|reminder|inquiry|enquiry|void|cancell?ed|remittance|overdue)\b|'
    r'对账单|贷项|红字|收据|报价|工单|付款|催款|多张|作废|形式发票', re.I)
_ATTACHED_INVOICE = re.compile(
    r'\b(?:attached (?:is |find )?(?:our |the |an )?(?:final |service )?invoice|'
    r'invoice (?:and (?:photos|pictures) )?(?:(?:is|are) )?attached)\b|'
    r'发票见附件|附件(?:为|是)?发票|请查收附件中的?发票', re.I)
_PHOTO = re.compile(r'\b(?:photos?|photographs?|pictures?|images?|pics?)\b|照片|相片|图片', re.I)
_CAMERA_NAME = re.compile(r'^(?:img|dscn?|pxl|photo|pic)[ _-]?\d+\b', re.I)
_OTHER_DOCUMENT = re.compile(r'\b(?:inv\d*|invoice\d*|scan\d*|bill|document|cheque|form)\b|扫描|票据|表格', re.I)
_DISPUTED = re.compile(
    r'\b(?:missing|disregard|ignore|incorrect|wrong|not|no)\b.{0,35}\b(?:invoice|attached)\b|'
    r'\binvoice\b.{0,35}\b(?:not|missing|incorrect|wrong)\b|没有发票|未附|勿付', re.I)


def _express_copy(ids, pages, inv=None):
    # Reuse standard invoice keys across modes. Without an invoice number,
    # two unrelated invoices from the same parties must not share a key.
    record = inv if inv and inv['number'] else None
    item = _package('invoice', INV, ids, pages, record)
    return dict(item, mode='express', partiesKnown=bool(inv and inv['buyer'] and inv['vendor']))


def _invoice_refs(*titles):
    # Read each label independently: "Invoice" + "scan-123.pdf" is not a
    # reference. An explicit number is only for naming and revision checks.
    return {n.casefold(): n for title in titles for token in _SUBJECT_NUMBER.findall(title)
            for n in (token.rstrip('.'),)
            if re.search(r'\d', n) and not re.fullmatch(NUM_DATE + r'|\d+\.\d{2}', n)}


def body_conflict(subject, original, printed, pages):
    """A harmless MIME alternative must not mask a contradictory payable."""
    subject = clean(subject)
    current = list(dict.fromkeys(HISTORY.split(clean(s), 1)[0] for s in (original, printed)))
    # A plain-only claim label must not change the printed invoice into an
    # unchecked Express request. Keep quotes and forwarded history separate.
    kinds = {_kind(t[:4000]) for t in [subject, *current]} - {''}
    forms = {_kind('\n'.join(clean(p['text']).splitlines()[:20])) for p in pages} - {''}
    refs = _invoice_refs(subject, *current)
    if len((kinds | forms) - {'CHEQUE_REQUEST'}) > 1:
        return True
    amounts = set()
    currencies = set()
    for t in [subject, *current]:
        # Use the invoice money parser for both channels, normalizing only
        # explicit claim-total labels. Never treat an arbitrary price as a sum.
        normalized = re.sub(r'(?im)^(?:total reimbursement(?: amount)?|reimbursement total|'
                            r'claim total|amount requested|total claimed|报销总额|报销金额)\b', 'Total', t)
        amount, currency, warning = get_money(normalized)
        if warning:
            return True
        if amount:
            amounts.add(amount)
        if currency:
            currencies.add(currency)
    if len(amounts) > 1 or len(currencies) > 1:
        return True
    if not (kinds or forms or refs or amounts):
        return False
    invoices = [info for p in pages if (info := page_info(p))['kind'] == INV]
    if kinds or forms:
        if invoices and not forms:
            return True
        if not forms or not amounts:
            return False
        claim = analyze_claim(subject, printed, pages)
        comparisons = [claim] if claim else []
    else:
        known = {i['number'].casefold() for i in invoices if i['number']}
        if known and refs.keys() - known:
            return True
        # Preserve the plain invoice's party and date checks even when the
        # selected HTML body is just a covering note.
        if len(current) == 2 and refs:
            alt = page_info(dict(id=0, file='', page=1, text=current[0]))
            if alt['kind'] == INV and alt['number'] and (alt['amount'] or alt['warnings']):
                matches = [i for i in invoices if i['number'].casefold() == alt['number'].casefold()]
                if not matches or alt['warnings'] or any(
                        alt[k] and i[k] and alt[k].casefold() != i[k].casefold()
                        for i in matches for k in ('vendor', 'buyer', 'property', 'date')):
                    return True
        comparisons = [i for i in invoices if not refs or i['number'].casefold() in refs]
        if len({i['number'].casefold() for i in comparisons}) > 1:
            return False  # A combined total cannot be assigned to one invoice.
    return any((amounts and (v := i.get('amount', i.get('total'))) and v not in amounts)
               or (currencies and i['currency'] and i['currency'] not in currencies)
               for i in comparisons)


def _scan_invoice(mail, page, *, photos=(), current=''):
    """Allow one scan under an invoice title or explicit photo-package wording."""
    subject = clean(mail['headers']['Subject'])
    filename = clean(re.sub(r'\.pdf$', '', page['file'], flags=re.I).replace('_', ' '))
    titles = (subject, filename)
    if any(map(_MIXED_TITLE.search, titles)):
        return None
    if not any(map(_SCAN_TITLE.search, titles)) and not _ATTACHED_INVOICE.search(current):
        return None
    refs = _invoice_refs(*titles)
    if len(refs.keys() | _invoice_refs(current).keys()) > 1:
        return None
    inv = dict(number=next(iter(refs.values()), ''), buyer='', vendor='')
    ordered = [page, *photos]
    return _express_copy([p['id'] for p in ordered], sorted(ordered, key=lambda p: p['id']), inv)


def _express_invoices(labels, report, pages, subject, *, trailing=()):
    """Skip completeness of invoice fields, never completeness of evidence."""
    refs = {n.casefold() for n in _SUBJECT_NUMBER.findall(clean(subject)) if re.search(r'\d', n)}
    # Supporting photos may have preceded the invoice in the source message.
    # Page lookup and fingerprints always use the original 1-based IDs.
    sources = sorted([*pages, *trailing], key=lambda p: p['id'])
    packages, used = [], set()
    for inv in report['invoices']:
        if not inv['pages'] or set(inv['warnings']) - _OPTIONAL_FIELDS:
            return _result(labels, 'invoice')
        if len(report['invoices']) == 1 and not inv['number']:
            number = _review_number(subject, '', sources[inv['pages'][0]-1]['text'])
            inv = dict(inv, number=number)
        elif len(report['invoices']) > 1 and not inv['number']:
            return _result(labels, 'invoice')
        ordered = inv['pages'] + inv['support']
        used.update(ordered)
        packages.append(_express_copy(ordered + [p['id'] for p in trailing], sources, inv))
    if refs - {item['number'].casefold() for item in packages}:
        return _result(labels, 'invoice')
    if any(p['id'] not in used and report['kinds'][p['id']] != STMT for p in pages):
        return _result(labels, 'ambiguous')
    return _result(labels, plans=packages)


def _photo_invoice(mail, pages):
    """Use the sole PDF as the invoice only with independent photo evidence."""
    headers, body = mail['headers'], mail['body']
    subject = clean(headers['Subject'])
    current = HISTORY.split(clean(body), 1)[0]
    parts = {a['part']: a for a in mail['attachments']}
    pdf = [p for p in pages if parts[p['part']]['type'] == 'pdf']
    photos = [p for p in pages if parts[p['part']]['type'] == 'image']
    report = analyze(subject, body, pdf, headers['From'])
    labels = report['labels']
    if (not photos or len({p['part'] for p in pdf}) != 1 or set(labels) - {INV, UNKNOWN}
            or any(p.get('blank') or p.get('ocrUsed') or p.get('ocrSkipped') for p in pages)
            or any(p.get('image') for p in pdf)):
        return _result(labels, 'scan')

    filename = clean(re.sub(r'\.pdf$', '', pdf[0]['file'], flags=re.I).replace('_', ' '))
    context = '\n'.join((subject, filename, current))
    if _MIXED_TITLE.search(context) or _DISPUTED.search(context):
        return _result(labels, 'ambiguous')
    photo_mention = _PHOTO.search(subject + '\n' + current)
    for photo in photos:
        name = clean(photo['file'].replace('_', ' '))
        if (not photo.get('image') or photo['page'] != 1 or clean(photo['text'])
                or parts[photo['part']]['inline'] or _MIXED_TITLE.search(name)
                or _SCAN_TITLE.search(name) or _OTHER_DOCUMENT.search(name)
                or not (photo_mention or _PHOTO.search(name) or _CAMERA_NAME.search(name))):
            return _result(labels, 'ambiguous')

    if len(pdf) == 1 and not clean(pdf[0]['text']) and not report['invoices']:
        item = _scan_invoice(mail, pdf[0], photos=photos, current=current)
        return _result([INV], plans=[item]) if item else _result(labels, 'scan')
    if report['warnings'] or len(report['invoices']) != 1:
        return _result(labels, 'ambiguous')
    inv = report['invoices'][0]
    if inv['pages'] != [p['id'] for p in pdf]:
        return _result(labels, 'ambiguous')
    result = _express_invoices([INV], report, pdf, subject, trailing=photos)
    if result['plans'] and _invoice_refs(filename, current).keys() - {result['plans'][0]['number'].casefold()}:
        return _result(labels, 'ambiguous')
    return result


def _correspondence_review(mail, pages):
    """Order whole PDFs for an unposted copy, never for an invoice job.

    The first page identifies each outer file. Supporting report and photo
    pages need not repeat a document number. Never infer an allocation from
    an amount or use a thread to approve a second invoice.
    """
    blocked = _result([], 'unsupported')
    if 'thread' not in mail or mail['flags'] or any(p.get('image') or p.get('office') for p in pages):
        return blocked
    docs = [a for a in mail['attachments'] if a['type'] == 'pdf']
    if (len(docs) not in (2, 3) or sum(not a.get('nested') for a in docs) != 2
            or any(a.get('convertedPages') for a in docs)
            or any(a['type'] == 'image' and not a.get('embedded') for a in mail['attachments'])):
        return blocked
    outer = {}
    report = []
    for doc in docs:
        group = [p for p in pages if p['part'] == doc['part']]
        if not group:
            return blocked
        if doc.get('nested'):
            report = group
            continue
        head = page_info(group[0])
        if head['kind'] not in (INV, QUOTE) or head['kind'] in outer:
            return blocked
        outer[head['kind']] = (head, group)
    invoice, invoice_pages = outer[INV]
    _, estimate_pages = outer[QUOTE]
    number = invoice['number']
    if not number:
        return blocked
    for p in estimate_pages + report + invoice_pages[1:]:
        info = page_info(p)
        if info['kind'] == INV and (p not in invoice_pages or info['number'] != number):
            return blocked
    refs = {n.rstrip('-.') for n in _invoice_refs(mail['headers']['Subject']).values()}
    subject = next(iter(refs)) if len(refs) == 1 else ''
    mismatch = bool(subject and subject.casefold() != number.casefold())
    reason = 'referenceConflict' if mismatch else 'packet'
    ordered = [p['id'] for p in invoice_pages + estimate_pages + report]
    return dict(_result([INV, QUOTE], reason), review=dict(
        copyIds=ordered, invoiceNumber=number, subjectNumber=subject))


def copy_plan(mail, pages):
    """Return a complete reading order only. No invoice IDs, amounts or filing plans.

    Keep every source file together in its original page order. File names
    can help order scans, but never establish a payable invoice. The caller
    separately applies its payroll policy before the renderer sees this order.
    """
    if not mail.get('copyOnly'):
        return _result([], 'unsupported')
    flags = set(mail['flags'])
    if 'bank' in flags or any(bank_alert(p['text'], include_forms=False) for p in pages):
        return _result([], 'bank')
    if flags:
        return _result([], next((r for r in ('office', 'layout', 'invalid') if r in flags), 'unsupported'))
    if not _intact(mail, pages):
        return _result([], 'missing')
    if not (mail['attachments'] or mail['body'] or mail.get('printedBody')
            or mail.get('thread', {}).get('body')):
        return _result([], 'missing')

    groups = {}
    for page in pages:
        groups.setdefault(page['part'], []).append(page)
    sources = {a['part']: a for a in mail['attachments']}

    def priority(group):
        first = group[0]
        part = sources[first['part']]
        name = clean(part['file'].replace('_', ' '))
        title = clean(first['text'])[:1200]
        kind = page_info(first)['kind']
        if kind == INV or _kind(title) or _kind(name):
            return 0
        if kind == UNKNOWN and re.search(r'\b(?:inv(?:oice)?)(?:\b|\d)|发票', name, re.I):
            return 0
        if kind == QUOTE or re.search(r'\b(?:estimate|quote|quotation)\b|报价单?|估价单?', name, re.I):
            return 1
        return 2 + int(part['type'] == 'image') + 2 * int(bool(part.get('nested')))

    ids = [page['id'] for group in sorted(groups.values(), key=priority) for page in group]
    return dict(_result([], 'globalCopy'), review=dict(copyIds=ids))


def _thread_invoice(mail, pages, express):
    """Bind one correspondence attachment to one unambiguous invoice PDF."""
    parts = [a['part'] for a in mail['attachments'] if a['type'] == 'pdf']
    if len(parts) != 1 or any(a['type'] == 'image' and not a['inline'] for a in mail['attachments']):
        return _result([], 'unsupported')
    if express is not True:
        return _result([], 'thread')
    if any(p['part'] != parts[0] or p.get('image') for p in pages):
        return _result([], 'ambiguous')

    # Retain all page IDs in the evidence hash. Only the renderer can certify a
    # completely white sheet. Never ignore an interior gap or the first page.
    end = len(pages)
    while end > 1 and pages[end-1].get('blank') and not pages[end-1]['text'].strip():
        end -= 1
    content = pages[:end]
    if any(p.get('blank') or p.get('ocr') or p.get('ocrUsed') or p.get('ocrSkipped')
           or not p['text'].strip() for p in content):
        return _result([], 'scan')
    headers = mail['headers']
    report = analyze(headers['Subject'], mail['body'], content, headers['From'])
    labels = report['labels']
    if report['warnings'] or len(report['invoices']) != 1:
        return _result(labels, 'ambiguous')
    inv = report['invoices'][0]
    if inv['pages'] + inv['support'] != [p['id'] for p in content]:
        return _result(labels, 'ambiguous')
    return _express_invoices(labels, report, content, headers['Subject'], trailing=pages[end:])


def plan(mail, pages, express=False):
    """Plan every package together. A blocked message never returns a partial plan."""
    if mail.get('copyOnly'):
        return _result([], 'unsupported')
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
    for reason in ('bank', 'password', 'office', 'layout', 'invalid', 'unsupported'):
        if reason in flags:
            return _result(labels, reason)
    # A review copy is neither an Express retry nor a manual override.
    # The worker still applies payroll screening before exposing the offer.
    if mail.get('reviewPacket'):
        if kind:
            return _result(labels, 'unsupported')
        return _correspondence_review(mail, pages)
    if 'printedBody' in mail:
        if body_conflict(headers['Subject'], body, mail['printedBody'], pages):
            return _result(labels or [UNKNOWN], 'conflict')
        body = mail['printedBody']
        mail = dict(mail, body=body)

    if 'thread' in mail:
        if kind:
            return _result(labels, 'unsupported')
        return _thread_invoice(mail, pages, express)

    ids = [p['id'] for p in pages]
    if kind and express is True:
        # Expense requests keep all attachments in their original order.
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

    if express is True:
        pdf_parts = {a['part'] for a in mail['attachments'] if a['type'] == 'pdf'}
        if any(p['part'] not in pdf_parts or p.get('image') for p in pages):
            return _photo_invoice(mail, pages)
    report = analyze(headers['Subject'], body, pages, headers['From'])
    labels.extend(report['labels'])
    if 'VOICE' in labels and UNKNOWN in labels:
        labels.remove(UNKNOWN)
    if scanned:
        # Only a single, clearly identified PDF page may use the scan fallback.
        # Never use OCR suggestions or a subject alone to split a document.
        if (express is not True or len(pages) != 1 or pages[0].get('ocrUsed')
                or pages[0].get('ocrSkipped')):
            return _result(labels, 'scan')
        if not clean(pages[0]['text']):
            if not report['invoices'] and not set(labels) - {UNKNOWN, INV}:
                item = _scan_invoice(mail, pages[0])
                if item:
                    return _result([INV], plans=[item])
            return _result(labels, 'scan')
        if report['kinds'].get(pages[0]['id']) != INV:
            return _result(labels, 'scan')
    if report['warnings']:
        return _result(labels, 'invoice' if INV in labels else 'ambiguous')
    if not report['invoices']:
        return _result(labels, 'ambiguous' if UNKNOWN in labels else '')
    if express is True:
        return _express_invoices(labels, report, pages, headers['Subject'])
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
