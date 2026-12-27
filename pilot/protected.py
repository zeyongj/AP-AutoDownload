"""Open a supplied attachment only for a marked review copy.

Do not look for passwords in messages or global settings. The caller supplies
a short-lived map keyed by the exact original attachment digest. Use only the
document libraries' normal password APIs. Never log errors from a reader.
"""
from hashlib import sha256
from io import BytesIO
from struct import unpack_from

_MAX = 32 * 1024**2
_OLE = bytes.fromhex('d0cf11e0a1b11ae1')


class PasswordRequired(Exception):
    def __init__(self, sha, name, wrong=False):
        super().__init__('password')
        self.sha, self.name, self.wrong = sha, name, wrong


def _credential(data, name, passwords):
    digest = sha256(data).hexdigest()
    if passwords is None or digest not in passwords:
        raise PasswordRequired(digest, name)
    value = passwords[digest]
    if not isinstance(value, str) or not 0 < len(value) <= 255 or '\x00' in value:
        raise PasswordRequired(digest, name, True)
    return digest, value


def protected_office(data, fmt):
    """Identify an open-password container before requesting any credential.

    Do not prompt for edit-only locks, worksheet protection, a generic OLE
    object or a document with an extension unrelated to its contents.
    """
    if not data.startswith(_OLE):
        return False
    import olefile
    with olefile.OleFileIO(BytesIO(data)) as package:
        if fmt in ('docx', 'xlsx'):
            return package.exists('EncryptedPackage') and package.exists('EncryptionInfo')
        if fmt == 'doc' and package.exists('WordDocument'):
            head = package.openstream('WordDocument').read(12)
            return len(head) == 12 and head[:2] == b'\xec\xa5' and bool(head[11] & 1)
        if fmt == 'xls' and package.exists('Workbook'):
            book = package.openstream('Workbook')
            # FILEPASS in the workbook globals, before the first sheet.
            for _ in range(65536):
                record = book.read(4)
                if len(record) < 4:
                    break
                tag, length = unpack_from('<HH', record)
                if tag == 0x002f:
                    return True
                if tag == 0x000a or len(book.read(length)) != length:
                    break
    return False


def open_office(data, fmt, name, passwords):
    if not protected_office(data, fmt):
        return data
    digest, value = _credential(data, name, passwords)
    import msoffcrypto
    from msoffcrypto.exceptions import InvalidKeyError
    try:
        with BytesIO(data) as stream, BytesIO() as output:
            doc = msoffcrypto.OfficeFile(stream)
            if not doc.is_encrypted():
                raise ValueError('office')
            if fmt in ('docx', 'xlsx'):
                if doc.type not in ('agile', 'standard'):
                    raise ValueError('office')
                doc.load_key(password=value, verify_password=True)
                doc.decrypt(output, verify_integrity=True)
            else:
                doc.load_key(password=value)
                doc.decrypt(output)
            plain = output.getvalue()
            if not 0 < len(plain) <= _MAX:
                raise ValueError('office')
            return plain
    except InvalidKeyError:
        raise PasswordRequired(digest, name, True) from None
    except Exception:
        raise ValueError('office') from None


def open_pdf(data, name, passwords):
    """Desktop only. The browser renders protected pages directly in PDF.js."""
    from pypdf import PdfReader, PdfWriter
    from pypdf.constants import UserAccessPermissions as Permission
    pdf = PdfReader(BytesIO(data))
    if not pdf.is_encrypted:
        return data
    digest, value = _credential(data, name, passwords)
    if not pdf.decrypt(value):
        raise PasswordRequired(digest, name, True)
    need = Permission.PRINT | Permission.EXTRACT | Permission.ASSEMBLE_DOC
    permissions = pdf.user_access_permissions
    if (permissions is None or permissions & need != need or pdf.are_permissions_valid is False
            or not 1 <= len(pdf.pages) <= 80 or pdf.attachments or '/AcroForm' in pdf.root_object
            or '/Collection' in pdf.root_object):
        raise ValueError('restricted')
    # Preserve each page for the existing static renderer. Do not carry the
    # original document catalogue, embedded files or document-level actions.
    writer = PdfWriter()
    for page in pdf.pages:
        for link in page.get('/Annots') or ():
            annotation = link.get_object()
            if annotation.get('/Subtype') == '/FileAttachment' or '/FS' in annotation:
                raise ValueError('restricted')
        writer.add_page(page)
    with BytesIO() as output:
        writer.write(output)
        if output.tell() > _MAX:
            raise ValueError('LIMIT')
        return output.getvalue()
