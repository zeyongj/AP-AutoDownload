"""Bounded, offline MIME parsing and document rendering. Never opens a URL."""
import base64
import hashlib
import io
import os
import re
import shutil
import subprocess
import sys
from email import policy
from email.parser import BytesParser
from html.parser import HTMLParser
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image, ImageOps
from pypdf import PdfReader, PdfWriter
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from analyze import BANK_NOTICE, analyze, bank_alert
from claims import analyze_claim
from pilot.bridge import body_conflict, copy_plan, parse_eml, plan, rich_message
from pilot import office
from pilot.outlook_msg import parse_msg

HERE = Path(__file__).resolve().parent
MAX_MAIL = 32 * 1024**2
MAX_PAGES = 80
Image.MAX_IMAGE_PIXELS = 28_000_000
MAX_PIXELS = 25_000_000
BODY_CONFLICT = '邮件主题、正文版本或附件中的财务信息不一致，请核对原信。'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def clean(s):
    return re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u202a-\u202e\u2066-\u2069]', '', str(s or '')).strip()


class PlainHTML(HTMLParser):
    blocks = set('address article br div dl dt dd h1 h2 h3 h4 h5 hr li ol p section table tr ul'.split())
    skip = set('style script template noscript head iframe svg'.split())

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.level = 0
        self.out = []
        self.images = 0

    def handle_starttag(self, tag, attrs):
        if tag in self.skip:
            self.level += 1
        elif not self.level:
            if tag in self.blocks:
                self.out.append('\n')
            elif tag in ('td', 'th'):
                self.out.append('   |   ')
            elif tag == 'img':
                d = dict(attrs)
                self.images += 1
                self.out.append(' [' + (d.get('alt') or 'image') + '] ')

    def handle_endtag(self, tag):
        if tag in self.skip:
            self.level = max(0, self.level - 1)
        elif tag in self.blocks and not self.level:
            self.out.append('\n')

    def handle_data(self, data):
        if not self.level:
            self.out.append(data.replace('\xa0', ' '))

    def output(self):
        return '\n'.join(s.strip() for s in ''.join(self.out).splitlines() if s.strip())


def parse_content(msg):
    plain = msg.get_body(preferencelist=('plain',))
    html = msg.get_body(preferencelist=('html',))
    body, warnings, notes = '', [], []
    try:
        if plain is not None:
            body = plain.get_content()
        if html is not None:
            # Keep one body for the archive. Check the version displayed by
            # rich mail clients even when the plain part looks harmless.
            source = html.get_content()
            if body.strip() and len(source) > 180_000:
                warnings.append('正文或邮件头过长，请人工检查。')
            else:
                parser = PlainHTML()
                parser.feed(source)
                parser.close()
                visible = parser.output()
                if not body.strip():
                    body = visible
                    notes.append('纯文本为空，已使用 HTML 正文的可见文字。' if plain is not None
                                 else 'HTML 已转为可见文字，链接和远程图片未加载。')
                    if parser.images and len(body) < 60:
                        warnings.append('正文主要为图片，请核对原信。')
                elif bank_alert(visible):
                    warnings.append(BANK_NOTICE)
                if '\ufffd' in visible:
                    warnings.append('部分正文字符无法解码，请核对原信。')
        if '\ufffd' in body:
            warnings.append('部分正文字符无法解码，请核对原信。')
    except Exception:
        if body.strip():
            warnings.append('部分正文字符无法解码，请核对原信。')
        else:
            warnings.append('邮件正文无法解码，不生成成品。')
            body = ''
    return clean(body), warnings, notes


def ocr_text(im):
    try:
        if sys.platform == 'darwin':
            binary = HERE / '.runtime' / 'ap-ocr'
            if not binary.is_file():
                return ''
            cmd = [str(binary)]
        else:
            exe = shutil.which('tesseract')
            if not exe:
                return ''
            cmd = [exe, 'stdin', 'stdout', '-l', os.getenv('AP_OCR_LANG', 'eng')]
        buf = io.BytesIO()
        im.save(buf, 'PNG')
        proc = subprocess.run(cmd, input=buf.getvalue(), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              timeout=45, check=True)
        return clean(proc.stdout.decode('utf8', errors='replace'))
    except (OSError, subprocess.SubprocessError):
        return ''


def read_image(data):
    with Image.open(io.BytesIO(data)) as im:
        if im.width * im.height > MAX_PIXELS or getattr(im, 'n_frames', 1) > 1:
            raise ValueError('图片过大或多帧，请拆分后重试。')
        img = ImageOps.exif_transpose(im)
        if 'A' in img.getbands():
            bg = Image.new('RGB', img.size, 'white')
            bg.paste(img.convert('RGB'), mask=img.getchannel('A'))
            return bg
        return img.convert('RGB')


