"""Issue a private pilot credential. No names or keys belong in the web build."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import secrets
import sqlite3
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from payroll import _parts  # same normalization as the desktop app


def issue(names):
    # First name + complete surname. Include optional middle names and initials.
    # Treat this offline screening material as private even though it omits plain names.
    salt = secrets.token_hex(16)
    patterns = set()
    for name in names:
        given, family = _parts(name)
        for last in (family, (''.join(family),)):
            patterns.add(last + given[:1])
            for end in range(1, len(given) + 1):
                patterns.add(given[:end] + last)
                patterns.add(given[:1] + tuple(w[0] for w in given[1:end]) + last)
    if any(len(tokens) > 10 for tokens in patterns):
        raise ValueError('A review-list name exceeds the pilot limit of ten words.')
    def digest(tokens):
        return hashlib.sha256((salt + '|' + ' '.join(tokens)).encode()).hexdigest()
    return dict(format='Auto Download Scanner 1', secret=secrets.token_hex(32),
                screen=dict(salt=salt, sizes=sorted({len(t) for t in patterns}),
                            keys=sorted({digest(t) for t in patterns})))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file', type=Path, help='New private file outside the project with .scanner extension')
    parser.add_argument('--state', type=Path, help='Read payroll screening rules from this local state directory')
    args = parser.parse_args()
    dest = args.file.resolve()
    if dest.suffix != '.scanner' or dest.is_relative_to(ROOT):
        parser.error('Use a new .scanner file outside the project.')
    names = []
    if args.state:
        db = (args.state/'history.sqlite3').resolve()
        with sqlite3.connect(db.as_uri() + '?mode=ro', uri=True) as cx:
            names = [r[0] for r in cx.execute('SELECT display_name FROM payroll_review')]
    os.umask(0o077)
    with dest.open('x',encoding='utf8') as handle:
        json.dump(issue(names), handle, separators=(',',':'))
    print('One private Scanner credential issued. Protected list entries:',len(names))


if __name__ == '__main__':
    main()
