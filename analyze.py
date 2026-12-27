"""Deterministic local mail and page analysis. It performs no I/O.

All decisions are suggestions. A blank field means evidence was absent or
ambiguous. Unknown pages are explicitly retained in the page-type map.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal, InvalidOperation
import re
import unicodedata

INV, QUOTE, ORDER, STMT, UNKNOWN = 'INVOICE', 'QUOTE', 'SERVICE ORDER', 'STATEMENT', 'UNKNOWN'
SUPPORT = (QUOTE, ORDER)
TYPE = {
    INV: r'(?:(?:commercial|sales|service|tax|vat|final) +)?invoice\b|inv\.?(?=\s|[:#]|$)|(?:增值税)?(?:电子|专用|普通|数电)?发票',
    QUOTE: r'quote\b|quotation\b|estimate\b|报价单?|估价单',
    ORDER: r'(?:work|service|repair) *order\b|service (?:report|ticket)\b|工单|服务单|维修单',
    STMT: r'(?:(?:account|customer|monthly|billing|vendor|balance) +)?statement\b(?: of accounts?)?|对账单|月结单',
    'CREDIT': r'credit (?:note|memo|invoice)\b|贷项通知单|贷项凭证|红字发票',
    'PRO FORMA': r'pro[ -]?forma(?: +invoice)?\b|形式发票',
    'PURCHASE ORDER': r'purchase order\b|采购单|采购订单',
    'RECEIPT': r'(?:payment |sales )?receipt\b|收据|收款凭证',
}
TITLES = {k: re.compile(r'^(?:' + p + r')', re.I) for k, p in TYPE.items()}
MARK = r'(?:(?:invoice +)?(?:no\.?|num(?:ber)?\.?|n[°º]|id)\b\.?|number|号码|编号|单号|号)?\s*[:#：-]{0,3}\s*'
CODE = r'[A-Za-z0-9][A-Za-z0-9_./-]{0,63}'
KNOWN_NUMBER = re.compile(r'^(?:' + CODE + r')$')
PAGE = re.compile(r'(?i)(?:\bpage\s*(\d{1,4})\s*(?:of|/)\s*(\d{1,4})\b|第\s*(\d{1,4})\s*页\s*[,/，]?\s*(?:共\s*)?(\d{1,4})\s*页)')
VENDOR = re.compile(r'^(?:vendor|supplier|issued by|seller|from|开票单位|供应商|销售方|销方)(?: (?:name|company)|名称)?\s*:?\s*(.*)$', re.I)
COMPANY = re.compile(r'(?:\b(?:corp(?:oration)?|co\.?|ltd|limited|inc(?:orporated)?|llc|plumbing|electric(?:al)?|mechanical|services|roofing|maintenance|construction|contracting|cleaning|solutions|systems|consulting)\.?$|公司$|事务所$)', re.I)
NUM_DATE = r'(?:\d{4}[-./年]\d{1,2}[-./月]\d{1,2}日?|\d{1,2}[-./]\d{1,2}[-./]\d{4}|[A-Za-z]{3,9}\.?[- ]\d{1,2},?[- ]\d{4}|\d{1,2}[- ][A-Za-z]{3,9}\.?[- ,]+\d{4})'
DATE_LABEL = re.compile(r'(?i)(?:^|\s)(?:(?:invoice |issue |billing |issued )date|date of issue|date issued|开票日期|发票日期|^date|^日期|(?<!due )(?<!service )(?<!work )(?<!delivery )(?<!order )(?<!payment )date:)\s*:?\s*(' + NUM_DATE + r')\b')
CCY = r'(?i:CAD|USD|AUD|NZD|CNY|RMB|EUR|GBP|JPY|HKD|CHF|CDN|US\$|C\$|CA\$|人民币|加元|美元|\$|¥|€|£)'
# NFKC converts nonbreaking thousands separators to a space.
VALUE = r'(?:\d{1,3}(?:,\d{3})+|\d{1,3}(?: \d{3})+|\d+)(?:\.\d{1,2})?'
# Currency headers such as "(CAD)" are units, unlike "(CAD 20.00)".
# Never take a trailing currency or sign from the next line in a table.
AMOUNT = re.compile(
    r'\b(?<!sub )(?<!sub-)(?P<label>invoice total|total invoice(?: amount)?|grand total|'
    r'total incl(?:uding)?\.? (?:gst|tax)|total amount due|total due|balance due|amount due|'
    r'total payable|total amount|total|价税合计(?:\(小写\))?|应付金额|应付合计|总计|合计金额)\s*:?\s*'
    rf'(?:\((?P<unit>{CCY})\)\s*:?\s*)?'
    rf'(?P<before>[-−(])?\s*(?P<prefix>{CCY})?\s*:?\s*'
    rf'(?P<after>[-−(])?\s*\$?\s*(?P<value>[-−]?{VALUE})(?![\d,.])'
    r'(?:[ \t]*(?P<end1>[-−)]|CR\b))?'
    rf'(?:[ \t]*(?P<suffix>{CCY})(?![A-Za-z]))?'
    r'(?:[ \t]*(?P<end2>[-−)]|CR\b))?(?![A-Za-z])', re.I)
CCY_MAP = {'加元':'CAD','美元':'USD','人民币':'CNY','CDN':'CAD','RMB':'CNY','C$':'CAD','CA$':'CAD','US$':'USD','€':'EUR','£':'GBP'}
HISTORY = re.compile(r'(?im)^ *(?:>|[- ]*original message[- ]*|on .{1,180} wrote:|from:\s*[^\n]*<[^>\n]+>|发件人:|[- ]*原始邮件[- ]*)')
# Wording that announces new or changed payee bank details. Used on the email and on every
# attachment page. Plain remittance details printed on an invoice are not enough to match.
BANK_CHANGE = re.compile(
    r'\b(?:new|updated?|changed?|revised|different|corrected)\s+(?:our\s+)?(?:bank(?:ing)?|remittance|wire|eft|ach|direct[ -]deposit)\b|'
    r'\b(?:new|updated?|changed?|revised|different|corrected)\s+(?:our\s+)?(?:payment|account|deposit)\s+(?:details|information|info|instructions)\b|'
    r'\b(?:bank(?:ing)?|account|remittance|payment|wire|eft)\s+(?:details|information|info|instructions)\s+(?:has|have)\s+(?:been\s+|now\s+)?(?:changed|updated|revised)\b|'
    r'\b(?:changed|changing|switched|switching|moved)\s+(?:our\s+)?banks?\b|\bchange\s+(?:of|in|to)\s+(?:our\s+)?bank(?:ing)?\b|'
    r'\b(?:remit|send|direct)\s+(?:all\s+)?(?:future\s+)?(?:payments?\s+)?to\s+(?:our|the|this)\s+new\b|\bnew\s+(?:bank\s+)?account\s+(?:number|no\.?)\b|'
    r'收款账户变更|变更.{0,12}(?:账号|账户|收款|开户行)|(?:银行|收款)(?:账户|账号|信息|资料)(?:已)?(?:变更|更改|更新)|新的?(?:银行|收款)?(?:账户|账号|收款信息)|开户行变更',
    re.I)
# Only in the email text: a form or cheque that is normally sent to set up or change payee details.
BANK_FORM = re.compile(r'\b(?:void(?:ed)?\s+cheque|void(?:ed)?\s+check|direct[ -]deposit\s+(?:form|authori[sz]ation|enrol?lment)|banking\s+form)\b|作废支票|银行信息表', re.I)
ASK = re.compile(
    r'\bwhen (?:will|can|could|should|do|would) .{0,70}?\b(?:pay|paid|payment|remit|settled)\b|'
    r'\b(?:confirm|advise|send|check|provide|update|request|looking for|following up on)\b.{0,65}'
    r'\b(?:payment(?: status| date| timeline| details)|remittance (?:advice|details)|outstanding (?:balance|invoice))\b|'
    r'\b(?:follow(?:ing)? up (?:on|regarding) (?:your |our |the )?payment|payment (?:inquiry|enquiry|status|reminder)|status of (?:the |our )?payment|overdue (?:payment|invoice)|past due notice)\b|'
    r'(?:请问|请确认|请提供|烦请|何时|什么时候|能否).{0,20}(?:支付|结清|付款|到账|汇款凭证)|催款|付款进度|付款状态', re.I)


BANK_NOTICE = '可能涉及收款资料变更，请通过独立渠道核实'


def bank_alert(text, *, include_forms=True):
    """Changes to payment instructions can span lines or appear in a reply subject."""
    flat = ' '.join(clean(text).split())
    return bool(BANK_CHANGE.search(flat) or (include_forms and BANK_FORM.search(flat)))


def clean(s):
    s = unicodedata.normalize('NFKC', str(s or '')).replace('\r', '\n')
    return '\n'.join(re.sub(r'\s+', ' ', line.strip()) for line in s.splitlines() if line.strip())


def unique(seq):
    return list(dict.fromkeys(seq))


def canonical(s):
    return s.strip().casefold()


def code_at(lines, idx, kind):
    """Read the principal number adjacent to a title, never an arbitrary digit on a page."""
    line = lines[idx]
    header = TITLES[kind].match(line)
    if not header:
        return ''
    tail = line[header.end():].strip()
    if tail and re.match(r'(?i)^(?:date|total|amount|summary|for|to|from|due|description|terms|details)\b|日期|金额', tail):
        return ''
    if not tail and idx + 1 < len(lines):
        tail = lines[idx+1]
    tail = re.sub('^' + MARK, '', tail, count=1, flags=re.I)
    if not tail and idx+1 < len(lines):
        tail = lines[idx+1]
    token = tail.split(' ', 1)[0].rstrip('.,;:')
    if not KNOWN_NUMBER.fullmatch(token) or not re.search(r'\d', token):
        return ''
    if re.fullmatch(NUM_DATE, token) or re.fullmatch(r'\d+[.]\d{2}', token):
        return ''
    return token


def get_date(lines):
    for i, line in enumerate(lines[:45]):
        m = DATE_LABEL.search(line + ' ' + (lines[i+1] if i+1 < len(lines) else ''))
        if not m:
            continue
        tokens = re.findall(r'\d+|[A-Za-z]+', m[1])
        if len(tokens) != 3:
            continue
        a,b,c = tokens
        try:
            if len(a) == 4 and a.isdigit():
                y,mo,d = int(a), int(b), int(c)
            elif a.isalpha() or b.isalpha():
                months = 'jan feb mar apr may jun jul aug sep oct nov dec'.split()
                mo = months.index((a if a.isalpha() else b)[:3].lower())+1
                y,d = int(c), int(b if a.isalpha() else a)
            else:
                a,b,y = int(a),int(b),int(c)
                if a <= 12 and b <= 12 and a != b:
                    return '', '日期的月日顺序不明确'
                mo,d = (b,a) if a > 12 else (a,b)
            return date(y,mo,d).isoformat(), ''
        except (ValueError, OverflowError):
            return '', '开票日期无效'
    return '', ''


def get_money(text):
    candidates = defaultdict(list)
    conflict = '识别到多个互相冲突的合计金额或币种'
    page_codes = set(re.findall(r'\b(?:CAD|USD|AUD|NZD|CNY|EUR|GBP|JPY|HKD|CHF)\b', text.upper()))
    for m in AMOUNT.finditer(text):
        label = m['label'].casefold()
        # Never accept only the first digit group or the first amount in
        # an ambiguous row. In particular "1 260,00" must not become "1".
        tail = text[m.end():m.end()+24]
        if len(m['value']) > 24 or re.match(rf"(?:[ \t]+(?:{CCY}[ \t]*)?|['’])?\d", tail):
            return '', '', conflict
        codes = {(m[k] or '').upper() for k in ('unit', 'prefix', 'suffix')}
        codes = {CCY_MAP.get(c,c) for c in codes if c not in ('$', '¥', '')}
        if len(codes) > 1:
            return '', '', conflict
        ccy = next(iter(codes), '') or (next(iter(page_codes)) if len(page_codes)==1 else '')
        try:
            val = Decimal(m['value'].replace(',','').replace(' ','').replace('−','-'))
        except InvalidOperation:
            continue
        signs = ''.join(m[k] or '' for k in ('before', 'after', 'end1', 'end2'))
        if signs.count('(') != signs.count(')'):
            return '', '', conflict
        if signs:
            val = -abs(val)
        if label.startswith(('invoice total','total invoice','grand total','价税','total incl')):
            rank = 0
        elif label.endswith(' due') or label in ('total payable','应付金额','应付合计'):
            rank = 2
        else:
            rank = 1
        candidates[rank].append((f'{val:.2f}',ccy))
    if not candidates:
        return '', '', ''
    choices = set(candidates[min(candidates)])
    if len(choices)>1:
        return '', '', conflict
    money, currency = choices.pop()
    if any(v != money or (c and c != currency) for v,c in candidates.get(1, ())):
        return '', '', conflict
    if money.startswith('-'):
        return money, currency, '负数金额，须确认是否为贷项'
    if any(v != money or (c and c != currency) for v,c in candidates.get(2, ())):
        return money, currency, '发票合计与待付余额不同，请核实已付款项及抵扣'
    return money, currency, ''


def get_vendor(lines, headline):
    for i, line in enumerate(lines[:24]):
        m = VENDOR.match(line)
        if not m or not re.match(r'(?i)^(?:vendor\b|supplier\b|seller\b|issued by\b|from\b|开票单位|供应商|销售方|销方)',line):
            continue
        value = m[1] or (lines[i+1] if i+1 < len(lines) else '')
        if value and not re.match(r'(?i)^(?:invoice|customer|bill to|[#:])',value) and not value.isdigit():
            if '@' not in value and not re.match(r'(?i)^(?:no\.?|number|id|code)(?:\s|:)',value):
                return value[:120], '抬头字段'
    for line in lines[:min(headline, 9)]:
        if COMPANY.search(line) and len(line) < 100 and not re.match(r'(?i)^(?:bill to|customer|property|客户|购买方|购方)',line):
            # One PDF text run may combine a logo initial with the supplier.
            # Do not delete an actual initial unless another occurrence confirms it.
            if re.match(r'^([A-Z]) \1[a-zA-Z]',line):
                name = line[2:]
                if any(name in other and line not in other for other in lines[headline:]):
                    return name, '页首及重复单位名称'
            return line, '页首单位名称'
    return '', ''


def page_info(page):
    text = clean(page['text'])
    lines = text.splitlines()
    # The renderer's sheet banner is neither a supplier nor a document title.
    if page.get('office') in ('xls','xlsx') and lines and re.match(r'^Worksheet [0-9]+ · ',lines[0]):
        lines = lines[1:]
    top = lines[:32]
    markers = []
    for i,line in enumerate(top):
        for k, rule in TITLES.items():
            m = rule.match(line)
            if not m:
                continue
            rest = line[m.end():].strip()
            if k == INV and re.match(r'(?i)^(?:total|date|due|amount|summary|to|for|from|terms|details|description)\b|日期|金额',rest):
                continue
            number = code_at(lines, i, k)
            if k in (INV,QUOTE,ORDER) and rest and not number and not re.fullmatch(MARK,rest,flags=re.I):
                continue
            markers.append((i,k,number))
            break
    # An account statement is a summary even if a column heading is "Invoice #".
    statement = any(k==STMT for i,k,num in markers) or bool(re.search(
        r'(?is)(?:opening|previous|beginning) balance.{0,1600}(?:closing|ending|current) balance|期初余额.{0,1600}期末余额',text))
    noninvoice = next(((i,k) for i,k,n in markers if k in {'CREDIT','PRO FORMA','RECEIPT','PURCHASE ORDER'}),None)
    amount, currency, balance_warning = get_money(text)
    warning = []
    if statement:
        kind,head = STMT,0
    elif noninvoice and (not markers or noninvoice[0] <= markers[0][0]):
        head,kind = noninvoice
    elif markers:
        head,kind,_ = markers[0]
    else:
        kind,head = UNKNOWN,0
    numbers = unique(n for i,k,n in markers if k==kind and n)
    if kind == UNKNOWN and ASK.search(text) and not amount:
        kind = 'INQUIRY'
    if kind == UNKNOWN and amount and re.search(r'(?i)\b(?:invoice|facture)\b|发票', text[:420]):
        kind = INV
        warning.append('有发票特征但未识别独立抬头，须确认文种')
    if len(numbers)>1:
        warning.append('同一页出现多个主编号，须人工核实或拆页')
    number = numbers[0] if numbers else ''
    if kind == INV and number:
        # A file with two invoices on one page can have a second heading below the initial scan.
        more = [code_at(lines,i,INV) for i in range(len(top),len(lines)) if TITLES[INV].match(lines[i])]
        if any(n and canonical(n) != canonical(number) for n in more):
            warning.append('同页另有发票编号，须核实是否一页多票')
    if not text:
        warning.append('缺少可读文本，需 OCR 或人工查看')
    def party(pattern):
        for i, line in enumerate(lines[:32]):
            m = re.match(r'^(?:' + pattern + r')(?:\s*:\s*(.+)|\s*)$', line, re.I)
            if m:
                return (m[1] or (lines[i+1] if i+1 < len(lines) else ''))[:100]
        return ''
    buyer = party(r'customer|bill to|billed to|purchaser|购方|购买方(?:名称)?|客户')
    prop = party(r'property|service location|service address|property name|物业|项目名称|服务地址')
    dt, dtwarning = get_date(lines)
    ven, source = get_vendor(lines,head)
    seq = PAGE.search(text)
    pn, total = (int(seq[1] or seq[3]),int(seq[2] or seq[4])) if seq else (0,0)
    if seq and (pn<1 or total<pn):
        warning.append('页码范围无效')
    if kind==INV:
        warning += [w for w in (dtwarning,balance_warning) if w]
    elif kind==UNKNOWN and balance_warning:
        # May become an invoice continuation during grouping.
        warning.append(balance_warning)
    why = [f'主标题 {kind}'] if markers else []
    if statement and not markers:
        why.append('含期初和期末余额')
    if pn:
        why.append(f'页次 {pn}/{total}')
    if number:
        why.append(f'主编号 {number}')
    if amount and kind==INV:
        why.append(f'合计 {currency} {amount}'.strip())
    if ven:
        why.append(f'供应商来自{source}')
    return dict(id=page['id'], part=page.get('part'), office=page.get('office'), file=page['file'], page=page['page'], text=text, kind=kind, number=number,
                date=dt, amount=amount, currency=currency, vendor=ven, buyer=buyer, property=prop, pn=pn, total=total, why=why, warnings=warning)


def neutral_office(p):
    # No payment document, second invoice reference or standalone claim may
    # pass as a generic worksheet. Only our static converter sets office.
    content = re.sub(r'^Worksheet [0-9]+ · [^\n]*\n', '', p['text']) if p['office'] in ('xls','xlsx') else p['text']
    return (p['office'] in ('doc','docx','xls','xlsx') and re.search(r'\w', content)
            and not re.search(r'(?i)\b(?:invoices?|inv\.?|quotes?|quotation|estimate|statement|'
                              r'credit|receipt|cheque|reimbursement|petty cash|(?:service|work|purchase) order)\b|'
                              r'发票|收据|对账单|报价|工单|报销|备用金|支票', content))


def group(pages):
    """Bind only adjacent, compatible pages from one attachment."""
    bundles = []
    for p in pages:
        last = bundles[-1] if bundles else []
        prev = last[-1] if last else None
        same_file = prev and prev['part']==p['part'] and prev['file']==p['file'] and p['page']==prev['page']+1
        if same_file and prev['kind'] in (INV,*SUPPORT,STMT):
            same_number = (p['number'] and prev['number'] and canonical(p['number'])==canonical(prev['number']))
            n = next((v['number'] for v in last if v['number']), '')
            no_conflict = not (n and p['number'] and canonical(p['number']) != canonical(n))
            continuous = (p['pn']>1 and p['pn']==prev['pn']+1 and prev['total']==p['total'])
            same_kind = p['kind']==prev['kind']
            # A flowing Office document has physical page breaks inserted by
            # our renderer. Only carry its title across neutral continuation
            # pages. Explicit pagination and competing document headers win.
            flowing = (same_file and p['office'] and p['office']==prev['office'] and
                       p['kind']==UNKNOWN and not p['pn'] and not prev['pn'] and
                       not p['warnings'] and neutral_office(p))
            if p['text'] and no_conflict and (flowing or (continuous and (same_kind or p['kind']==UNKNOWN)) or
                                       (same_kind and same_number and not p['pn'] and not prev['pn'])):
                if not continuous and not flowing:
                    p['warnings'].append('同号相邻页无连续页码，须核实属于续页还是重复副本')
                if p['kind']==UNKNOWN:
                    p['kind'] = prev['kind']
                    p['why'].append('同文件连续页次，沿用上页文种')
                last.append(p)
                continue
        bundles.append([p])
    for b in bundles:
        numbered = [p for p in b if p['pn']]
        if numbered and (len(numbered)!=len(b) or any(p['pn']!=i or p['total']!=len(b) for i,p in enumerate(b,1))):
            b[0]['warnings'].append('页数缺失、顺序异常或总页数冲突')
    return bundles


def invoice(batch, sender=''):
    warnings = [w for p in batch for w in p['warnings']]
    fields = {}
    for key,cn in [('number','票号'), ('vendor','供应商'), ('date','开票日期'), ('amount','发票合计'), ('currency','币种')]:
        values = unique(p[key] for p in batch if p[key])
        if not values:
            warnings.append('未可靠识别'+cn)
        if len(values)>1:
            warnings.append('同组页面的'+cn+'有冲突')
        fields[key] = values[0] if len(values)==1 else ''
    for key, cn in [('buyer','购方'), ('property','物业')]:
        values = unique(p[key] for p in batch if p[key])
        if len(values) > 1:
            warnings.append('同组页面的'+cn+'有冲突')
        fields[key] = values[0] if len(values) == 1 else ''
    return dict(**fields, pages=[p['id'] for p in batch], support=[], warnings=unique(warnings),
                evidence=unique(x for p in batch for x in p['why']))


def contains(text, code):
    return bool(code and re.search(r'(?<![A-Za-z0-9_/-])'+re.escape(code)+r'(?![A-Za-z0-9_/-])', text, re.I))


def associate(batches, invs, src, body, notices):
    """Require explicit compatible references. Never guess from amount, order or proximity."""
    supports = sorted((b for b in batches if b[0]['kind'] in SUPPORT), key=lambda b:SUPPORT.index(b[0]['kind']))
    counts = Counter((b[0]['kind'],canonical(b[0]['number'])) for b in supports)
    numbers = Counter(canonical(i['number']) for i in invs)
    for b in supports:
        k, no = b[0]['kind'], b[0]['number']
        ident = no or f"{b[0]['file']} 第{b[0]['page']}页"
        label = '报价' if k == QUOTE else '工单'
        if not invs:
            continue
        txt = '\n'.join(p['text'] for p in b)
        forward, reverse, stated = set(), set(), set()
        body_phrases = [line for line in body.splitlines() if contains(line,no) and re.search(
            r'(?i)\b(?:for|applies|covers|related|both|only|attached to)\b|适用|用于|对应|关联|只给|共用|仅限',line)]
        for i, candidate in enumerate(invs):
            number = candidate['number']
            # A bare short number might be a cost, address or date.
            if no and any(contains(line, no) and (re.search(TYPE[k],line,re.I) or (len(no)>=4 and '-' in no))
                          for line in src[i].splitlines()):
                forward.add(i)
            if number and any(contains(line,number) and re.search(
                    r'(?i)\b(?:invoices?|inv\.?|applies|covers|billing reference|related)\b|发票|适用|关联|对应',line)
                    for line in txt.splitlines()):
                reverse.add(i)
            if number and any(contains(line,number) for line in body_phrases):
                stated.add(i)
        links = forward | reverse | stated
        reasons = []
        if not links:
            reasons.append('无明确对应票号')
        if re.search(r'(?i)\b(?:not for|not applicable|does not apply|except for|excludes)\b|不适用|不含|除外', txt+'\n'+'\n'.join(body_phrases)):
            reasons.append('出现排除或否定条件')
        if not no or counts[k,canonical(no)]>1:
            reasons.append('支持文件的主编号缺失或重复')
        if any(p['warnings'] for p in b):
            reasons.append('支持文件的页次或主编号存疑')
        if any(not invs[i]['number'] or numbers[canonical(invs[i]['number'])] > 1 for i in links):
            reasons.append('发票号缺失或重复')
        for field, title in [('vendor','供应商'), ('buyer','购方'), ('property','物业')]:
            # Check continuation pages even when the first page omits the party.
            values = {canonical(p[field]) for p in b if p[field]}
            if len(values)>1 or any(values and invs[i][field] and
                                     canonical(invs[i][field]) not in values for i in links):
                reasons.append(title+'不一致')
        if len(links)>1 and (re.search(r'(?i)\bonly\b|仅限|仅适用|仅供',txt+'\n'+'\n'.join(body_phrases)) or
                any(known and known != links for known in (reverse,stated))):
            reasons.append('引用范围冲突')
        if reasons:
            problem = label + ' ' + ident + ' 待人工分配（'+'、'.join(reasons)+'）'
            notices.append(problem)
            for i in links or range(len(invs)):
                invs[i]['warnings'].append(problem)
            continue
        for i in sorted(links):
            invs[i]['support'].extend(p['id'] for p in b)
            why = '、'.join(v for key,v in [(forward,'发票引用'),(reverse,'反向引用'),(stated,'原信说明')] if i in key)
            invs[i]['evidence'].append(f'{label} {ident}（{why}）')


def analyze(subject: str, body: str, pages: list[dict], sender: str='', *,
            alternate_bank_alert: bool=False) -> dict:
    """Classify local page texts. IDs refer to original attachment pages, not output pages."""
    if len({p['id'] for p in pages})!=len(pages):
        raise ValueError('页 ID 必须唯一')
    current = HISTORY.split(clean(body),maxsplit=1)[0]
    subject = clean(subject)
    context = current if re.match(r'(?i)^(?:re|回复|fw|fwd|转发)\s*:',subject) else subject+'\n'+current
    notices, invs, src = [],[],[]
    infos = [page_info(p) for p in pages]
    batches = group(infos)
    # A separate passive schedule may accompany a single identified
    # invoice. Never share it across invoices or override explicit references.
    schedules = []
    if sum(b[0]['kind']==INV for b in batches)==1:
        candidates = defaultdict(list)
        for p in infos:
            if p['office']:
                candidates[p['part']].append(p)
        for part in candidates.values():
            if all(p['kind']==UNKNOWN and not p['pn'] and not p['warnings']
                   and not p['amount'] and neutral_office(p) for p in part):
                schedules.extend(part)
    labels = {p['kind'] for p in infos if p not in schedules}
    for b in batches:
        if b[0]['kind']==INV:
            invs.append(invoice(b,sender))
            src.append('\n'.join(p['text'] for p in b))
        else:
            for p in b:
                if p in schedules:
                    continue
                for warning in p['warnings'] or (['无法识别文种或续页归属'] if p['kind']==UNKNOWN else []):
                    notices.append(f"{p['file']} 第{p['page']}页：{warning}")
    mail_doc = page_info(dict(id=0,file='',page=1,text=current))
    if mail_doc['kind']==INV and mail_doc['number'] and (mail_doc['amount'] or mail_doc['warnings']):
        labels.add(INV)
        matches = [a for a in invs if canonical(a['number'])==canonical(mail_doc['number'])]
        for a in matches:
            # The email can be a correction, or refer to another entity's invoice.
            a['warnings'] = unique(a['warnings'] + mail_doc['warnings'])
            if any(a[key] and mail_doc[key] and canonical(a[key]) != canonical(mail_doc[key])
                   for key in ('amount','currency','vendor','buyer','property','date')):
                a['warnings'].append('正文与附件中的同号发票信息不一致，请核对原件')
        if not matches:
            one = invoice([mail_doc],sender)
            one['pages']=[]
            one['warnings'].append('正文可能是发票，请核实发票范围及第一页')
            invs.append(one)
            src.append(current)
    elif mail_doc['kind']==INV and not invs:
        labels.add(INV)
        notices.append('正文提及发票，未发现完整的可归档票据')
    if re.search(r'(?i)\b(?:(?:monthly|account|customer|billing) +statement|statement of accounts?|statement attached|attached.{0,45}statement)\b|^statement(?:\s*[-:|]|$)|对账单|月结单',context):
        labels.add(STMT)
    if re.search(r'(?i)\b(?:invoice(?:s)?\s+attached|attached.{0,40}invoice(?:s)?|your invoice|new invoice)\b|发票见附件|请查收.{0,10}发票',context) and not invs:
        labels.add(INV)
        notices.append('邮件提示有发票，但未找到可归档票据，请检查附件或外链')
    if ASK.search(context):
        if re.search(r'(?i)\b(?:payment received|no payment (?:due|required)|do not pay)\b|无需付款|已收到付款',context):
            notices.append('催款与已收款或无需付款的表述并存，请人工复核')
        else:
            labels.add('INQUIRY')
    if re.search(r'(?i)\b(?:voice[ -]?mail|voice message)\b|语音留言',context):
        labels.add('VOICE')
    if re.search(r'(?i)\b(?:limited time offer|unsubscribe|promotion|special offer|sale ends)\b|限时优惠|特惠活动|促销',context):
        labels.add('FLYER')
    if re.search(r'(?i)\b(?:notification|notice|maintenance reminder|payment received)\b|维护通知|通知|已收到付款',context):
        labels.add('NOTICE')
    # Historical text must not trigger a new inquiry, but is still part of the
    # archived package. Do not discard bank-change alerts with the quoted text.
    if alternate_bank_alert or bank_alert(subject) or bank_alert(body):
        notices.append(BANK_NOTICE)
        for i in invs:
            i['warnings'].append(BANK_NOTICE)
    for p in infos:
        if bank_alert(p['text'], include_forms=False):
            notices.append(f"{p['file']} 第{p['page']}页：{BANK_NOTICE}")
            owners=[i for i in invs if p['id'] in i['pages'] or p['id'] in i['support']]
            for i in owners or invs:  # an unassigned page speaks for the whole email
                if BANK_NOTICE not in i['warnings']:
                    i['warnings'].append(BANK_NOTICE)
    if re.fullmatch(r'(?i)statement(?:s)?',subject):
        labels.add(STMT)
    if not labels:
        labels.add(UNKNOWN)
    seen = Counter(canonical(i['number']) for i in invs if i['number'])
    for i in invs:
        if seen[canonical(i['number'])]>1:
            i['warnings'].append('同一封邮件出现多个相同主票号，请核实副本或分组')
    associate(batches,invs,src,current,notices)
    if schedules:
        if (len(invs)!=1 or not invs[0]['number'] or any(
                p[k] and canonical(p[k])!=canonical(invs[0][k])
                for p in schedules for k in ('vendor','buyer','property'))):
            notices.append('无法识别文种或续页归属')
        else:
            invs[0]['support'].extend(p['id'] for p in schedules)
    return dict(labels=sorted(labels), warnings=unique(notices), invoices=invs,
                kinds={p['id']:p['kind'] for p in infos},
                evidence={p['id']:p['why'] for p in infos})