def render(pdf, index, width=1450, cap=5_500_000):
    page = pdf[index]
    try:
        w, h = page.get_size()
        if min(w, h) <= 0 or max(w, h) / min(w, h) > 12:
            raise ValueError('不支持的页面尺寸')
        scale = min(width / w, (cap / (w*h))**.5)
        bmp = page.render(scale=scale, draw_annots=True)
        try:
            return bmp.to_pil().convert('RGB').copy()
        finally:
            bmp.close()
    finally:
        page.close()


def image_for_page(cache, p, width=1450):
    path = cache / str(p['part'])
    if p['image']:
        image = read_image(path.read_bytes())
        image.thumbnail((width, width*2))
        return image
    with pdfium.PdfDocument(_converted(cache,p) if p.get('office') else str(path)) as pdf:
        return render(pdf, p['page']-1, width)


def _read_pages(cache, part, name, data, is_pdf, offset, use_ocr, check_blank=False):
    """Use the same bounded file conversion for both review and Express planning."""
    if not data:
        raise ValueError('文件为空')
    batch = []
    path = cache / str(part)
    path.write_bytes(data)
    part_hash = sha(data)

    def add(index, content, weak, blank=False):
        record = dict(id=offset+len(batch)+1, part=part, file=name, page=index,
                      text=clean(content), image=not is_pdf, sha=part_hash, ocr=weak)
        if blank:
            record['blank'] = True
        batch.append(record)

    if is_pdf:
        with pdfium.PdfDocument(str(path)) as pdf:
            # PDFium can open some owner-protected PDFs without a prompt.
            # Only an explicitly authorized review copy may use those pages.
            if pdfium.raw.FPDF_GetSecurityHandlerRevision(pdf)>=0:
                raise ValueError('protected')
            if not len(pdf) or len(pdf)+offset > MAX_PAGES:
                raise OverflowError()
            for idx in range(len(pdf)):
                page = pdf[idx]
                tp = page.get_textpage()
                try:
                    if tp.count_chars() > 110000:
                        raise OverflowError()
                    text = tp.get_text_range(errors='replace').replace('\r\n','\n')
                finally:
                    tp.close()
                    page.close()
                weak = len(re.sub(r'\W','',text)) < 26 or text.count('\ufffd') > 8
                if weak and use_ocr:
                    text = ocr_text(render(pdf,idx,1800)) or text
                blank = (check_blank and not text.strip() and
                         all(lo == 255 for lo, _ in render(pdf,idx,1720).getextrema()))
                add(idx+1,text,weak,blank)
    else:
        if offset >= MAX_PAGES:
            raise OverflowError()
        im = read_image(data)
        im.thumbnail((2100,2600))
        add(1,ocr_text(im) if use_ocr else '',True)
    return batch


def _render_layout(document, title, express=False):
    """Print our own geometry only. Use native text and re-encode local bitmaps."""
    from reportlab.lib.colors import HexColor
    pages = document['pages']
    font = choose_font(''.join(p['text'] for p in pages))
    stream = io.BytesIO()
    cv = canvas.Canvas(stream,invariant=1)
    images = {}
    for index, page in enumerate(pages,1):
        w,h = page['width'],page['height']
        cv.setPageSize((w,h))
        cv.setFillColor(HexColor('#12655E'))
        cv.setFont('Helvetica-Bold',10)
        cv.drawString(38,h-34,title.upper())
        if express:
            cv.setFillColor(HexColor('#92430E'))
            cv.setFont('Helvetica-Bold',8)
            cv.drawRightString(w-38,h-34,'EXPRESS MODE  /  NOT APPROVED FOR PAYMENT')
        cv.setFillColor(HexColor('#495C70'))
        cv.setFont('Helvetica',8)
        cv.drawString(38,22,'Auto Download')
        cv.drawRightString(w-38,22,f'{index} / {len(pages)}')
        cv.setStrokeColor(HexColor('#BFCDD9'))
        cv.setLineWidth(.6)
        cv.line(38,h-43,w-38,h-43)
        cv.line(38,38,w-38,38)
        next_x=0
        for kind,x,top,a,b,*params in page['ops']:
            y=h-top
            if kind=='box':
                color,border=params
                if color:
                    cv.setFillColor(HexColor(color))
                if border or color:
                    cv.rect(x,y-b,a,b,fill=int(bool(color)),stroke=int(border))
            elif kind=='image':
                key=params[0]
                if key not in images:
                    raw=base64.b64decode(document['images'][key],validate=True)
                    im=read_image(raw)
                    im.thumbnail((2000,2000))
                    images[key]=ImageReader(im)
                cv.drawImage(images[key],x,y-b,a,b)
            elif kind=='text':
                size,color,style=params
                value=printable(font,b)[0]
                width=pdfmetrics.stringWidth(value,font,size)
                scale=min(1,a/(width or 1))
                if style&8:
                    x=next_x
                next_x=x+width*scale
                cv.saveState()
                cv.setFillColor(HexColor(color))
                cv.setStrokeColor(HexColor(color))
                cv.setLineWidth(.026*size)
                pen=cv.beginText()
                pen.setTextTransform(scale,0,.18 if style&2 else 0,1,x,y)
                pen.setFont(font,size)
                pen.setTextRenderMode(2 if style&1 else 0)
                pen.textOut(value)
                cv.drawText(pen)
                if style&4:
                    cv.setLineWidth(.6)
                    cv.line(x,y-1.5,x+scale*width,y-1.5)
                cv.restoreState()
            else:
                raise ValueError('invalid')
        cv.showPage()
    cv.save()
    return stream.getvalue()


