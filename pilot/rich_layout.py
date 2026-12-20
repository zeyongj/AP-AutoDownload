"""Local-only, paginated drawing commands shared by ReportLab and the browser.

All coordinates are in points from the top left. No markup, font files, active
objects or URLs reach a renderer. The text channel is independent of line wraps.
"""
import base64
import hashlib
import math
import re
import struct
from unicodedata import east_asian_width, combining

MAX_PAGES = 80
MAX_TEXT = 180000
INK = '#1A2D43'
ACCENT = '#12655E'
MUTED = '#4B6075'


def check(ok, reason='limit'):
    if not ok:
        raise ValueError(reason)


def number(n, default=0):
    value = float(n if n is not None else default)
    check(math.isfinite(value))
    return value


def color(v, default=''):
    return v if isinstance(v, str) and re.fullmatch(r'#[0-9a-fA-F]{6}', v) else default


def image_size(data):
    # Read only the dimension records. The actual decoders must also validate.
    if data.startswith(b'\x89PNG\r\n\x1a\n') and data[12:16] == b'IHDR':
        return struct.unpack('>II', data[16:24])
    if data.startswith(b'\xff\xd8'):
        pos = 2
        while pos + 9 <= len(data) and data[pos] == 255:
            pos += 1
            while pos < len(data) and data[pos] == 255:
                pos += 1
            if data[pos] in (192, 193, 194):
                h, w = struct.unpack('>HH', data[pos+4:pos+8])
                return w, h
            size = int.from_bytes(data[pos+1:pos+3], 'big')
            check(size >= 2, 'unsupported')
            pos += size + 1
    raise ValueError('unsupported')


def width(c):
    if combining(c):
        return 0
    if east_asian_width(c) in ('W', 'F'):
        return 1.02
    if c in " iIl.,:;!'|[]":
        return .31
    if c in 'mwMW@%&#':
        return .91
    if c.isupper():
        return .72
    return .59


def lines(block, available):
    """Wrap whole words where possible and retain styled runs on the same line."""
    check(available >= 10)
    runs = block.get('runs') or [block]
    out, row, used, size = [], [], 0, 10

    def flush():
        nonlocal row, used, size
        h = max((r[2] for r in row), default=size) * 1.35
        out.append((row, used, h))
        row, used = [], 0

    def write(token, advance):
        nonlocal used
        if row and row[-1][2:] == style:
            row[-1][0] += token
            row[-1][1] += advance
        else:
            row.append([token, advance, *style])
        used += advance

    for run in runs:
        fmt = {**block, **run}
        size = min(42, max(7, number(fmt.get('size'), 10)))
        flags = int(bool(fmt.get('bold'))) + 2*bool(fmt.get('italic')) + 4*bool(fmt.get('underline'))
        style = [size, color(fmt.get('color'), INK), flags]
        unit = size * (1.05 if flags & 1 else 1)
        text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u202a-\u202e\u2066-\u2069]', '',
                      str(run.get('text', ''))).replace('\r','').replace('\t','    ')
        check(len(text) <= MAX_TEXT)
        for token in re.findall(r'\n|[^\S\n]+|\S+', text):
            if token == '\n':
                flush()
                continue
            advance = sum(width(c) for c in token)*unit
            if used and used+advance > available:
                flush()
                if token.isspace():
                    continue
            if advance <= available:
                write(token, advance)
            else:
                # Do not break a money amount across two lines in a narrow cell.
                if re.fullmatch(r'[($€£¥+\-−]*[\d,.]+[%)]?', token):
                    check(advance <= available*1.45, 'unsupported')
                    write(token, available)
                    continue
                for c in token:
                    n = width(c)*unit
                    check(n <= available, 'unsupported')
                    if used+n > available:
                        flush()
                    write(c,n)
            check(len(out) < 9000)
    if row or not out:
        flush()
    return out


def plain(block):
    return ''.join(r.get('text','') for r in block.get('runs') or [block]).strip()


