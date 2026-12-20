"""Convert email markup to a bounded, inert print model. No browser DOM or I/O.

Only typed text, numeric geometry, RGB colors and supplied MIME images can
enter the model. The visible text used by AP rules remains a separate input.
"""
from html.parser import HTMLParser
import re


_STRUCTURED = re.compile(
    r'<(?:table|h[1-6]|style|blockquote|pre|ol|ul|dl|img|v:imagedata|hr|font|b|strong|i|em|u|a|'
    r's|strike|del|object|svg|canvas|embed|input|select|textarea)\b|\b(?:align|style|bgcolor)\s*=', re.I)
_VOID = set('area base br col embed hr img input link meta param source track wbr v:imagedata'.split())
_IGNORE = set('head title script style noscript template iframe audio video'.split())
_BLOCK = set(('html body address article aside blockquote caption center dd div dl dt fieldset figure '
              'figcaption footer header h1 h2 h3 h4 h5 h6 li main ol p pre section ul').split())
_ATTRS = set(('id class hidden style color bgcolor size width height align border colspan rowspan '
              'start value src alt span type').split())
_CONTROL = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u202a-\u202e\u2066-\u2069]')
_SPACES = re.compile(r'[\t\n\r\f ]+')
_COLOR = {
    'black':'000000', 'white':'ffffff', 'red':'ff0000', 'blue':'0000ff',
    'navy':'000080', 'green':'008000', 'gray':'808080', 'grey':'808080',
    'teal':'008080', 'maroon':'800000', 'purple':'800080', 'silver':'c0c0c0',
    'orange':'ffa500', 'yellow':'ffff00', 'darkred':'8b0000', 'darkgreen':'006400',
}
_RUN = ('bold', 'italic', 'underline', 'color', 'size')
_PARA = ('align', 'indent', 'before', 'after', 'bg')
_INHERIT = (*_RUN, 'align', 'indent', 'bg', 'pre')


def wants_html(source):
    """Leave simple text paragraphs on the existing compact letter path."""
    return bool(source and '<' in source and _STRUCTURED.search(source))


class _Node:
    __slots__ = ('tag', 'attrs', 'children', 'style')

    def __init__(self, tag, attrs=()):
        self.tag = tag
        self.attrs = {k: v or '' for k, v in attrs if k in _ATTRS}
        if len(self.attrs.get('class','')) > 512 or len(self.attrs.get('id','')) > 512:
            raise ValueError('limit')
        self.children = []
        self.style = {}