def _office_pages(cache,part,name,data,model,offset,express):
    if len(model['pages'])+offset>MAX_PAGES:
        raise OverflowError()
    fmt=model['format']
    raw_hash=sha(data)
    rendered=_render_layout(model,'Word attachment' if fmt in ('doc','docx') else 'Excel attachment',express)
    # Check the converted copy independently from the original attachment.
    digest=sha(rendered)
    (cache/str(part)).write_bytes(data)
    (cache/(str(part)+'.converted')).write_bytes(rendered)
    with pdfium.PdfDocument(rendered) as pdf:
        if len(pdf)!=len(model['pages']):
            raise ValueError('转换后页数不符。')
    return [dict(part=part,page=i,id=offset+i,file=name,text=page['text'],office=fmt,
                 sha=raw_hash,converted=digest,image=False,ocr=False)
            for i,page in enumerate(model['pages'],1)]


def _converted(cache, page):
    data=(cache/(str(page['part'])+'.converted')).read_bytes()
    if sha(data)!=page['converted']:
        raise ValueError('附件缓存已改变，请重新载入原信。')
    return data


def _express_report(raw, cache):
    """Use the browser scanner's bounded parser and grouping rules, with local rendering."""
    mail = parse_eml(raw)
    header, body = mail['headers'], mail.get('printedBody', mail['body'])
    attachments, thread = mail['attachments'], mail.get('thread')
    photos = (not mail['kind'] and not thread
              and sum(a['type']=='pdf' for a in attachments)==1
              and any(a['type']=='image' and not a['inline'] for a in attachments))
    pages, notes, warnings = [], [], []
    art = {'body': [], 'thread': []}
    if 'office' in mail['flags']:
        warnings.append('Word 或 Excel 文件未能完整转换，请核对原件。')
    if 'layout' in mail['flags']:
        warnings.append('HTML 正文未能完整排版，请核对原信。')
    for item in attachments:
        if item.get('inLetter'):
            continue
        name, part = item['file'], item['part']
        data = base64.b64decode(item.pop('base64'), validate=True)
        is_pdf = item['type']=='pdf'
        try:
            if item.get('office'):
                pages.extend(_office_pages(cache,part,name,data,item['office'],len(pages),True))
                continue
            if item['inline']:
                # Preserve small, referenced signature banners with the correct
                # message. Never turn a freestanding photo into signature art.
                w, h = read_image(data).size
                if ((thread or photos) and item.get('embedded') and
                        w <= 1024 and h <= 256 and w >= 2*h):
                    (cache/str(part)).write_bytes(data)
                    art[item['embedded']].append(item)
                    continue
                if max(w,h) <= 460 and min(w,h) <= 145:
                    notes.append('小型内嵌图未装订，需对照原信 · '+name)
                    continue
            verify_white=bool(thread or photos or (not mail['kind'] and len(attachments)==1))
            pages.extend(_read_pages(cache,part,name,data,is_pdf,len(pages),False,verify_white))
        except OverflowError:
            warnings.append(name+' 超出页数或文字上限，已跳过。')
        except Exception:
            warnings.append(name+' 无法读取，可能加密、损坏或格式不支持。')
    decision = plan(mail,pages,express=True)
    plans = decision['plans']
    kind = plans[0]['label'] if plans else mail['kind']
    if not plans and not kind:
        # Retain the standard review UI and OCR for unrelated or ambiguous mail.
        # The caller blocks normal automatic filing when Express rejected a package.
        return None, decision['reason']
    if not plans:
        warnings.append('部分附件无法合并，已暂停极速出件。')
    if decision['reason']=='bank':
        warnings.append(BANK_NOTICE)
    if decision['reason']=='conflict':
        warnings.append(BODY_CONFLICT)
    if kind=='INVOICE':
        if not thread and any(page.get('blank') for page in pages):
            warnings.append('部分附件无法合并，已暂停极速出件。')
        # Recover each invoice/support boundary for the central ledger. Use
        # only PDF pages here, exactly as the shared photo planner does.
        src = [p for p in pages if not p['image'] and not p.get('blank')]
        report = analyze(header['Subject'],body,src,header['From'])
        groups = {i['pages'][0]: i for i in report['invoices'] if i['pages']}
        for package in plans:
            first = package['ids'][0]
            invoice = groups.get(first, {})
            package['invoice'] = invoice.get('pages', [first])
            package['vendor'] = invoice.get('vendor','')
            package['buyer'] = invoice.get('buyer','')
            if package['ids'][:len(package['invoice'])] != package['invoice']:
                raise ValueError('部分附件无法合并，已暂停极速出件。')
    screen = [p['text'] for letter in (mail,thread or {}) for p in letter.get('rich',{}).get('pages',[])]
    if 'printedBody' in mail:
        screen.append(mail['body'])
    if thread:
        screen.extend([*thread['headers'].values(),thread['body']])
    for page in pages:
        text = page.pop('text')
        screen.append(text)
        page.update(sample=text[:650],kind='ATTACHMENT',ocr=False)
    result = dict(headers=header,body=body,files=mail['names'],pages=pages,notes=notes,
                  claim=None,expressKind=kind,screenText=screen,labels=decision['labels'],
                  invoices=[],warnings=warnings,fatal=False,thread=thread,artwork=art,
                  expressPlans=plans,rich=mail.get('rich'))
    for letter in (result,thread):
        if letter:
            note = font_note(letter)
            if note:
                notes.append(note)
    return result, ''


