"""离线端到端回归。只读取随附的 example.eml，并在临时目录中处理合成原件。"""
from email import policy
from email.message import EmailMessage
from email.parser import BytesParser
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PIL import Image, ImageChops, ImageStat
from pypdf import PdfReader, PdfWriter

import documents as doc


def message(text="", subtype="plain", subject="Test"):
    msg = EmailMessage(policy=policy.SMTP)
    msg["From"] = "sender@example.invalid"
    msg["To"] = "ap@example.invalid"
    msg["Subject"] = subject
    msg["Message-ID"] = "<trial@example.invalid>"
    msg.set_content(text, subtype=subtype, charset="utf-8")
    return msg


def attach(msg, data, name, content_type="application/pdf"):
    major, minor = content_type.split("/")
    msg.add_attachment(data, maintype=major, subtype=minor, filename=name)


def image_bytes(size=(240, 310)):
    buf = BytesIO()
    Image.new("RGBA", size, (10, 60, 80, 100)).save(buf, "PNG")
    return buf.getvalue()


def open_pdf(data):
    return PdfReader(BytesIO(data), strict=True)


class DocumentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = Path(__file__).with_name("example.eml").read_bytes()
        cls.source = BytesParser(policy=policy.default).parsebytes(cls.raw)
        cls.files = {a.get_filename(): a.get_payload(decode=True)
                     for a in cls.source.iter_attachments()}

    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.cache = Path(scratch.name) / "临时校验"

    def analyze(self, msg):
        return doc.analyze_mail(msg.as_bytes(), self.cache, use_ocr=False)

    def test_two_invoices_provenance_and_order(self):
        r = doc.analyze_mail(self.raw, self.cache, use_ocr=False)
        self.assertEqual(r["warnings"], [])
        self.assertFalse(r["fatal"])
        self.assertEqual(set(r["labels"]), {"INVOICE", "QUOTE", "SERVICE ORDER"})
        self.assertEqual(len(r["invoices"]), 2)
        cases = [("NM-1048", [1, 2], [4, 5], 5, "1260.00"),
                 ("NM-1049", [3], [4], 3, "483.00")]
        source_body = self.source.get_body().get_content().splitlines()
        for inv, (number, ids, supporting, expected, amount) in zip(r["invoices"], cases):
            self.assertEqual((inv["number"], inv["pages"], inv["support"], inv["amount"]),
                             (number, ids, supporting, amount))
            out, count = doc.make_package(r, self.cache, inv["pages"], inv["support"])
            pdf = open_pdf(out)
            self.assertEqual((count, len(pdf.pages)), (expected, expected))
            self.assertEqual(pdf.metadata.creator, "Auto Download")
            # Rasterized derivative pages must visually match the corresponding source pages.
            for k, page_id in enumerate(ids + supporting):
                source = doc.image_for_page(self.cache, r["pages"][page_id - 1], 1720)
                page = pdf.pages[k]
                self.assertNotIn("/Annots", page)
                self.assertEqual(len(page.images), 1)
                actual = page.images[0].image.convert("RGB")
                self.assertEqual(actual.size, source.size)
                diff = ImageChops.difference(actual, source)
                self.assertLess(max(ImageStat.Stat(diff).mean), 1.0)
            mail = pdf.pages[-1].extract_text()
            self.assertIn("SOURCE EMAIL", mail)
            self.assertIn("Auto Download", mail)
            for field in ("From", "To", "Message-ID", "Subject", "Date"):
                self.assertIn(str(self.source[field]), mail)
            for line in source_body:
                if line.strip():
                    self.assertIn(line, mail)

    def test_emoji_body_still_builds_pdf_with_note(self):
        msg = message("Invoice attached. Thanks \U0001F642", subject="Invoice \U0001F4CE")
        attach(msg, self.files["Batch.pdf"], "invoice.pdf")
        report = self.analyze(msg)
        self.assertIn("正文有 2 个字符无法用当前字体显示，PDF 中以 □ 代替，请对照原信。", report["notes"])
        output, count = doc.make_package(report, self.cache, [3], [])
        page = open_pdf(output).pages[-1].extract_text()
        self.assertEqual(count, 2)
        self.assertIn("Thanks", page)

    def test_no_body_preserves_headers_and_marker(self):
        msg = message("", subject="Invoice attachment")
        attach(msg, self.files["Batch.pdf"], "invoice.pdf")
        report = self.analyze(msg)
        self.assertEqual(report["body"], "")
        output, count = doc.make_package(report, self.cache, [3], [])
        page = open_pdf(output).pages[-1].extract_text()
        self.assertEqual(count, 2)
        self.assertIn("Subject: Invoice attachment", page)
        self.assertIn("[No message body]", page)

    def test_chinese_html_body_is_invoice_and_full_email(self):
        block = "电子发票号码：00298\n供应商：海岸服务公司\n开票日期：2026-10-20\n价税合计：人民币 498.00"
        html = "<p>您好</p>" + "".join("<p>" + line + "</p>" for line in block.splitlines()) + "<p>敬礼</p>"
        report = self.analyze(message(html, "html", "服务发票"))
        inv = report["invoices"][0]
        self.assertEqual((inv["number"], inv["vendor"], inv["currency"], inv["amount"]),
                         ("00298", "海岸服务公司", "CNY", "498.00"))
        self.assertEqual(inv["pages"], [])
        out, count = doc.make_package(report, self.cache, [], [], block)
        self.assertEqual(count, 2)
        cover, last = [p.extract_text() for p in open_pdf(out).pages]
        self.assertEqual(cover.strip(), block)
        self.assertIn("Subject: 服务发票", last)
        self.assertIn("您好\n" + block + "\n敬礼", last)

    def test_plain_eml_crlf_accepts_textarea_lf(self):
        block = "Invoice #2081\nInvoice total CAD 126.00"
        msg = message("Here it is:\n" + block + "\nThank you")
        report = self.analyze(msg)
        out, count = doc.make_package(report, self.cache, [], [], block)
        self.assertEqual(count, 2)
        self.assertEqual(open_pdf(out).pages[0].extract_text().strip(), block)

    def test_missing_or_changed_body_block_is_rejected(self):
        report = self.analyze(message("Invoice #2081\nAmount due CAD 60.00"))
        for block in ["", " \t\n", "Invoice #2082", "Amount due CAD 60.01"]:
            with self.subTest(block=block), self.assertRaises(ValueError):
                doc.make_package(report, self.cache, [], [], block)

    def test_html_external_resources_and_active_content_never_loaded(self):
        html = """<html><head><style>@import url(https://example.invalid/style);</style></head>
          <body><p>Visible &amp; clear</p><script>fetch('https://example.invalid/api')</script>
          <iframe src="https://example.invalid/iframe">iframe text</iframe>
          <img src="https://example.invalid/pixel.png" alt="logo">
          <a href="file:///untrusted-path" onclick="bad()">Use original</a></body></html>"""
        with patch("socket.socket") as sockets, patch("subprocess.run") as process:
            report = self.analyze(message(html, "html"))
            data = doc.email_pdf(report)
            sockets.assert_not_called()
            process.assert_not_called()
        text = open_pdf(data).pages[0].extract_text()
        self.assertIn("Visible & clear", text)
        self.assertIn("Use original", text)
        for risk in ("https://", "untrusted-path", "iframe text", "fetch(", "@import", "bad()"):
            self.assertNotIn(risk, text)
        self.assertTrue(report["notes"])

    def test_plain_html_alternatives_only_once(self):
        msg = message("Plain alternative")
        msg.add_alternative("<p>HTML alternative</p>", subtype="html")
        r = self.analyze(msg)
        self.assertEqual(r["body"], "Plain alternative")
        self.assertEqual(r["files"], [])
        self.assertEqual(r["pages"], [])
        self.assertEqual(r["warnings"], [])

    def test_html_bank_change_blocks_automatic_processing_with_benign_plain_text(self):
        msg = message("Invoice attached.")
        msg.add_alternative("<p>Our new<br>bank details are attached.</p>", subtype="html")
        attach(msg, self.files["Batch.pdf"], "batch.pdf")
        r = self.analyze(msg)
        self.assertEqual(r["body"], "Invoice attached.")
        self.assertIn(doc.BANK_NOTICE, r["warnings"])
        self.assertEqual(len(r["invoices"]), 2)
        for invoice in r["invoices"]:
            self.assertEqual(invoice["warnings"].count(doc.BANK_NOTICE), 1)

    def test_empty_plain_part_does_not_mask_an_image_only_body(self):
        msg = message("")
        msg.add_alternative('<img src="cid:invoice" alt="invoice">', subtype="html")
        r = self.analyze(msg)
        self.assertEqual(r["body"], "[invoice]")
        self.assertIn("正文主要为图片，请核对原信。", r["warnings"])

    def test_same_attachment_name_keeps_separate_parts(self):
        msg = message("Two attachments")
        attach(msg, self.files["Q-613.pdf"], "duplicate.pdf")
        attach(msg, self.files["SO-781.pdf"], "duplicate.pdf")
        report = self.analyze(msg)
        self.assertEqual(len(set(report["files"])), 2)
        self.assertEqual([x["part"] for x in report["pages"]], [1, 2])
        self.assertEqual([x["kind"] for x in report["pages"]], ["QUOTE", "SERVICE ORDER"])
        self.assertEqual((self.cache / "1").read_bytes(), self.files["Q-613.pdf"])
        self.assertEqual((self.cache / "2").read_bytes(), self.files["SO-781.pdf"])

    def test_unsupported_corrupt_encrypted_do_not_prevent_other_analysis(self):
        lock = PdfWriter()
        lock.add_blank_page(width=300, height=400)
        lock.encrypt("fixture-only")
        encrypted = BytesIO()
        lock.write(encrypted)
        msg = message("Please see attachments")
        attach(msg, b"not a PDF", "broken.pdf")
        attach(msg, encrypted.getvalue(), "locked.pdf")
        attach(msg, b"unknown", "unknown.bin", "application/octet-stream")
        attach(msg, self.files["Batch.pdf"], "works.pdf")
        report = self.analyze(msg)
        for filename in ["broken.pdf", "locked.pdf", "unknown.bin"]:
            self.assertTrue(any(filename in warning for warning in report["warnings"]))
        self.assertEqual([i["number"] for i in report["invoices"]], ["NM-1048", "NM-1049"])
        self.assertTrue(all(p["part"] == 4 for p in report["pages"]))

    def test_photo_as_document_without_ocr_and_local_stub(self):
        msg = message("Attached")
        attach(msg, image_bytes(), "scan.png", "image/png")
        report = self.analyze(msg)
        self.assertTrue(report["pages"][0]["image"])
        self.assertTrue(report["warnings"])
        data, count = doc.make_package(report, self.cache, [1], [])
        self.assertEqual(count, 2)
        self.assertEqual(len(open_pdf(data).pages[0].images), 1)
        with patch.object(doc, "ocr_text", return_value="Invoice #0005\nTotal CAD 323.20") as recognize:
            report = doc.analyze_mail(msg.as_bytes(), self.cache, use_ocr=True)
            recognize.assert_called_once()
        self.assertEqual(report["invoices"][0]["number"], "0005")
        self.assertTrue(report["warnings"])

    def test_too_many_pages_and_large_image_have_explicit_warning(self):
        msg = message("Multiple attachments")
        attach(msg, self.files["Batch.pdf"], "large.pdf")
        attach(msg, image_bytes(), "large.png", "image/png")
        with patch.object(doc, "MAX_PAGES", 2), patch.object(doc, "MAX_PIXELS", 400):
            result = self.analyze(msg)
        self.assertEqual(result["pages"], [])
        for name in ["large.pdf", "large.png"]:
            self.assertTrue(any(name in reason for reason in result["warnings"]))

    def test_pagination_preserves_last_paragraph(self):
        r = self.analyze(message("\n".join(f"Item {index:04d}" for index in range(135))))
        email = open_pdf(doc.email_pdf(r))
        self.assertGreater(len(email.pages), 1)
        text = "\n".join(p.extract_text() for p in email.pages)
        for index in range(135):
            self.assertEqual(text.count(f"Item {index:04d}"), 1)

    def test_bad_ids_duplicate_pages_or_conflicting_body_refused(self):
        r = doc.analyze_mail(self.raw, self.cache, use_ocr=False)
        for ids, extras, body in (([1], [1], ""), ([1, 1], [], ""), ([6], [], ""),
                                  ([1], [], "Regards,"), ([], [4], "")):
            with self.subTest(ids=ids, extras=extras), self.assertRaises(ValueError):
                doc.make_package(r, self.cache, ids, extras, body)

    def test_undecodable_mail_cannot_be_published(self):
        raw = (b"From: sender@example.invalid\r\nContent-Type: text/plain; charset=bad-charset"
               b"\r\n\r\nInvoice #100\r\n")
        report = doc.analyze_mail(raw, self.cache, use_ocr=False)
        self.assertTrue(report["fatal"])
        self.assertTrue(report["warnings"])
        with self.assertRaises(ValueError):
            doc.make_package(report, self.cache, [], [], "Invoice #100")

    def test_invalid_eml_and_limits(self):
        for raw in [b"", b"This is not an email"]:
            with self.assertRaises(ValueError):
                doc.analyze_mail(raw, self.cache)
        with patch.object(doc, "MAX_MAIL", 25), self.assertRaises(ValueError):
            doc.analyze_mail(self.raw, self.cache)

    def test_nested_email_and_audio_are_not_lost(self):
        msg = message("Forwarded message")
        msg.add_attachment(message("Inner message"), filename="original.eml")
        attach(msg, b"fake-audio", "call.wav", "audio/wav")
        report = self.analyze(msg)
        self.assertEqual(report["files"], ["original.eml", "call.wav"])
        self.assertIn("VOICE", report["labels"])
        self.assertTrue(report["warnings"])
        self.assertEqual(report["pages"], [])


if __name__ == "__main__":
    unittest.main()
