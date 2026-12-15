@echo off
chcp 936 >nul
powershell -NoProfile -Command "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | Where-Object { $_.CommandLine -like '*clone_tts.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
echo 已停止我的声音服务
timeout /t 2 >nul