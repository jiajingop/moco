@echo off
chcp 936 >nul
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo 没找到 .venv，先双击 一键安装.bat
  pause
  exit /b
)
if not exist ".venv\Lib\site-packages\f5_tts" (
  echo 声音克隆还没装，先双击 安装我的声音.bat
  pause
  exit /b
)
powershell -NoProfile -Command "if(Get-NetTCPConnection -LocalPort 11435 -State Listen -ErrorAction SilentlyContinue){exit 0}else{exit 1}" >nul 2>nul
if not errorlevel 1 (
  echo 声音服务已经在跑了（端口 11435），不用重复开
  timeout /t 2 >nul
  exit /b
)
set HF_ENDPOINT=https://hf-mirror.com
echo 正在后台起“我的声音”服务（端口 11435，不弹窗口）...
powershell -NoProfile -WindowStyle Hidden -Command "Start-Process -FilePath '%~dp0.venv\Scripts\python.exe' -ArgumentList 'clone_tts.py','--serve','--port','11435' -WorkingDirectory '%~dp0' -WindowStyle Hidden -RedirectStandardOutput "$env:TEMP\clone_srv.log" -RedirectStandardError "$env:TEMP\clone_srv_err.log""
echo 起来要 40 秒左右（加载权重），日志 %TEMP%\clone_srv.log
timeout /t 3 >nul
