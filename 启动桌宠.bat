@echo off
cd /d "%~dp0"
start "" ".venv\Scripts\pythonw.exe" "pet.py" --slot girl --pos right
exit
