"""Count lines in the repository by kind, for the README and the management report.

Usage:  python docs/count_lines.py
Counts files tracked by git. "Lines" are all lines; "non-blank" leaves out empty ones.
"""
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ORDER = ['Program (Python)', 'Interface (HTML, CSS, JavaScript)', 'macOS text recognition (Objective-C)',
         'Launchers (macOS, Windows)', 'Automatic tests (Python)', 'PDF builder and tools (Python)',
         'Documentation (Markdown)']


def kind(name):
    p = Path(name)
    if p.name.startswith('test_') and p.suffix == '.py':
        return ORDER[4]
    if name.startswith('docs/') and p.suffix == '.py':
        return ORDER[5]
    return {'.py': ORDER[0], '.html': ORDER[1], '.m': ORDER[2], '.bat': ORDER[3],
            '.command': ORDER[3], '.md': ORDER[6]}.get(p.suffix)


def counts():
    out = subprocess.run(['git', 'ls-files', '-z'], cwd=ROOT, capture_output=True, check=True).stdout
    result = {k: [0, 0, 0] for k in ORDER}
    for name in filter(None, out.decode('utf-8').split('\0')):
        k = kind(name)
        if k:
            lines = (ROOT / name).read_text(encoding='utf-8', errors='ignore').splitlines()
            result[k][0] += 1
            result[k][1] += len(lines)
            result[k][2] += sum(1 for line in lines if line.strip())
    return result


if __name__ == '__main__':
    print(f"{'Kind':40} {'Files':>5} {'Lines':>7} {'Non-blank':>10}")
    for k, (files, lines, nonblank) in counts().items():
        print(f'{k:40} {files:5} {lines:7} {nonblank:10}')
