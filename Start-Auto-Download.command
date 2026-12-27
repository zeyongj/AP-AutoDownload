#!/bin/bash
# Run from the extracted folder, including paths with spaces or Unicode.
set -u
umask 077
export PYTHONUTF8=1
export PYTHONDONTWRITEBYTECODE=1
unset PYTHONPATH PYTHONHOME

stop_launcher() {
    printf '%s\n' "$1" >&2
    if [[ -t 0 ]]; then
        read -r -p 'Press Enter to exit. / 按回车键退出 ' _ || true
    fi
    exit 1
}

cd -P -- "$(/usr/bin/dirname "$0")" || stop_launcher 'Cannot open the program folder. Unzip the whole package on this computer first. / 无法进入试用目录，请先完整解压到本机。'
[[ -f app.py ]] || stop_launcher 'app.py not found. Unzip the whole package, then start again. / 找不到 app.py，请将整个压缩包解压后再启动。'
py=''
for candidate in "$PWD/.venv/bin/python3.12" "$PWD/.venv/bin/python" \
    "$HOME/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3.12" \
    python3.12 /opt/homebrew/bin/python3.12 /usr/local/bin/python3.12 \
    /Library/Frameworks/Python.framework/Versions/3.12/bin/python3.12 python3; do
    if command -v "$candidate" >/dev/null 2>&1 && \
        "$candidate" -B -c 'import sys, PIL, pypdfium2, pypdf, reportlab, cryptography, msoffcrypto, olefile; sys.exit(sys.version_info[:2] != (3, 12))' >/dev/null 2>&1; then
        py="$candidate"
        break
    fi
done
if [[ -z "$py" ]]; then
    stop_launcher 'No usable Python 3.12 found. Prepare all packages from requirements.txt as described in the README. This program never installs packages from the internet. / 未找到可用的 Python 3.12 环境。请按 README 准备 requirements.txt 中的全部依赖。本程序不会联网安装依赖。'
fi
if [[ -f ocr.m && (! -x .runtime/ap-ocr || ocr.m -nt .runtime/ap-ocr) ]]; then
    if [[ -x /usr/bin/clang ]] && /usr/bin/xcode-select -p >/dev/null 2>&1 && \
        mkdir -p .runtime && /usr/bin/clang -fobjc-arc -O2 -framework Foundation -framework Vision \
        ocr.m -o .runtime/ap-ocr; then
        printf '%s\n' 'Local OCR is ready. / 已准备本机文字识别。'
    else
        printf '%s\n' 'Local OCR could not be compiled; attachments with extractable text still work. / 本机文字识别未能编译，仍可处理可提取文字的附件。' >&2
    fi
fi
"$py" -B app.py "$@" || stop_launcher 'The trial program did not end normally. Check the messages above and the README. / 试用程序未正常结束，请检查上方提示和 README。'
