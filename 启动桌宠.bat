@echo off
rem MOCOAI v1.1.2 launcher (works with or without a local venv)
cd /d "%~dp0"
if exist ".venv\Scripts\pythonw.exe" (
    start "" ".venv\Scripts\pythonw.exe" "pet.py" --slot girl --pos right
    exit /b
)
where pyw >nul 2>nul
if %errorlevel%==0 (
    start "" pyw -3 "pet.py" --slot girl --pos right
    exit /b
)
where pythonw >nul 2>nul
if %errorlevel%==0 (
    start "" pythonw "pet.py" --slot girl --pos right
    exit /b
)
echo Python 3.10+ not found. Install it first, then run:
echo    py -3 -m pip install -r requirements.txt
pause
