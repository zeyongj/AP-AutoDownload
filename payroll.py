"""Local payroll review list. Matches request a human check, never identify or approve a payee."""
from collections import defaultdict
import re
import unicodedata

_WORD = re.compile(r'[^\W_]+')
_APOSTROPHES = "'’‘ʼ"
_NAME_MARKS = " ,，.．-‐‑‒–—\t·" + _APOSTROPHES


def _words(value):
    # Treat OCR hyphens and extra spaces alike. Keep digits as part of a word
    # so a name cannot match the start of a longer alphanumeric identifier.
    value = unicodedata.normalize('NFKD', value.casefold())
    clean = ''.join(ch for ch in value if ch not in _APOSTROPHES and not unicodedata.combining(ch))
    return tuple(_WORD.findall(clean))


def _parts(name):
    """A comma specifies the complete family name. Otherwise assume given names first."""
    value = name.replace('，', ',')
    if ',' in value:
        family, given = map(_words, value.split(',', 1))
    else:
        words = _words(value)
        given, family = words[:-1], words[-1:]
    if not family or not given:
        raise ValueError('Enter a given name and a family name.')
    return given, family


def _entry(row):
    if not isinstance(row, str) or len(row) > 256 or any(ch in row for ch in '\r\n'):
        raise ValueError('Enter one name per row.')
    name = row.strip().removeprefix('|').removesuffix('|').strip()
    if not name or name.casefold() in ('name', '姓名') or re.fullmatch(r':?-{3,}:?', name):
        return None
    if (len(name) > 160 or name.replace('，', ',').count(',') > 1 or
            any(not (ch.isalpha() or unicodedata.category(ch) in ('Mn', 'Mc', 'Zs')
                     or ch in _NAME_MARKS) for ch in name)):
        raise ValueError('Invalid name.')
    given, family = _parts(name)
    # Preserve the original spelling for display. The key folds punctuation and
    # swaps comma-separated family names so pasted duplicates stay idempotent.
    return ' '.join(given + family), name


def _matches(words, i, given, family):
    """Require first name and complete family name in either order."""
    size = len(family)
    if words[i:i + size + 1] == family + given[:1]:
        return True
    if words[i] != given[0]:
        return False
    # Middle names can be dropped from the end or initialized on either
    # side of the comparison. Never expand the first name or surname.
    for offset in range(1, len(given) + 1):
        j = i + offset
        if words[j:j + size] == family:
            return True
        if j >= len(words) or offset == len(given):
            break
        wanted, actual = given[offset], words[j]
        if wanted != actual and not (min(len(wanted), len(actual)) == 1
                                     and wanted[0] == actual[0] and actual.isalpha()):
            return False
    return False


class Payroll:
    """One list per local SQLite ledger. No names or match history are logged here."""

    def __init__(self, db):
        self.db = db
        self.db.execute("""CREATE TABLE IF NOT EXISTS payroll_review(
            name_key TEXT PRIMARY KEY, display_name TEXT NOT NULL)""")

    def names(self):
        rows = self.db.execute('SELECT display_name FROM payroll_review')
        return sorted((r[0] for r in rows), key=str.casefold)

    def add(self, names):
        if not isinstance(names, list):
            raise ValueError('Expected a list of names.')
        entries = [item for row in names if (item := _entry(row))]
        if not entries:
            raise ValueError('Enter at least one name.')
        with self.db:
            self.db.executemany(
                'INSERT OR IGNORE INTO payroll_review(name_key,display_name) VALUES (?,?)', entries)
        return self.names()

    def remove(self, name):
        item = _entry(name)
        if not item:
            raise ValueError('Choose a name to remove.')
        with self.db:
            self.db.execute('DELETE FROM payroll_review WHERE name_key=?', (item[0],))
        return self.names()

    def match(self, payee, texts):
        """Return possible matches in display order. Search each source independently."""
        if (not isinstance(payee, str) or not isinstance(texts, list)
                or any(not isinstance(text, str) for text in texts)):
            raise ValueError('Expected payee and separate text fields.')
        roster = self.names()
        if not roster:
            return []
        by_start = defaultdict(set)
        for name in roster:
            given, family = _parts(name)
            for last in {family, (''.join(family),)}:
                for first in {given[0], last[0]}:
                    by_start[first].add((given, last, name))
        found = set()
        for source in (payee, *texts):
            words = _words(source)
            for i, word in enumerate(words):
                for given, family, name in by_start.get(word, ()):
                    if name not in found and _matches(words, i, given, family):
                        found.add(name)
        return [name for name in roster if name in found]
