@echo off
chcp 65001 >nul
title 停止 AI 大脑
echo 正在关掉本地 AI 大脑（端口 11434）...
powershell -NoProfile -Command "Get-NetTCPConnection -LocalPort 11434 -State Listen -ErrorAction SilentlyContinue | Select-Object -ExpandProperty OwningProcess -Unique | ForEach-Object { Stop-Process -Id $_ -Force -ErrorAction SilentlyContinue }"
echo 完成。桌宠还能朗读、敲键盘，只是不能对话了。
ping -n 3 127.0.0.1 >nul
