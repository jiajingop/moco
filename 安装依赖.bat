@echo off
rem MOCOAI v1.1.2 - one click dependency install (no bundled Python)
chcp 65001 >nul
cd /d "%~dp0"
echo ============================================
echo   MOCOAI 1.1.2  -  install dependencies
echo   needs Python 3.10+ on this machine
echo ============================================
where py >nul 2>nul
if %errorlevel%==0 (
    set "PY=py -3"
) else (
    set "PY=python"
)
%PY% -c "import sys;print('python',sys.version.split()[0])"
if not exist ".venv\Scripts\python.exe" (
    echo creating local venv .venv ...
    %PY% -m venv .venv
)
echo installing requirements ...
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r requirements.txt
echo.
echo done. double click 启动桌宠.bat to run.
pause
