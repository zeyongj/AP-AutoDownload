@echo off
setlocal EnableExtensions DisableDelayedExpansion
for /f "tokens=2 delims=:" %%C in ('chcp') do set "OldCodePage=%%C"
chcp 65001 >nul
set "PYTHONUTF8=1"
set "PYTHONDONTWRITEBYTECODE=1"
set "PYTHONPATH="
set "PYTHONHOME="
set "PYLAUNCHER_ALLOW_INSTALL="
set "PYLAUNCHER_ALWAYS_INSTALL="
set "PYTHON_MANAGER_AUTOMATIC_INSTALL=false"
pushd "%~dp0" || goto :badfolder
if not exist "app.py" goto :missingapp
set "TestCode=import sys, PIL, pypdfium2, pypdf, reportlab, cryptography, msoffcrypto, olefile; sys.exit(sys.version_info[:2] != (3, 12))"
set "PyExe=%CD%\.venv\Scripts\python.exe"
if exist "%PyExe%" (
    "%PyExe%" -B -c "%TestCode%" >nul 2>&1
    if not errorlevel 1 goto :start
)
set "PyExe=%LocalAppData%\Programs\Python\Python312\python.exe"
if exist "%PyExe%" (
    "%PyExe%" -B -c "%TestCode%" >nul 2>&1
    if not errorlevel 1 goto :start
)
set "PyExe=%ProgramFiles%\Python312\python.exe"
if exist "%PyExe%" (
    "%PyExe%" -B -c "%TestCode%" >nul 2>&1
    if not errorlevel 1 goto :start
)
py -0p 2>nul | "%SystemRoot%\System32\findstr.exe" /L /C:"3.12" >nul
if not errorlevel 1 (
    py -3.12 -B -c "%TestCode%" >nul 2>&1
    if not errorlevel 1 goto :startpy
)
for /f "delims=" %%P in ('where.exe python3.12.exe python.exe 2^>nul ^| findstr.exe /I /V /C:"WindowsApps"') do (
    "%%P" -B -c "%TestCode%" >nul 2>&1
    if not errorlevel 1 (
        set "PyExe=%%P"
        goto :start
    )
)
echo No usable Python 3.12 found. Prepare all packages from requirements.txt as described in the README.
echo This program never installs packages from the internet.
echo 未找到可用的 Python 3.12 环境。请按 README 准备 requirements.txt 中的全部依赖。
echo 本程序不会联网安装依赖。
goto :failure
:startpy
py -3.12 -B app.py
goto :finished
:start
"%PyExe%" -B app.py
:finished
if errorlevel 1 goto :failedapp
popd
if defined OldCodePage chcp %OldCodePage% >nul
exit /b 0
:failedapp
echo The trial program did not end normally. Check the messages above and the README.
echo 试用程序未正常结束，请检查上方提示和 README。
goto :failure
:missingapp
echo app.py not found. Unzip the whole package, then start again.
echo 找不到 app.py，请将整个压缩包解压后再启动。
:failure
popd
goto :pause
:badfolder
echo Cannot open the program folder. Unzip the whole package on this computer first.
echo 无法进入试用目录，请先完整解压到本机。
:pause
pause
if defined OldCodePage chcp %OldCodePage% >nul
exit /b 1
