@echo off
chcp 65001 >nul
title MOCO Offline Dependency Installer
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1"
echo.
pause