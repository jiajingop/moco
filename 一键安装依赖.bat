@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion
cd /d "%~dp0"
title MOCO 一键安装依赖

rem ============================================================
rem  优先走离线包（多路并行下载 + 多路并行安装，torch 最后装）
rem  把 MOCO 离线依赖包解压到本文件夹，认这两个名字：
rem     yilai\install.ps1   或   moco_offline\install.ps1
rem ============================================================
if exist "%~dp0yilai\install.ps1" (
  echo [i] 找到离线依赖包 yilai，离线并行安装中（torch 最后装）
  powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0yilai\install.ps1"
  goto :end
)
if exist "%~dp0moco_offline\install.ps1" (
  echo [i] 找到离线依赖包 moco_offline，离线并行安装中（torch 最后装）
  powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0moco_offline\install.ps1"
  goto :end
)

echo ================================================
echo   MOCO 一键安装依赖（没找到离线包，改走联网）
echo   会在程序目录里装一套便携 Python（engine\），
echo   不碰系统 Python，也不写注册表。
echo ================================================
echo.

set "ENGINE=%~dp0engine"
set "RUNTIME=%~dp0runtime"
set "VPY=%ENGINE%\python.exe"
set "MIRROR=-i https://pypi.tuna.tsinghua.edu.cn/simple"

rem ---------- 1. 展开便携 Python ----------
if exist "%VPY%" (
  echo [1/4] 便携 Python 已存在，跳过展开
) else (
  echo [1/4] 展开便携 Python 到 engine\ ...
  if not exist "%RUNTIME%\python-embed.zip" (
    echo [X] 找不到 runtime\python-embed.zip，安装包不完整，请重装
    pause
    exit /b 1
  )
  powershell -NoProfile -ExecutionPolicy Bypass -Command "Expand-Archive -LiteralPath '%RUNTIME%\python-embed.zip' -DestinationPath '%ENGINE%' -Force"
  if not exist "%VPY%" (
    echo [X] 展开失败：%VPY% 没出来
    pause
    exit /b 1
  )
)

rem ---------- 2. 让 pip 能装进 engine\Lib\site-packages ----------
if not exist "%ENGINE%\Lib\site-packages" mkdir "%ENGINE%\Lib\site-packages"
>"%ENGINE%\python310._pth" echo python310.zip
>>"%ENGINE%\python310._pth" echo .
>>"%ENGINE%\python310._pth" echo Lib\site-packages
>>"%ENGINE%\python310._pth" echo import site

echo [2/4] 装 pip ...
"%VPY%" -c "import pip" >nul 2>nul
if errorlevel 1 (
  if not exist "%RUNTIME%\get-pip.py" (
    echo [X] 没有 runtime\get-pip.py
    pause
    exit /b 1
  )
  "%VPY%" "%RUNTIME%\get-pip.py" %MIRROR% --no-warn-script-location
  if errorlevel 1 (
    echo [X] pip 装不上：先确认能上网（面板里也能点「一键安装」）
    pause
    exit /b 1
  )
)
"%VPY%" -m pip install -U pip %MIRROR% --no-warn-script-location

rem ---------- 3. 照清单装齐依赖 ----------
echo.
echo [3/4] 装依赖清单 requirements-engine.txt（一百多个包，含 torch 会很大）
if not exist "%~dp0requirements-engine.txt" (
  echo [X] 缺 requirements-engine.txt
  pause
  exit /b 1
)
"%VPY%" -m pip install -r "%~dp0requirements-engine.txt" %MIRROR% --no-warn-script-location
if errorlevel 1 (
  echo.
  echo [!] 有包没装上，往上翻报错。
  echo     常见原因：网络断了、磁盘不够、代理拦了 pypi。
  echo     更稳的办法：下载 MOCO 离线依赖包，解压到本文件夹后重跑本文件。
  pause
  exit /b 1
)

rem ---------- 4. 自检 ----------
echo.
echo [4/4] 自检 ...
"%VPY%" -c "import sys, numpy; print('Python', sys.version.split()[0], '| numpy', numpy.__version__)"
echo.
echo 装完了。回到桌宠：右键 - 环境 - 点「检测」，灯全绿就齐了。

:end
echo.
pause
endlocal
