@echo off
rem MOCO - open the run log (HTML, always opens in the browser, no encoding trouble)
set "T=%TEMP%"
if exist "%T%\MOCO_LOG.html" (
    start "" "%T%\MOCO_LOG.html"
    exit /b
)
if exist "%T%\pet_crash.log" (
    start "" "%T%\pet_crash.log"
    exit /b
)
start "" "%T%"
exit /b