def align(block, space):
    return max(0,space) * {'center':.5, 'right':1}.get(block.get('align'),0)


class Layout:
    def __init__(self, wide=False):
        self.w,self.h = (792,612) if wide else (612,792)
        self.left, self.right, self.top, self.bottom = 38, self.w-38, 56, self.h-50
        self.pages, self.images, self.used, self.refs = [], [], {}, set()
        self.length = self.bytes = self.pixels = self.commands = 0
        self.page = None

    def add(self, op):
        self.commands += 1
        check(self.commands <= 60000)
        self.page['ops'].append(op)

    def space(self, height):
        check(0 <= height <= self.bottom-self.top)
        if self.page is None or self.y+height > self.bottom:
            check(len(self.pages) < MAX_PAGES)
            self.page = dict(width=self.w,height=self.h,ops=[],text=[])
            self.pages.append(self.page)
            self.y = self.top

    def text(self, value):
        if value:
            self.length += len(value)
            check(self.length <= MAX_TEXT + 24000)
            self.page['text'].append(value)

    def picture(self, b, available):
        raw = b['data']
        check(0 < len(raw) <= 8*1024**2)
        key = hashlib.sha256(raw).digest()
        if key not in self.used:
            w,h = image_size(raw)
            self.bytes += len(raw)
            self.pixels += w*h
            check(0 < w <= 12000 and 0 < h <= 12000 and w*h <= 16000000 and
                  self.pixels <= 40000000 and self.bytes <= 12*1024**2 and len(self.images) < 80)
            self.used[key] = (len(self.images),w,h)
            self.images.append(base64.b64encode(raw).decode('ascii'))
        index,w,h = self.used[key]
        if b.get('cid'):
            self.refs.add(b['cid'].lower())
        dw,dh = number(b.get('width')),number(b.get('height'))
        scale = min(available/w, (self.bottom-self.top-20)/h,
                    dw/w if dw>0 else math.inf, dh/h if dh>0 else math.inf,
                    .75 if max(dw,dh)<=0 else 4)
        return ['image',align(b,available-w*scale),0,w*scale,h*scale,index]

    def draw_line(self, b, line, x, y, available):
        segments, used, height = line
        x += align(b,available-used)
        # Bit 8 connects runs within this line. Both PDF writers use their
        # actual font advances so a style change never inserts a large gap.
        follow = False
        for value, advance, size, col, flags in segments:
            if value.strip():
                self.add(['text',x,y+height*.77,advance,value,size,col,flags | (8 if follow else 0)])
            follow = bool(value.strip())
            x += advance

    def paragraph(self,b):
        indent = min((self.right-self.left)/2, max(0,number(b.get('indent'))))
        x = self.left+indent
        available = self.right-x
        self.y += min(40,max(0,number(b.get('before'))))
        if b['type']=='image':
            op = self.picture(b, available)
            self.space(op[4])
            op[1] += x
            op[2] = self.y
            self.add(op)
            self.y += op[4]
        else:
            wrapped = lines(b,available)
            for line in wrapped:
                height = line[2]
                self.space(height)
                if color(b.get('bg')):
                    self.add(['box',x,self.y,available,height,b['bg'],False])
                self.draw_line(b,line,x,self.y,available)
                # Newline inside the visual text of a paragraph never drops words.
                self.text(''.join(run[0] for run in line[0]).strip())
                self.y += height
        self.y += min(48,max(0,number(b.get('after'),5)))

    def table(self,b):
        rows = b['rows']
        if not rows:
            return
        # Place merged cells on a logical grid, then paginate whole rowspan groups.
        cells, occupied = [], {}
        cols = 0
        groups = []
        end = 0
        check(len(rows) <= 2000)
        for i,row in enumerate(rows):
            if i >= end:
                groups.append([i,i+1])
            end = max(end,i+1)
            j = 0
            for cell in row:
                while occupied.get(j,0)>i:
                    j+=1
                span = int(cell.get('span',1))
                down = int(cell.get('rowspan',1))
                check(1 <= span <= 36 and 1 <= down <= len(rows)-i and j+span <= 36)
                for k in range(j,j+span):
                    check(occupied.get(k,0)<=i,'unsupported')
                    occupied[k]=i+down
                cells.append((i,j,span,down,cell))
                j+=span
                cols=max(cols,j)
                end=max(end,i+down)
            groups[-1][1]=end
        check(cols and len(cells)<=15000)
        available = self.right-self.left
        weights = b.get('widths') or []
        if len(weights)!=cols or not all(number(x)>0 for x in weights):
            weights = [5.0]*cols
            for _,j,span,_,cell in cells:
                if span==1:
                    weights[j]=max(weights[j],min(40,len(plain(cell))**.82+3))
        weights = [min(10000,number(v)) for v in weights]
        minimum = min(42,available/cols*.82)
        unit = (available-minimum*cols)/sum(weights)
        stops = [self.left]
        for weight in weights:
            stops.append(stops[-1]+minimum+weight*unit)
        heights = [7.0]*len(rows)
        content = [[] for _ in rows]
        for i,j,span,down,cell in cells:
            room = stops[j+span]-stops[j]-10
            image = self.picture(cell['image'],room) if cell.get('image') else None
            wrapped = lines(cell,room) if plain(cell) else []
            height = sum(line[2] for line in wrapped)+9+(image[4]+3 if image else 0)
            heights[i+down-1] += max(0,height-sum(heights[i:i+down]))
            content[i].append((cell,stops[j],room,down,image,wrapped))
        header = max(0,min(len(rows),int(b.get('header',0))))
        if any(start<header<stop for start,stop in groups):
            header=0

        def draw(start,stop,repeat=False):
            for i in range(start,stop):
                values = []
                for cell,x,room,down,image,wrapped in content[i]:
                    h = sum(heights[i:i+down])
                    fill = color(cell.get('bg'), '#EAF1F7' if i<header else '')
                    self.add(['box',x,self.y,room+10,h,fill,bool(cell.get('border',b.get('border',True)))])
                    top = self.y+4
                    if image:
                        self.add(['image',x+5+image[1],top,*image[3:]])
                        top += image[4]+3
                    for line in wrapped:
                        self.draw_line(cell,line,x+5,top,room)
                        top += line[2]
                    if plain(cell):
                        values.append(plain(cell))
                if not repeat:
                    self.text(' '.join(values))
                self.y += heights[i]

        head_height = sum(heights[:header])
        if header and header<len(rows):
            first_stop = next(stop for start,stop in groups if start==header)
            self.space(head_height+sum(heights[header:first_stop]))
        for start,stop in groups:
            h = sum(heights[start:stop])
            old=self.page
            self.space(h)
            if start>=header and header and self.page is not old:
                check(h+head_height<=self.bottom-self.top)
                draw(0,header,True)
            draw(start,stop)
        self.y += 9

    def render(self,blocks):
        self.y=0
        for b in blocks:
            if b['type']=='break':
                self.page=None
            elif b['type']=='table':
                self.table(b)
            else:
                self.paragraph(b)
        check(self.pages and any(p['ops'] for p in self.pages),'unsupported')
        for p in self.pages:
            p['text']='\n'.join(p['text'])
            check(len(p['text'])<=110000)
        return dict(pages=self.pages,images=self.images,cids=sorted(self.refs))


def letter_layout(blocks,headers):
    lines = [dict(type='p',text=headers.get('Subject') or '(No subject)',size=17,bold=True,after=9)]
    for name in ('From','To','Cc','Date','Message-ID'):
        if headers.get(name):
            lines.append(dict(type='p',runs=[
                dict(text=name+'    ',color=ACCENT,size=9,bold=True),
                dict(text=headers[name],color=MUTED,size=9)],after=3))
    lines.append(dict(type='p',text='',size=7,bg='#EAF1F7',before=4,after=12))
    return Layout().render(lines+blocks)