def analyze_mail(raw, cache, use_ocr=True, express=False):
    if not 0 < len(raw) <= MAX_MAIL:
        raise ValueError('邮件为空或超过 32 MiB，已暂停。')
    cache.mkdir(parents=True, exist_ok=True, mode=0o700)
    blocked = ''
    if express:
        result, blocked = _express_report(raw,cache)
        if result:
            return result
    is_msg = raw.startswith(b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1')
    if is_msg:
        try:
            msg = parse_msg(raw)
        except Exception:
            raise ValueError('邮件格式存在异常，请核对是否有缺失附件。') from None
    else:
        msg = BytesParser(policy=policy.default).parsebytes(raw)
    if not any(msg.get(x) for x in ['From','Subject','Message-ID','Date']):
        raise ValueError('无法识别邮件头，请提供原始 EML。')
    headers = {k:clean(', '.join(str(v) for v in msg.get_all(k,[]))) for k in
               ('From', 'To', 'Cc', 'Date', 'Subject', 'Message-ID')}
    body, warnings, notes = parse_content(msg)
    if is_msg and not body:
        warnings.append('邮件正文无法解码，不生成成品。')
    if blocked:
        warnings.append(BANK_NOTICE if blocked=='bank' else
                        BODY_CONFLICT if blocked=='conflict' else '部分附件无法合并，已暂停极速出件。')
    if len(body) > 180_000 or sum(map(len,headers.values())) > 20000:
        raise ValueError('正文或邮件头过长，请人工检查。')
    pages, names, more, seen = [], [], set(), set()
    has_thread = False
    if msg.defects:
        warnings.append('邮件格式存在异常，请核对是否有缺失附件。')
    def parts(m, depth=0):
        if depth > 7:
            raise ValueError('邮件嵌套过深。')
        if m.get_content_type()=='message/rfc822':
            yield m
        elif m.is_multipart():
            for sub in m.iter_parts():
                yield from parts(sub,depth+1)
        elif m.get_content_disposition()=='attachment' or m.get_filename() or m.get_content_maintype() not in ('text','multipart'):
            yield m
    rich=None
    try:
        source_parts=[]
        for part in parts(msg):
            if len(source_parts)>=60:
                raise ValueError('附件超过 60 个，请分批核实。')
            source_parts.append(part)
    except RecursionError:
        raise ValueError('邮件嵌套过深。') from None
    def cid_for(part):
        if part.get_content_maintype()=='image' and part.get_content_disposition() in (None,'inline'):
            return str(part.get('Content-ID','')).strip().strip('<>').lower()
        return ''
    try:
        rich=rich_message(msg.get_body(preferencelist=('html',)),headers,
                          ((cid_for(p),p.get_payload(decode=True)) for p in source_parts if cid_for(p)))
    except Exception:
        warnings.append('HTML 正文未能完整排版，请核对原信。')
    for i, part in enumerate(source_parts, 1):
        if rich and cid_for(part) and cid_for(part) in rich['cids']:
            continue
        if i>60:
            raise ValueError('附件超过 60 个，请分批核实。')
        mime = part.get_content_type()
        name = clean(part.get_filename())[:160] or 'part-'+str(i)
        if name.casefold() in seen:
            name = f'[{i}] '+name
        seen.add(name.casefold())
        if mime.startswith('audio/'):
            more.add('VOICE')
            names.append(name)
            notes.append('语音仅分类，未播放或转写。')
            continue
        if mime == 'message/rfc822':
            has_thread = True
            warnings.append('含嵌套原信，需单独导入所附 EML。')
            names.append(name)
            continue
        data = part.get_payload(decode=True) or b''
        is_pdf = mime == 'application/pdf' or b'%PDF-' in data[:1024]
        is_picture = mime.startswith('image/') or bool(re.search(r'\.(png|jpg|jpeg|tiff?|bmp|webp)$',name,re.I))
        if part.defects:
            warnings.append(name+' 解码存在异常，请复核。')
        try:
            if is_picture and not is_pdf and part.get_content_disposition()!='attachment':
                with Image.open(io.BytesIO(data)) as check:
                    if max(check.size) <= 460 and min(check.size) <= 145:
                        notes.append('小型内嵌图未装订，需对照原信 · '+name)
                        continue
            names.append(name)
            fmt=office.kind(name,mime)
            if fmt:
                try:
                    converted=office.convert(data,fmt)
                    pages.extend(_office_pages(cache,i,name,data,converted,len(pages),False))
                except Exception:
                    warnings.append('Word 或 Excel 文件未能完整转换，请核对原件。')
                continue
            if not is_pdf and not is_picture:
                warnings.append(name+' 暂不支持，请在本机安全转换后复核。')
                continue
            pages.extend(_read_pages(cache,i,name,data,is_pdf,len(pages),use_ocr))
        except OverflowError:
            warnings.append(name+' 超出页数或文字上限，已跳过。')
        except Exception:
            if name not in names:
                names.append(name)
            warnings.append(name+' 无法读取，可能加密、损坏或格式不支持。')
    if any(p['ocr'] for p in pages):
        warnings.append('存在扫描件或低文字量页面，请人工确认页码、字段和附件后再生成。')
    original_body = body
    if rich:
        body = rich.pop('bodyText')
        if bank_alert(original_body):
            warnings.append(BANK_NOTICE)
        if body_conflict(headers['Subject'], original_body, body, pages):
            warnings.append(BODY_CONFLICT)
    result = analyze(headers['Subject'], body, pages, headers['From'],
                     alternate_bank_alert=BANK_NOTICE in warnings)
    labels=set(result['labels'])|more
    if more and len(labels)>1:
        labels.discard('UNKNOWN')
    if 'INVOICE' in labels and not result['invoices']:
        warnings.append('未确定发票页，请指定页码或检查外链。')
    if re.search(r'https?://',body) and not pages and re.search(r'\binvoice|发票',body+' '+headers['Subject'],re.I):
        warnings.append('可能是外链发票，未访问任何链接。')
    # Keep full text for local name matching, even on pages with more than 650 characters.
    screen_text=[p['text'] for p in pages]
    if rich:
        screen_text.append(original_body)
        screen_text.extend(p['text'] for p in rich['pages'])
    if has_thread:
        # Preserve payroll screening on the review path too, even when a
        # second concern (for example a bank alert) blocked Express filing.
        try:
            thread=parse_eml(raw).get('thread')
        except ValueError:
            thread=None
        if thread:
            screen_text.extend([*thread['headers'].values(),thread['body']])
            screen_text.extend(p['text'] for p in thread.get('rich',{}).get('pages',[]))
    claim=analyze_claim(headers['Subject'],body,pages)
    if claim:
        labels.difference_update({'UNKNOWN','INVOICE','RECEIPT'})
        labels.add(claim['kind'])
        # A claim is a single package. Never auto-file receipt pages as separate invoices.
        result['invoices']=[]
        # Several explicitly labelled receipt references are normal on the form.
        row_markers={f"{p['file']} 第{p['page']}页：同一页出现多个主编号，须人工核实或拆页"
                     for p in pages if p['id'] in claim['formPages'] and len(claim['lines'])>1}
        result['warnings']=[w for w in result['warnings'] if w not in row_markers and not
                            w.endswith(('无法识别文种或续页归属','缺少可读文本，需 OCR 或人工查看'))]
        for p in pages:
            result['kinds'][p['id']]=claim['kind'] if p['id'] in claim['formPages'] else 'RECEIPT'
    for p in pages:
        p['kind']=result['kinds'].get(p['id'],'UNKNOWN')
        p['sample']=p.pop('text')[:650]
    report_note = font_note(dict(headers=headers, body=body))
    if report_note:
        notes.append(report_note)
    return dict(headers=headers,body=body,files=names,pages=pages,notes=notes,rich=rich,
                claim=claim,screenText=screen_text,
                warnings=list(dict.fromkeys(warnings+result['warnings'])),labels=sorted(labels),
                invoices=result['invoices'], fatal=any('正文无法解码' in w for w in warnings))


def choose_font(text):
    locations = []
    if sys.platform=='darwin':
        locations=['/System/Library/Fonts/Supplemental/Arial Unicode.ttf',
                   '/System/Library/Fonts/STHeiti Light.ttc','/System/Library/Fonts/Supplemental/Arial.ttf']
    elif sys.platform=='win32':
        base=Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'
        locations=[base/'msyh.ttc',base/'simsun.ttc',base/'arial.ttf']
    else:
        locations=['/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
                   '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',
                   '/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc']
    if os.environ.get('AP_FONT'):
        locations.insert(0,os.environ['AP_FONT'])
    required = set(map(ord,re.sub(r'\s','',text)))
    best, fewest = None, None
    for i, path in enumerate(locations):
        font='APFont'+str(i)
        if not Path(path).is_file():
            continue
        try:
            if font not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont(font,str(path)))
            missing = len(required - set(pdfmetrics.getFont(font).face.charWidths))
        except Exception:
            continue
        if not missing:
            return font
        if fewest is None or missing < fewest:
            best, fewest = font, missing
    if all(ord(c)<128 for c in text):
        return 'Helvetica'
    if best:
        # A few characters (for example emoji) are missing from every font: use the closest
        # font and replace only those characters, so one symbol never blocks a whole email.
        return best
    raise ValueError('当前字体缺少部分字符。请设置支持原信字符的 AP_FONT 字体后重试。')


