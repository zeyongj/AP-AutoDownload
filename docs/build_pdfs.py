"""Build the PDF documents in docs/ from the plain-text sources in docs/src/.

Usage:  python docs/build_pdfs.py [--font PATH_TO_CHINESE_FONT]

The sources use a small Markdown subset: "% title", "%% subtitle",
"%%% meta" header lines, "## " headings, paragraphs, "- " bullets,
"1. " numbered lists, "> " callouts, "|" tables, **bold** and standalone "---" page breaks.
"""
import argparse, html, re, sys
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (PageBreak, ListFlowable, ListItem, Paragraph,
                                SimpleDocTemplate, Spacer, Table, TableStyle)

DOCS = Path(__file__).resolve().parent
ROOT = DOCS.parent
SOURCES = {
    'documentation.en.md': 'AP-AutoDownload_Documentation_EN.pdf',
    'documentation.zh-CN.md': 'AP-AutoDownload_Documentation_ZH.pdf',
    'manual.en.md': 'AP-AutoDownload_User-Manual_EN.pdf',
    'manual.zh-CN.md': 'AP-AutoDownload_User-Manual_ZH.pdf',
    'report.en.md': 'AP-AutoDownload_Report_for_Management.pdf',
    'report.zh-CN.md': 'AP-AutoDownload_Report_for_Management_ZH.pdf',
}
CJK_FONTS = ['/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc',
             '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',
             'C:/Windows/Fonts/msyh.ttc',
             '/System/Library/Fonts/STHeiti Light.ttc']
ACCENT = colors.HexColor('#086553')
INK = colors.HexColor('#183447')
RULE = colors.HexColor('#cddfdb')
MUTED = colors.HexColor('#486177')
SOFT = colors.HexColor('#eef7f4')


def version():
    text = (ROOT / 'app.py').read_text(encoding='utf-8')
    return re.search(r"^VERSION\s*=\s*'([^']+)'", text, re.M).group(1)


def cjk_font(extra):
    for path in ([extra] if extra else []) + CJK_FONTS:
        if path and Path(path).is_file():
            pdfmetrics.registerFont(TTFont('CJK', path, subfontIndex=0))
            return 'CJK'
    sys.exit('No Chinese font found. Pass one with --font.')


def styles(font, bold):
    base = dict(fontName=font, textColor=INK, alignment=TA_LEFT)
    cjk = font != 'Helvetica'
    lead = 1.6 if cjk else 1.38
    def s(name, size, **kw):
        return ParagraphStyle(name, fontSize=size, leading=size * lead,
                              wordWrap='CJK' if cjk else None, **{**base, **kw})
    return dict(
        title=s('title', 27, fontName=bold, spaceAfter=2),
        subtitle=s('subtitle', 16, fontName=bold, textColor=ACCENT, spaceAfter=5),
        meta=s('meta', 9.5, textColor=MUTED, spaceAfter=14),
        h2=s('h2', 14, fontName=bold, textColor=ACCENT, spaceBefore=12, spaceAfter=6, keepWithNext=True),
        body=s('body', 10.5, spaceAfter=6),
        item=s('item', 10.5),
        cell=s('cell', 9.5),
        head=s('head', 9.5, fontName=bold, textColor=colors.white),
        note=s('note', 10.5, leftIndent=10, rightIndent=10),
    )


def inline(text, bold):
    text = html.escape(text, quote=False)
    # Chinese fonts here have no bold weight, so bold text is shown in the accent colour.
    tag = f'<font name="{bold}">' if bold.startswith('Helvetica') else f'<font color="#{ACCENT.hexval()[2:]}">'
    markup = re.sub(r'\*\*(.+?)\*\*', lambda m: f'{tag}{m.group(1)}</font>', text)
    if bold.startswith('Helvetica'):
        markup = re.sub(r'[一-鿿]+', lambda m: f'<font name="CJK">{m.group()}</font>', markup)
    return markup


def blocks(lines):
    """Group lines into (kind, lines) blocks."""
    out, i = [], 0
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        if line.strip() == '---':
            out.append(('break', []))
            i += 1
            continue
        for kind, pat in (('h2', r'^## '), ('bullet', r'^- '), ('number', r'^\d+\. '),
                          ('note', r'^> '), ('table', r'^\|')):
            if re.match(pat, line):
                if kind == 'h2':
                    out.append(('h2', [line[3:].strip()]))
                    i += 1
                else:
                    group = []
                    while i < len(lines) and re.match(pat, lines[i]):
                        group.append(re.sub(pat, '', lines[i], count=1) if kind != 'table' else lines[i])
                        i += 1
                    out.append((kind, group))
                break
        else:
            group = []
            while i < len(lines) and lines[i].strip() and not re.match(r'^(---$|## |- |\d+\. |> |\|)', lines[i]):
                group.append(lines[i].strip())
                i += 1
            out.append(('para', group))
    return out