class _Tree(HTMLParser):
    """Tolerate omitted closing tags in common Outlook and exported table HTML."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = [_Node('root')]
        self.styles = []
        self.nodes = self.text_size = self.css_size = 0

    def _close(self, tags, boundary=()):
        for i in range(len(self.stack)-1, 0, -1):
            tag = self.stack[i].tag
            if tag in boundary:
                return
            if tag in tags:
                del self.stack[i:]
                return

    def handle_starttag(self, tag, attrs):
        self.nodes += 1
        if self.nodes > 24000 or len(self.stack) > 72 or len(attrs) > 100:
            raise ValueError('limit')
        if tag == 'body':
            self._close({'head'})
        elif tag in ('tr','td','th','thead','tbody','tfoot'):
            self._close({'td','th'}, {'table','tr'})
            if tag not in ('td','th'):
                self._close({'tr'}, {'table'})
            if tag not in ('tr','td','th'):
                self._close({'thead','tbody','tfoot'}, {'table'})
        elif tag == 'li':
            self._close({'li'}, {'ul','ol'})
        elif tag in _BLOCK or tag == 'table':
            self._close({'p'}, {'td','th','table'})
        node = _Node(tag, attrs)
        self.stack[-1].children.append(node)
        if tag not in _VOID:
            self.stack.append(node)

    def handle_endtag(self, tag):
        if tag not in _VOID:
            self._close({tag})

    def handle_data(self, data):
        if self.stack[-1].tag == 'style':
            self.css_size += len(data)
            if self.css_size > 240000:
                raise ValueError('limit')
            if not any(n.tag in ('template','noscript','iframe') for n in self.stack):
                self.styles.append(data)
        elif not any(n.tag in _IGNORE for n in self.stack):
            self.text_size += len(data)
            if self.text_size > 300000:
                raise ValueError('limit')
            self.stack[-1].children.append(_CONTROL.sub('', data))


def _color(value):
    value = value.strip().lower()
    if value in _COLOR:
        return '#'+_COLOR[value]
    if re.fullmatch(r'#[a-f\d]{3}', value, re.ASCII):
        return '#' + ''.join(ch*2 for ch in value[1:])
    if re.fullmatch(r'#[a-f\d]{6}', value, re.ASCII):
        return value
    rgb = re.fullmatch(r'rgb\( *(\d{1,3}) *, *(\d{1,3}) *, *(\d{1,3}) *\)', value)
    if rgb and max(map(int, rgb.groups())) <= 255:
        return '#%02x%02x%02x' % tuple(map(int, rgb.groups()))
    return None


def _pt(value, em=10, base=None):
    """Map CSS or legacy HTML lengths to positive, bounded print points."""
    item = re.fullmatch(r'(\d{0,5}\.?\d{1,5})(px|pt|pc|em|rem|cm|mm|in|%)?', value.strip().lower())
    if not item:
        return None
    n, unit = item.groups()
    if unit == '%' and base is None:
        return None
    scale = {'pt':1, 'pc':12, 'em':em, 'rem':10, 'cm':72/2.54, 'mm':72/25.4,
             'in':72, '%':(base or 0)/100}.get(unit, 0.75)
    return min(1200, round(float(n)*scale, 3))


def _count(value, default, maximum):
    if not re.fullmatch('[0-9]+', value):
        return default
    if len(value) > 7 or int(value) > maximum:
        raise ValueError('limit')
    return int(value) or default


_PROPERTIES = set(('color background background-color font font-weight font-size font-style '
                   'text-decoration text-decoration-line text-align white-space margin-left margin-top '
                   'margin-bottom margin width height display visibility mso-hide page-break-before '
                   'page-break-after break-before break-after border border-width border-style').split())


def _declarations(text):
    properties = {}
    for raw in text.split(';'):
        name, _, value = raw.partition(':')
        name = name.strip().lower()
        if name in _PROPERTIES and 0 < len(value) <= 300:
            properties[name] = value.lower().replace('!important', '').strip()
    return properties


def _token(fragment):
    """Support tag, class, ID and tag.class selectors, including p.MsoNormal."""
    match = re.fullmatch(r'([\w-]*)([.#][\w-]+)?', fragment)
    return (match[1].lower(), match[2] or '') if match else None


def _matches(node, fragment):
    tag, name = fragment
    if tag and tag != node.tag:
        return False
    if name.startswith('#'):
        return node.attrs.get('id') == name[1:]
    return not name or name[1:] in node.attrs.get('class','').split()


class _Rules:
    """Small print-only CSS subset. Discard imports, URLs, fonts and at-rules."""

    def __init__(self, styles):
        self.by_key = {}
        self.remaining = 500000
        text = '\n'.join(styles).replace('<!--','').replace('-->','')
        text = re.sub(r'/\*.*?(?:\*/|\Z)', '', text, flags=re.S)
        # Split at braces in a single pass. Skip the bodies of @media, @font-face etc.
        entities = re.split('([{}])', text)
        depth, selectors, rules = 0, '', []
        for text, token in zip(entities[::2], entities[1::2]):
            if token == '{':
                if depth == 0:
                    selectors = text.rsplit(';',1)[-1]
                depth += 1
            else:
                depth = max(0, depth-1)
                if depth or selectors.lstrip().startswith('@'):
                    continue
                props = _declarations(text)
                if not props:
                    continue
                for selector in selectors.split(','):
                    pieces = selector.replace('>', ' ').replace(':link','').split()
                    if not 1 <= len(pieces) <= 4 or len(selector) > 200:
                        continue
                    tokens = [_token(x) for x in pieces]
                    if None in tokens:
                        continue
                    score = sum((100 if name.startswith('#') else 10 if name else 0)+int(bool(tag))
                                for tag,name in tokens)
                    rules.append((score, tokens, props))
                    if len(rules) > 1800:
                        raise ValueError('limit')
        for rank, (_, tokens, props) in enumerate(sorted(rules, key=lambda r:r[0])):
            tag, name = tokens[-1]
            self.by_key.setdefault(name or tag, []).append((rank, tokens, props))

    def apply(self, node, parents):
        keys = {node.tag, '#'+node.attrs.get('id','')}
        keys.update('.'+cls for cls in node.attrs.get('class','').split())
        found = []
        for key in keys:
            for rank, tokens, props in self.by_key.get(key, ()):
                self.remaining -= 1
                if self.remaining < 0:
                    raise ValueError('limit')
                if not _matches(node, tokens[-1]):
                    continue
                ancestors = reversed(parents)
                if all(any(_matches(n, t) for n in ancestors) for t in reversed(tokens[:-1])):
                    found.append((rank, props))
        css = {}
        for _, props in sorted(found):
            css.update(props)
        css.update(_declarations(node.attrs.get('style','')))
        return css


def _style(node, parents, rules):
    tag, attrs = node.tag, node.attrs
    css = rules.apply(node, parents)
    if ('hidden' in attrs or css.get('display') == 'none' or css.get('visibility') in ('hidden','collapse')
            or css.get('mso-hide') == 'all'):
        return None
    # A crossed-out amount must never become an ordinary amount in the PDF.
    if (tag in ('del','s','strike','object','canvas','svg','embed','textarea','select')
            or tag == 'input' and attrs.get('type','').lower() != 'hidden'
            or 'line-through' in css.get('text-decoration','') + css.get('text-decoration-line','')):
        raise ValueError('unsupported')
    if tag == 'input':
        return None
    base = parents[-1].style if parents else {}
    style = {key:base[key] for key in _INHERIT if key in base}
    if tag in ('b','strong','th','dt'):
        style['bold'] = True
    elif tag in ('i','em','address'):
        style['italic'] = True
    elif tag in ('u','ins','a'):
        style['underline'] = True
        if tag == 'a':
            style['color'] = '#1656a8'
    elif tag in ('h1','h2','h3','h4','h5','h6'):
        style.update(bold=True, size=(21,17,15,13,12,11)[int(tag[-1])-1], before=7, after=4)
    elif tag in ('small','sub','sup'):
        style['size'] = 8
    elif tag == 'font' and attrs.get('size') in ('1','2','3','4','5','6','7'):
        style['size'] = (8,10,12,14,18,24,32)[int(attrs['size'])-1]
    elif tag == 'pre':
        style['pre'] = True
    elif tag == 'mark':
        style['bg'] = '#fff5a8'
    elif tag in ('blockquote','dd','li'):
        style['indent'] = min(120, style.get('indent',0)+(10 if tag == 'li' else 16))
    if tag == 'center' or tag == 'th' and 'align' not in style:
        style['align'] = 'center'
    align = css.get('text-align', attrs.get('align','')).lower()
    if align in ('left','center','right'):
        style['align'] = align
    fg = _color(css.get('color', attrs.get('color','')))
    bg = _color(css.get('background-color', css.get('background', attrs.get('bgcolor',''))))
    if fg:
        style['color'] = fg
    if bg:
        style['bg'] = bg
    size = base.get('size',10)
    if 'font' in css:
        for word in css['font'].split():
            part = word.split('/')[0]
            if part in ('bold','italic'):
                style[part] = True
            elif re.search(r'(em|px|pt|%)$', part):
                css.setdefault('font-size',part)
    new = _pt(css.get('font-size',''), size, size)
    if new:
        style['size'] = min(40,max(7,new))
    if 'font-weight' in css:
        style['bold'] = css['font-weight'] in ('bold','bolder','600','700','800','900')
    if 'font-style' in css:
        style['italic'] = css['font-style'] in ('italic','oblique')
    if 'text-decoration' in css:
        style['underline'] = 'underline' in css['text-decoration']
    if 'white-space' in css:
        style['pre'] = css['white-space'] in ('pre','pre-wrap','break-spaces')
    for name in ('width','height'):
        n = _pt(css.get(name,attrs.get(name,'')), size, 520 if name == 'width' else None)
        if n:
            style[name] = n
    margin = css.get('margin','').split()
    if 1 <= len(margin) <= 4:
        css.setdefault('margin-top', margin[0])
        css.setdefault('margin-bottom', margin[2] if len(margin)>2 else margin[0])
        css.setdefault('margin-left', margin[-1] if len(margin)==4 else margin[min(1,len(margin)-1)])
    for name, key in (('top','before'),('bottom','after'),('left','indent')):
        n = _pt(css.get('margin-'+name,''), size)
        if n is not None:
            style[key] = min(100, n + base.get('indent',0)) if key=='indent' else min(40,n)
    for side in ('before','after'):
        if css.get('page-break-'+side) == 'always' or css.get('break-'+side) == 'page':
            style['break-'+side] = True
    border = css.get('border',css.get('border-width',css.get('border-style', attrs.get('border'))))
    if border is not None:
        style['border'] = not re.match(r'^(?:none|hidden|0(?:px|pt)?)(?:\s|$)', border)
    return style


def _cascade(node, parents, rules):
    node.style = _style(node, parents, rules)
    if node.style is None:
        return
    parents.append(node)
    children = []
    for child in node.children:
        if isinstance(child, _Node):
            if child.tag in _IGNORE:
                continue
            _cascade(child, parents, rules)
            if child.style is None:
                continue
        children.append(child)
    node.children = children
    parents.pop()


def _pick(style, keys):
    return {k:style[k] for k in keys if k in style}


class _Flow:
    """Collect inline content in paragraphs. Emit other blocks in reading order."""

    def __init__(self, context):
        self.context = context
        self.blocks = []
        self.runs = []
        self.lists = []

    def _text(self, text, style):
        if not style.get('pre'):
            text = _SPACES.sub(' ', text)
            if not self.runs or self.runs[-1]['text'].endswith((' ','\n')):
                text = text.lstrip(' ')
        else:
            text = text.replace('\r\n','\n').replace('\r','\n').expandtabs(4)
        if text:
            self.runs.append(dict(_pick(style, _RUN), text=text))

    def _flush(self, paragraph):
        if not self.runs:
            return
        runs, self.runs = self.runs, []
        runs[-1]['text'] = runs[-1]['text'].rstrip()
        if not runs[-1]['text']:
            runs.pop()
        if runs:
            self.blocks.append(dict(_pick(paragraph, _PARA), type='p', runs=runs))

    def _image(self, node, paragraph):
        attrs = node.attrs
        src = attrs.get('src','').strip()
        cid = src[4:].strip('<>').lower() if src[:4].lower() == 'cid:' else ''
        if not cid or cid not in self.context.images:
            alt = _CONTROL.sub('', attrs.get('alt','')).strip()
            self._text(' [' + (alt[:180] or 'image') + '] ', node.style)
            return
        data = self.context.images[cid]
        self.context.bytes += len(data)
        self.context.references += 1
        if self.context.references > 80 or self.context.bytes > 32*1024**2:
            raise ValueError('limit')
        self._flush(paragraph)
        self.blocks.append(dict(_pick(node.style, ('width','height','align')),
                                type='image', data=data, cid=cid))

    def _visit(self, node, paragraph):
        tag, style = node.tag, node.style
        block = tag in _BLOCK or tag in ('table','hr')
        if block or style.get('break-before'):
            self._flush(paragraph)
        if style.get('break-before'):
            self.blocks.append({'type':'break'})
        if tag == 'table':
            self.blocks.extend(_table(node, self.context))
        elif tag in ('img','v:imagedata'):
            self._image(node, paragraph)
        elif tag == 'br':
            self.runs.append({'text':'\n'})
        elif tag == 'hr':
            self.blocks.append(dict(type='p',runs=[dict(text='─'*42, color='#aab8ca', size=8)]))
        else:
            if tag in ('ul','ol'):
                self.lists.append([tag,_count(node.attrs.get('start',''),1,999999)])
            if tag == 'li':
                prefix = '• '
                if self.lists and self.lists[-1][0] == 'ol':
                    n = _count(node.attrs.get('value',''), self.lists[-1][1], 999999)
                    self.lists[-1][1] = n+1
                    prefix = str(n)+'. '
                self._text(prefix, style)
            self._contents(node, style if block else paragraph)
            if block:
                self._flush(style)
            if tag in ('ul','ol'):
                self.lists.pop()
        if style.get('break-after'):
            self._flush(paragraph)
            self.blocks.append({'type':'break'})

    def _contents(self, node, paragraph):
        for item in node.children:
            if isinstance(item, str):
                self._text(item, node.style)
            else:
                self._visit(item, paragraph)

    def collect(self, node):
        self._contents(node, node.style)
        self._flush(node.style)
        return self.blocks


def _table_nodes(parent):
    for child in parent.children:
        if isinstance(child, _Node):
            yield child
        elif child.strip():
            raise ValueError('unsupported')


def _table(table, context):
    """Preserve nested data grids by unwrapping outer layout cells in order."""
    output, rows, colspec = [], [], []

    def scan(node, is_header=False):
        for child in _table_nodes(node):
            tag = child.tag
            if tag in ('tbody','tfoot','thead','colgroup'):
                scan(child, tag=='thead')
            elif tag == 'col':
                colspec.extend([child.style.get('width',0)] * _count(child.attrs.get('span',''),1,36))
                if len(colspec) > 36:
                    raise ValueError('limit')
            elif tag == 'caption':
                output.extend(_Flow(context).collect(child))
            elif tag == 'tr':
                cells = list(_table_nodes(child))
                if any(c.tag not in ('td','th') for c in cells):
                    raise ValueError('unsupported')
                rows.append((is_header or bool(cells) and all(c.tag=='th' for c in cells), cells))
            elif child.children:
                raise ValueError('unsupported')
    scan(table)
    if len(rows) > 2000:
        raise ValueError('limit')

    grid = []
    # occupied[col] is the first row index below any vertical merge.
    occupied, widths, inferred = [0]*36, [0]*36, [0]*36
    cols = head = 0
    border = table.style.get('border')
    for index, (header, cells) in enumerate(rows):
        if index == head and header:
            head += 1
        col, row = 0, []
        for node in cells:
            span = _count(node.attrs.get('colspan',''),1,36)
            down = _count(node.attrs.get('rowspan',''),1,2000)
            if node.attrs.get('rowspan') == '0':
                down = len(rows)-index
            while col < 36 and occupied[col] > index:
                col += 1
            if col + span > 36:
                raise ValueError('limit')
            if index+down > len(rows) or any(end>index for end in occupied[col:col+span]):
                raise ValueError('unsupported')
            occupied[col:col+span] = [index+down]*span
            chunks = _Flow(context).collect(node)
            cell = dict(_pick(node.style, ('align','bg','border')), span=span, rowspan=down)
            if span == 1:
                if node.style.get('width') and not widths[col]:
                    widths[col] = node.style['width']
                length = sum(len(k['text']) for b in chunks for k in b.get('runs',()))
                inferred[col] = max(inferred[col], min(36, length))
            row.append((cell,chunks))
            col += span
            cols = max(cols,col)
        grid.append(row)

    if not grid or not cols:
        return output
    # Keep the true inner grid as a table. Do not stringify it or hide art.
    header = min(head,len(rows)-1)
    weights = []
    for i in range(cols):
        width = (colspec[i] if i<len(colspec) else 0) or widths[i]
        weights.append(width or (max(6,inferred[i])+2)*5)
    pending = []

    def flush():
        if pending:
            repeat = min(len(pending)-1, header) if pending[0][0] == 0 else 0
            output.append(dict(type='table', rows=[r for _,r in pending], widths=weights, header=repeat,
                               border=cols > 1 if border is None else border))
            pending.clear()

    rowspan = any(cell['rowspan']>1 for r in grid for cell,_ in r)
    for index, row in enumerate(grid):
        unwrap = any(any(b['type'] in ('table','break') for b in blocks)
                     or sum(b['type']=='image' for b in blocks)>1 for _,blocks in row)
        if unwrap or (row and not rowspan and cols == 1 and border is not True
                      and row[0][0].get('border') is not True):
            if rowspan:
                raise ValueError('unsupported')
            flush()
            for _, blocks in row:
                output.extend(blocks)
            continue
        result = []
        for cell, blocks in row:
            runs = []
            for b in blocks:
                if b['type']=='image':
                    cell['image'] = b
                    continue
                if runs:
                    runs.append({'text':'\n'})
                for key in ('align','bg'):
                    if key in b:
                        cell[key] = b[key]
                runs.extend(b['runs'])
            cell['runs'] = runs
            result.append(cell)
        pending.append((index,result))
    flush()
    return output


class _Images:
    def __init__(self, images):
        self.images = images
        self.bytes = self.references = 0


def parse_html(source, images):
    """Return printable paragraphs, images, tables and explicit page breaks."""
    if not isinstance(source,str) or len(source) > 2_000_000:
        raise ValueError('limit')
    try:
        tree = _Tree()
        tree.feed(source)
        tree.close()
        root = tree.stack[0]
        _cascade(root, [], _Rules(tree.styles))
        blocks = _Flow(_Images(images)).collect(root)
        if len(blocks) > 12000:
            raise ValueError('limit')
        return blocks
    except (AssertionError, RecursionError, OverflowError) as exc:
        raise ValueError('unsupported') from exc
