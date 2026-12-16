"""Count lines in the repository by kind, for the README and the management report.

Usage:  python docs/count_lines.py [--update-readme]
Counts files tracked by git. "Lines" are all lines; "non-blank" leaves out empty ones.
"""
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ORDER = ['Program (Python)', 'Interface (HTML, CSS, JavaScript)', 'macOS text recognition (Objective-C)',
         'Launchers (macOS, Windows)', 'Automatic tests (Python)', 'PDF, demo and sample builders (Python)',
         'Documentation (Markdown)']


def kind(name):
    p = Path(name)
    if name.startswith('docs/demo/'):
        return None  # generated from ui.html by docs/build_demo.py
    if p.name.startswith('test_') and p.suffix == '.py':
        return ORDER[4]
    if name.startswith(('pilot/', 'relay/', 'supervisor/', 'tools/')) and p.suffix in {'.js', '.css', '.mjs'}:
        return ORDER[1]
    if name.startswith(('docs/', 'tools/')) and p.suffix == '.py':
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


ZH = {ORDER[0]: '程序（Python）', ORDER[1]: '界面（HTML、CSS、JavaScript）', ORDER[2]: 'macOS 文字识别（Objective-C）',
      ORDER[3]: '启动器（macOS、Windows）', ORDER[4]: '自动测试（Python）', ORDER[5]: 'PDF、演示和样本生成（Python）',
      ORDER[6]: '文档（Markdown）'}


def table(c, zh):
    rows = ['| 类别 | 文件 | 行数 | 不含空行 |' if zh else '| Kind | Files | Lines | Non-blank |',
            '| --- | ---: | ---: | ---: |']
    for k, (files, lines, nonblank) in c.items():
        rows.append(f'| {ZH[k] if zh else k} | {files} | {lines:,} | {nonblank:,} |')
    pf, pl, pn = (sum(c[k][i] for k in ORDER[:4]) for i in range(3))
    rows.append(f'| **{"程序合计" if zh else "Program total"}** | **{pf}** | **{pl:,}** | **{pn:,}** |')
    return '\n'.join(rows)


def update_readme():
    """Rewrite the code size table in both READMEs (twice, since the tables count themselves)."""
    for _ in range(2):
        c = counts()
        for name, zh in (('README.md', False), ('README.zh-CN.md', True)):
            path = ROOT / name
            text = path.read_text(encoding='utf-8')
            start = text.index('| 类别 | 文件 |' if zh else '| Kind | Files |')
            end = text.index('\n\n', start)
            path.write_text(text[:start] + table(c, zh) + text[end:], encoding='utf-8')


if __name__ == '__main__':
    import sys
    if '--update-readme' in sys.argv:
        update_readme()
    print(f"{'Kind':40} {'Files':>5} {'Lines':>7} {'Non-blank':>10}")
    for k, (files, lines, nonblank) in counts().items():
        print(f'{k:40} {files:5} {lines:7} {nonblank:10}')
