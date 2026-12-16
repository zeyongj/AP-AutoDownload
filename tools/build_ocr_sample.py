"""Create an optional image-only test message outside the tracked example set."""
import argparse
from email.message import EmailMessage
from email.policy import SMTP
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas


def example():
    image = Image.new('RGB', (1500, 1840), 'white')
    draw = ImageDraw.Draw(image)
    for y, text, size in [
        (120, 'NORTHFIELD TEST SUPPLIES', 58),
        (250, 'INVOICE   TEST-7235', 68),
        (435, 'FICTIONAL SAMPLE   /   DO NOT PAY', 46),
        (560, 'Date     2026-12-16', 47),
        (665, 'Bill to     Sample Offices', 47),
        (910, 'Office supplies                 CAD 25.00', 51),
        (1070, 'Invoice total                    CAD 25.00', 51),
        (1530, 'Review this scan against the original.', 42),
    ]:
        draw.text((110, y), text, fill='#122741', font=ImageFont.load_default(size=size))
    for y in (375, 820, 1020, 1180):
        draw.line([(110, y), (1380, y)], fill='#a4afc0', width=3)
    for name in ('/System/Library/Fonts/STHeiti Light.ttc', 'C:/Windows/Fonts/msyh.ttc',
                 '/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc'):
        if Path(name).is_file():
            draw.text((110, 1320), '办公用品   测试发票', fill='black', font=ImageFont.truetype(name, 60))
            break
    buf = BytesIO()
    doc = Canvas(buf, pagesize=(600, 736), invariant=True)
    doc.setTitle('Fictional OCR example')
    doc.drawImage(ImageReader(image), 0, 0, width=600, height=736)
    doc.showPage()
    doc.save()
    mail = EmailMessage(policy=SMTP)
    mail['From'] = 'Examples <training@example.invalid>'
    mail['To'] = 'Scanner <scanner@example.invalid>'
    mail['Subject'] = 'Image-only sample for local recognition'
    mail['Date'] = 'Wed, 16 Dec 2026 10:00:00 -0800'
    mail['Message-ID'] = '<ocr-test-7235@example.invalid>'
    mail.set_content('Fictional example. Do not pay. Try in a practice profile with sharing off.')
    mail.add_attachment(buf.getvalue(), maintype='application', subtype='pdf', filename='scan.pdf')
    mail.set_boundary('sample-ocr-scan-7235')
    return mail.as_bytes()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path', type=Path, help='New output .eml file')
    path = parser.parse_args().path
    if path.suffix.lower() != '.eml':
        parser.error('Choose an .eml filename')
    data = example()
    with path.open('xb') as target:
        target.write(data)