def missing_chars(font, text):
    """Characters of text that the chosen font cannot draw (whitespace excluded)."""
    chars = set(re.sub(r'\s','',text))
    if font == 'Helvetica':
        return {c for c in chars if ord(c) >= 128}
    widths = pdfmetrics.getFont(font).face.charWidths
    return {c for c in chars if ord(c) not in widths}


def printable(font, text):
    """Replace characters the font cannot draw with a visible box (or ? if the box is missing too)."""
    gaps = missing_chars(font, text)
    if not gaps:
        return text, 0
    mark = '\u25a1' if not missing_chars(font, '\u25a1') else '?'
    return ''.join(mark if c in gaps else c for c in text), sum(text.count(c) for c in gaps)


def font_note(report):
    """Operator note when the email PDF will show some characters as boxes."""
    hdr = report['headers']
    text = report['body'] + ''.join(k + hdr.get(k, '') for k in ('From','To','Cc','Date','Subject','Message-ID'))
    try:
        _, count = printable(choose_font(text), text)
    except ValueError:
        return ''
    return f'正文有 {count} 个字符无法用当前字体显示，PDF 中以 □ 代替，请对照原信。' if count else ''


def email_pdf(report, body_only=False, text_override=None, *, title='SOURCE EMAIL', artwork=(), cache=None):
    if report.get('rich') and not body_only and text_override is None:
        return _render_layout(report['rich'],title,bool(report.get('expressKind')))
    compact=report.get('expressKind')=='INVOICE' or report.get('reviewCopy')
    hdr=report['headers']
    text=report['body'] if text_override is None else text_override
    if not text and body_only:
        raise ValueError('空正文不能作为发票。')
    fields=[] if body_only else [(key,hdr[key]) for key in ('From','To','Cc','Date','Subject','Message-ID') if hdr[key]]
    font=choose_font(text+''.join(x+y for x,y in fields))
    text=printable(font,text)[0]
    fields=[(k,printable(font,v)[0]) for k,v in fields]
    stream=io.BytesIO()
    c=canvas.Canvas(stream,pagesize=(612,792),invariant=1)
    c.setTitle('Auto Download | Local trial')
    number=0
    def new():
        nonlocal number
        if number:
            c.showPage()
        number+=1
        if number>80:
            raise ValueError('正文超出 80 页，需人工检查。')
        if not body_only:
            c.setFillColorRGB(.05,.36,.34)
            c.setFont('Helvetica-Bold',11)
            if report.get('reviewCopy'):
                c.drawString(42,751,title+'  /  Auto Download')
            elif report.get('expressKind'):
                c.setFillColorRGB(.53,.26,.04)
                c.drawString(42,751,title+'  /  EXPRESS MODE  /  NOT APPROVED FOR PAYMENT')
            else:
                c.drawString(42,751,'SOURCE EMAIL  /  Auto Download  /  LOCAL TRIAL')
            c.drawRightString(568,751,str(number))
            c.setStrokeColorRGB(.68,.78,.8)
            c.line(42,738,568,738)
        c.setFont(font,10)
        c.setFillColorRGB(.09,.17,.22)
        return 742 if body_only else 715
    def signature(item,y):
        data=(cache/str(item['part'])).read_bytes()
        if sha(data)!=item['sha']:
            raise ValueError('附件缓存已改变，请重新载入原信。')
        image=read_image(data)
        scale=min(.55,410/image.width,51/image.height)
        w,h=image.width*scale,image.height*scale
        if y-h<48:
            y=new()
        c.drawImage(ImageReader(image),42,y-h,w,h)
        return y-h-6

    y=new()
    lines=[k+': '+v for k,v in fields]+([''] if fields else [])+(text or '[No message body]').expandtabs(4).splitlines()
    remaining=list(artwork)
    space=False
    for para in lines:
        if compact:
            para=para.strip()
            if not para:
                if not space:
                    y-=3
                space=True
                continue
            space=False
            logo=next((a for a in remaining if para=='[cid:'+a['cid']+']'
                       or a['alt'] and para=='['+a['alt']+']'),None)
            if logo:
                y=signature(logo,y)
                remaining.remove(logo)
                continue
        offsets=[0]
        x=0
        for n,ch in enumerate(para):
            cw=pdfmetrics.stringWidth(ch,font,10)
            if x+cw>524:
                offsets.append(n)
                x=0
            x+=cw
        offsets.append(len(para))
        for a,b in zip(offsets,offsets[1:]):
            if y<48:
                y=new()
            c.drawString(42,y,para[a:b])
            y-=12.35 if compact else 14
    for logo in remaining:
        y=signature(logo,y)
    c.save()
    return stream.getvalue()


