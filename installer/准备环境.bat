@echo off
chcp 936 >nul
setlocal
cd /d "%~dp0"
set "PYDIR=%~dp0engine"
set "RT=%~dp0runtime"
set "LOG=%~dp0engine_setup.log"

rem ---------- 1) engine self-check: half-extracted python gets repaired ----------
if not exist "%PYDIR%\python.exe" goto fetch
if not exist "%PYDIR%\python310.zip" goto repack
if not exist "%PYDIR%\python310._pth" goto repack
"%PYDIR%\python.exe" -c "print(1)" >nul 2>&1
if errorlevel 1 goto repack
goto pipchk

:fetch
if not exist "%RT%" mkdir "%RT%"
if not exist "%RT%\python-embed.zip" (
    echo [%date% %time%] no embed zip, downloading >> "%LOG%"
    powershell -NoProfile -ExecutionPolicy Bypass -Command "Invoke-WebRequest -Uri 'https://www.python.org/ftp/python/3.10.11/python-3.10.11-embed-amd64.zip' -OutFile '%RT%\python-embed.zip'" >> "%LOG%" 2>&1
)

:repack
if not exist "%RT%\python-embed.zip" goto end
echo [%date% %time%] extract portable python >> "%LOG%"
powershell -NoProfile -ExecutionPolicy Bypass -Command "Expand-Archive -LiteralPath '%RT%\python-embed.zip' -DestinationPath '%PYDIR%' -Force" >> "%LOG%" 2>&1
> "%PYDIR%\python310._pth" echo python310.zip
>> "%PYDIR%\python310._pth" echo .
>> "%PYDIR%\python310._pth" echo Lib\site-packages
>> "%PYDIR%\python310._pth" echo import site
if not exist "%PYDIR%\Lib\site-packages" mkdir "%PYDIR%\Lib\site-packages"
if not exist "%PYDIR%\python.exe" goto end

rem ---------- 2) pip ----------
:pipchk
"%PYDIR%\python.exe" -c "import pip" >nul 2>&1
if not errorlevel 1 goto done
if not exist "%RT%\get-pip.py" (
    echo [%date% %time%] no get-pip, downloading >> "%LOG%"
    powershell -NoProfile -ExecutionPolicy Bypass -Command "Invoke-WebRequest -Uri 'https://bootstrap.pypa.io/get-pip.py' -OutFile '%RT%\get-pip.py'" >> "%LOG%" 2>&1
)
if not exist "%RT%\get-pip.py" goto done
echo [%date% %time%] install pip >> "%LOG%"
"%PYDIR%\python.exe" "%RT%\get-pip.py" --no-warn-script-location >> "%LOG%" 2>&1
:done
"%PYDIR%\python.exe" -m pip -V >> "%LOG%" 2>&1
:end
exit /b 0
