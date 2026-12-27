"""Read bounded, passive Office documents in memory. Never open external targets."""
import io
import posixpath
import re
from urllib.parse import unquote
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

if __package__:
    from .rich_layout import Layout, check
    from .legacy import parse_legacy
    from .docx import parse_docx
    from .xlsx import parse_xlsx
else:
    from rich_layout import Layout, check
    from legacy import parse_legacy
    from docx import parse_docx
    from xlsx import parse_xlsx

FORMATS = {
    'docx': ('word/document.xml', 'wordprocessingml.document'),
    'xlsx': ('xl/workbook.xml', 'spreadsheetml.sheet'),
}


LEGACY = {'doc': 'application/msword', 'xls': 'application/vnd.ms-excel'}


def kind(name, mime):
    ext = name.lower().rsplit('.',1)[-1] if '.' in name else ''
    if ext in LEGACY or ext in FORMATS:
        return ext
    for key, content_type in LEGACY.items():
        if mime == content_type:
            return key
    for key, (_, suffix) in FORMATS.items():
        if mime=='application/vnd.openxmlformats-officedocument.'+suffix:
            return key
    return ''


class Book:
    """No extraction, filesystem paths, macros, DTDs, links to external data or OLE."""

    def __init__(self, archive, fmt):
        self.archive = archive
        self.names, self.targets = set(), {}
        self.total = 0
        self.nodes = 0
        entries = archive.infolist()
        check(1 <= len(entries) <= 640)
        names = set()
        expanded = 0
        for item in entries:
            path = item.filename.rstrip('/')
            name = path.casefold()
            check(path and name not in names and len(path)<=320 and '\\' not in path and
                  not item.flag_bits & 1 and item.compress_type in (ZIP_DEFLATED,ZIP_STORED) and
                  item.orig_filename == item.filename and ':' not in path and
                  not any(p in ('','.','..') for p in path.split('/')), 'unsupported')
            names.add(name)
            check(not re.search(r'(?:^|/)(?:vbaproject[^/]*|activex|embeddings|externallinks|'
                                r'connections\.xml|macrosheets|querytables|ctrlprops|oleobjects|'
                                r'customui|altchunk[^/]*)(?:/|$)|\.(?:bin|exe|dll|vbs|js|html?)$',name),
                  'unsupported')
            expanded += item.file_size
            check(item.file_size<=10*1024**2 and expanded<=40*1024**2 and
                  item.file_size<=max(1024**2,250*item.compress_size))
            if not item.is_dir():
                self.names.add(path)
        main,suffix = FORMATS[fmt]
        types = self.xml('[Content_Types].xml')
        kinds = {e.get('PartName','').strip('/'):e.get('ContentType','').lower() for e in types}
        check(kinds.get(main)=='application/vnd.openxmlformats-officedocument.'+suffix+'.main+xml'
              and not any(re.search('macroenabled|vbaproject|activex|oleobject',k) for k in kinds.values()),
              'unsupported')
        for path in self.names:
            if path.endswith('.rels'):
                folder,name = posixpath.split(path)
                check(posixpath.basename(folder)=='_rels','unsupported')
                target = posixpath.join(posixpath.dirname(folder),name[:-5])
                self.targets[target] = self._relationships(path,target)
        check(main in self.names and main in self.rels('').values(),'unsupported')

    def read(self,path):
        check(path in self.names,'unsupported')
        self.total += self.archive.getinfo(path).file_size
        check(self.total<=60*1024**2)
        return self.archive.read(path)

    def xml(self,path):
        raw = self.read(path)
        # Only UTF-8 XML without an entity declaration. Check before parsing.
        check(b'\0' not in raw and b'<!DOCTYPE' not in raw and b'<!ENTITY' not in raw,'unsupported')
        text = raw.decode('utf-8-sig')
        check(text.count('<')<=170000)
        parser = ET.XMLPullParser(['start','end'])
        depth=0
        for start in range(0,len(text),16384):
            parser.feed(text[start:start+16384])
            for event,element in parser.read_events():
                if event=='start':
                    if depth==0:
                        root=element
                    depth+=1
                    self.nodes+=1
                    check(depth<=80 and self.nodes<=200000 and len(element.attrib)<=128)
                else:
                    depth-=1
        parser.close()
        return root

    def _relationships(self,path,part):
        result={}
        for child in self.xml(path):
            rid=child.get('Id','')
            check(rid and rid not in result, 'unsupported')
            if child.get('TargetMode','Internal')!='Internal':
                # The text of an ordinary hyperlink can be printed passively.
                check(child.get('Type','').endswith('/hyperlink'),'unsupported')
                continue
            dest=unquote(child.get('Target',''))
            check(dest and not re.search(r'[:\\\x00]|^//',dest),'unsupported')
            value=posixpath.normpath(posixpath.join(posixpath.dirname(part),dest)).lstrip('/')
            check(not value.startswith('../') and value!='..','unsupported')
            result[rid]=value
        return result

    def rels(self,part):
        return self.targets.get(part,{})


def convert(data, fmt):
    try:
        if fmt in LEGACY:
            blocks = parse_legacy(data, fmt)
        else:
            check(data.startswith(b'PK\x03\x04') and fmt in FORMATS,'unsupported')
            with ZipFile(io.BytesIO(data)) as archive:
                book=Book(archive,fmt)
                blocks=(parse_docx if fmt=='docx' else parse_xlsx)(book)
        wide=fmt in ('xls','xlsx') and any(b.get('type')=='table' and
                  max((sum(c.get('span',1) for c in row) for row in b['rows']),default=0)>5
                  for b in blocks)
        output=Layout(wide).render(blocks)
        output.update(format=fmt)
        return output
    except Exception:
        raise ValueError('office') from None