def make_review_copy(raw, cache, *, passwords=None):
    """Re-parse the original in a disposable directory, separate from filing evidence."""
    mail = parse_eml(raw, global_copy=True, passwords=passwords or {})
    pages, artwork = [], {'body': [], 'thread': []}
    for item in mail['attachments']:
        if item.get('inLetter'):
            continue
        name, part = item['file'], item['part']
        data = base64.b64decode(item.pop('base64'), validate=True)
        if item.get('office'):
            pages.extend(_office_pages(cache,part,name,data,item['office'],len(pages),False))
            continue
        # Keep small signature banners with their own letter. Never discard
        # unreferenced images or treat a freestanding photo as a signature.
        scope = item.get('embedded')
        letter_source = mail['thread'] if scope=='thread' else mail
        if scope and not letter_source.get('rich'):
            w,h = read_image(data).size
            if w<=1024 and h<=256 and w>=2*h:
                (cache/str(part)).write_bytes(data)
                artwork[scope].append(item)
                continue
        pdf = PdfReader(io.BytesIO(data)) if item['type']=='pdf' else None
        if pdf is not None and pdf.is_encrypted:
            raise ValueError('无法完整读取邮件及附件，请检查格式、加密或损坏情况。')
        converted = _read_pages(cache,part,name,data,pdf is not None,len(pages),False)
        if pdf is not None and len(converted)!=len(pdf.pages):
            raise ValueError('转换后页数不符。')
        pages.extend(converted)
    decision = copy_plan(mail,pages)
    if decision['reason']!='globalCopy':
        raise ValueError({'bank': BANK_NOTICE, 'office': 'Word 或 Excel 文件未能完整转换，请核对原件。',
                          'layout': 'HTML 正文未能完整排版，请核对原信。'}.get(
                              decision['reason'],'无法完整读取邮件及附件，请检查格式、加密或损坏情况。'))
    ids = decision['review']['copyIds']
    if sorted(ids)!=list(range(1,len(pages)+1)):
        raise ValueError('存在无效页码。')
    screen = [*mail['names'], *(p['text'] for p in pages)]
    def letter(source):
        screen.extend([*source['headers'].values(), source['body']])
        screen.extend(p['text'] for p in source.get('rich',{}).get('pages',[]))
        return dict(headers=source['headers'], body=source.get('printedBody',source['body']),
                    rich=source.get('rich'), reviewCopy=True)
    report = dict(letter(mail),pages=pages,artwork=artwork)
    if mail.get('thread'):
        report['thread'] = letter(mail['thread'])
    data,count = make_package(report,cache,ids,[],review_copy=True)
    return data,count,screen