def table(rows, st, bold, width):
    cells = [[c.strip() for c in r.strip().strip('|').split('|')] for r in rows]
    cells = [r for r in cells if not all(re.fullmatch(r':?-{3,}:?', c) for c in r)]
    data = [[Paragraph(inline(c, bold), st['head' if n == 0 else 'cell']) for c in r]
            for n, r in enumerate(cells)]
    cols = len(cells[0])
    widths = [width * 0.32, width * 0.68] if cols == 2 else [width / cols] * cols
    t = Table(data, colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), ACCENT),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, SOFT]),
        ('GRID', (0, 0), (-1, -1), 0.4, RULE),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 0), (-1, -1), 4), ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
    ]))
    return t


def build(src, dest, font, ver):
    lines = src.read_text(encoding='utf-8').replace('{VERSION}', ver).splitlines()
    head = {}
    while lines and lines[0].startswith('%'):
        mark, _, text = lines.pop(0).partition(' ')
        head[mark] = text.strip()
    bold = font if font != 'Helvetica' else 'Helvetica-Bold'
    st = styles(font, bold)
    margin = 0.78 * inch
    width = LETTER[0] - 2 * margin - 12
    story = [Paragraph(inline(head.get('%', ''), bold), st['title']),
             Paragraph(inline(head.get('%%', ''), bold), st['subtitle']),
             Paragraph(inline(head.get('%%%', ''), bold), st['meta'])]
    for kind, group in blocks(lines):
        if kind == 'break':
            story.append(PageBreak())
        elif kind == 'h2':
            story.append(Paragraph(inline(group[0], bold), st['h2']))
        elif kind == 'para':
            story.append(Paragraph('<br/>'.join(inline(g, bold) for g in group), st['body']))
        elif kind in ('bullet', 'number'):
            items = [ListItem(Paragraph(inline(g, bold), st['item']), leftIndent=18) for g in group]
            story.append(ListFlowable(items, bulletType='bullet' if kind == 'bullet' else '1',
                                      start='•' if kind == 'bullet' else None,
                                      bulletFontName=font if kind == 'number' else 'Helvetica',
                                      bulletFontSize=10, leftIndent=18, spaceAfter=6,
                                      bulletFormat=None if kind == 'bullet' else '%s.'))
            story.append(Spacer(1, 4))
        elif kind == 'note':
            p = Paragraph('<br/>'.join(inline(g, bold) for g in group), st['note'])
            box = Table([[p]], colWidths=[width])
            box.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, -1), SOFT),
                ('LINEBEFORE', (0, 0), (0, -1), 3, ACCENT),
                ('TOPPADDING', (0, 0), (-1, -1), 7), ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
            ]))
            story += [box, Spacer(1, 8)]
        elif kind == 'table':
            story += [table(group, st, bold, width), Spacer(1, 8)]

    footer_title = head.get('%%', '')
    def frame(canvas, doc):
        canvas.saveState()
        x = margin + 6
        right = LETTER[0] - x
        canvas.setFillColor(ACCENT)
        canvas.roundRect(x, 749, 10, 10, 2, fill=1, stroke=0)
        canvas.setFont('Helvetica-Bold', 9)
        canvas.drawString(x + 16, 750, 'AUTO DOWNLOAD')
        canvas.setFont(font, 9)
        canvas.setFillColor(MUTED)
        canvas.drawRightString(right, 750, footer_title)
        canvas.setStrokeColor(RULE)
        canvas.line(x, 738, right, 738)
        canvas.line(x, 52, right, 52)
        canvas.setFont('Helvetica', 8.5)
        canvas.drawString(x, 36, f'Auto Download   /   v{ver}')
        canvas.setFont('Helvetica-Bold', 9)
        canvas.drawRightString(right, 36, f'{doc.page:02}')
        canvas.restoreState()

    doc = SimpleDocTemplate(str(dest), pagesize=LETTER, leftMargin=margin, rightMargin=margin,
                            topMargin=0.9 * inch, bottomMargin=0.9 * inch, invariant=1,
                            title=f"Auto Download - {footer_title}", author='Auto Download',
                            subject=f'Version {ver}', creator='docs/build_pdfs.py')
    doc.build(story, onFirstPage=frame, onLaterPages=frame)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--font', help='path to a font with Chinese characters (.ttf or .ttc)')
    args = ap.parse_args()
    ver = version()
    zh = cjk_font(args.font)
    for name, out in SOURCES.items():
        build(DOCS / 'src' / name, DOCS / out, zh if 'zh' in name else 'Helvetica', ver)
        print('wrote', 'docs/' + out)


if __name__ == '__main__':
    main()
