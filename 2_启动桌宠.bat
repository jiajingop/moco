@echo off
chcp 936 >nul
cd /d "%~dp0"
title MOCO 桌宠

if not exist ".venv\Scripts\pythonw.exe" (
  echo [X] 还没装运行环境，请先双击 1_一键安装.bat
  pause
  exit /b 1
)
if not exist "pet.py" (
  echo [X] 没找到 pet.py，请把本文件放在源码目录里运行
  pause
  exit /b 1
)

echo 正在启动桌宠...
start "" ".venv\Scripts\pythonw.exe" "pet.py" --slot girl --pos right
exit