def _marked_page(writer, page):
    """Reserve a visible footer below inert content, including converted text and email pages."""
    width,height = float(page.mediabox.width),float(page.mediabox.height)
    w = max(350,width)
    out = writer.add_blank_page(width=w,height=height+25)
    out.merge_translated_page(page,(w-width)/2,25)
    stream = io.BytesIO()
    cv = canvas.Canvas(stream,pagesize=(w,25),invariant=1)
    cv.setFillColorRGB(.54,.18,.03)
    cv.rect(0,0,w,25,stroke=0,fill=1)
    cv.setFillColorRGB(1,1,1)
    cv.setFont('Helvetica-Bold',10)
    cv.drawCentredString(w/2,9,'EXPRESS MODE / REVIEW COPY / NOT FOR PAYMENT')
    cv.save()
    out.merge_page(PdfReader(io.BytesIO(stream.getvalue())).pages[0])


def make_package(report, cache, invoice_ids, supporting, body_invoice='', *, review_copy=False):
    """Rasterize untrusted pages, no links, JS, embedded files or macros in output."""
    body_invoice=body_invoice.replace('\r\n','\n').replace('\r','\n').strip()
    if report.get('fatal'):
        raise ValueError('原信正文不可用，请补件。')
    if (not review_copy and bool(invoice_ids)==bool(body_invoice)) or len(set(invoice_ids+supporting))!=len(invoice_ids+supporting):
        raise ValueError('请选一组发票页或正文发票，且页码不能重复。')
    lookup={p['id']:p for p in report['pages']}
    allids=invoice_ids+supporting
    if not set(allids)<=set(lookup):
        raise ValueError('存在无效页码。')
    if body_invoice and body_invoice not in report['body'].replace('\r\n','\n').replace('\r','\n'):
        raise ValueError('正文发票必须是原文中连续、未经修改的区块。')
    for part, expected_hash in {(lookup[k]['part'],lookup[k]['sha']) for k in allids}:
        if sha((cache/str(part)).read_bytes()) != expected_hash:
            raise ValueError('附件缓存已改变，请重新载入原信。')
    writer=PdfWriter()
    title = 'Auto Download | EXPRESS MODE' if report.get('expressKind') else 'Auto Download | Local trial'
    if review_copy:
        title='Auto Download | REVIEW COPY / NOT FOR PAYMENT'
    writer.add_metadata({'/Creator': 'Auto Download', '/Title': title})
    def add_page(page):
        if review_copy:
            _marked_page(writer,page)
        else:
            writer.add_page(page)
    def append(data):
        reader=PdfReader(io.BytesIO(data))
        for page in reader.pages:
            add_page(page)
        return len(reader.pages)
    expected=0
    if body_invoice:
        expected+=append(email_pdf(report, True, body_invoice))
    thread=report.get('thread')
    artwork=report.get('artwork',{})
    sections=[]
    if report.get('expressKind')=='INVOICE':
        sections.append(('Invoice',0))
    conversions={}
    for index in allids:
        # Only the shared thread planner can allow a white trailing sheet.
        # Its original ID still participates in source and duplicate checks.
        if not review_copy and thread and lookup[index].get('blank'):
            continue
        if review_copy and lookup[index]['page']==1:
            sections.append((lookup[index]['file'],expected))
        elif not review_copy and len(sections)==1 and lookup[index]['image']:
            sections.append(('Supporting photos',expected))
        source=lookup[index]
        if source.get('office'):
            # Only our inert, newly generated PDFs can follow this vector path.
            key=source['part']
            if key not in conversions:
                conversions[key]=PdfReader(io.BytesIO(_converted(cache,source)))
            add_page(conversions[key].pages[source['page']-1])
            expected+=1
            continue
        im=image_for_page(cache,lookup[index],1720)
        width,height=im.size
        scale=min(612/width,792/height) if height>=width else min(792/width,612/height)
        w,h=width*scale,height*scale
        encoded=io.BytesIO()
        im.save(encoded,'JPEG',quality=94,subsampling=0,optimize=False)
        encoded.seek(0)
        buf=io.BytesIO()
        # Add a separate footer outside the source image so its entire contents stay visible.
        footer=20 if report.get('expressKind') else 0
        cv=canvas.Canvas(buf,pagesize=(w,h+footer),invariant=1)
        cv.drawImage(ImageReader(encoded),0,footer,w,h)
        if footer:
            cv.setFillColorRGB(.53,.26,.04)
            cv.setFont('Helvetica-Bold',min(9,w/28))
            cv.drawCentredString(w/2,7,'EXPRESS MODE / NOT APPROVED FOR PAYMENT')
        cv.showPage()
        cv.save()
        expected+=append(buf.getvalue())
    if thread:
        sections.append(('Attached email thread',expected))
        expected+=append(email_pdf(thread if review_copy else dict(thread,expressKind='INVOICE'), title='ATTACHED EMAIL THREAD',
                                   artwork=artwork['thread'],cache=cache))
    title='Covering email' if thread else 'Source email'
    if sections or review_copy:
        sections.append((title,expected))
    expected+=append(email_pdf(report,title=title.upper(),artwork=artwork.get('body',()),cache=cache))
    if review_copy and expected>MAX_PAGES:
        raise ValueError('成品页数不符。')
    for label,index in sections:
        writer.add_outline_item(label,index)
    result=io.BytesIO()
    writer.write(result)
    data=result.getvalue()
    if len(data)>128*1024**2:
        raise ValueError('成品体积超过 128 MiB，请核对页数。')
    with pdfium.PdfDocument(data) as check:
        if len(check)!=expected or expected<(1 if review_copy else 2):
            raise ValueError('成品页数不符。')
        for k in range(expected):
            render(check,k,120,30000)
    return data,expected
