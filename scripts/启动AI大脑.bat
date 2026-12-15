@echo off
chcp 936 >nul
title 启动 AI 大脑
cd /d "%~dp0"
setlocal enabledelayedexpansion

rem ========== 0) 已经在跑就不用重复开 ==========
netstat -ano | findstr /C:"127.0.0.1:11434" | findstr /C:"LISTENING" >nul
if not errorlevel 1 (
  echo [OK] 11434 端口已经在跑了，桌宠直接用就行。
  ping -n 3 127.0.0.1 >nul
  exit /b 0
)

rem ========== 1) 读配置里选的本地模型 ==========
".venv\Scripts\python.exe" -c "import json,os;p='config_girl.json';d=json.load(open(p,encoding='utf-8')) if os.path.exists(p) else {};print(d.get('local_model') or 'qwen')" > "%TEMP%\pet_lm.txt" 2>nul
set LM=
set /p LM=<"%TEMP%\pet_lm.txt"
if not defined LM set LM=qwen
set DIRNAME=Qwen2.5-1.5B-Instruct
set OLM=qwen2.5:1.5b
if /i "%LM%"=="qwen2.5" set DIRNAME=Qwen2.5-1.5B-Instruct
if /i "%LM%"=="1.5b" set DIRNAME=DeepSeek-R1-Distill-Qwen-1.5B
if /i "%LM%"=="ds" set DIRNAME=DeepSeek-R1-Distill-Qwen-1.5B
if /i "%LM%"=="deepseek" set DIRNAME=DeepSeek-R1-Distill-Qwen-1.5B
if /i "%LM%"=="7b" set DIRNAME=DeepSeek-R1-Distill-Qwen-7B
if /i "%LM%"=="1.5b" set OLM=deepseek-r1:1.5b
if /i "%LM%"=="ds" set OLM=deepseek-r1:1.5b
if /i "%LM%"=="deepseek" set OLM=deepseek-r1:1.5b
if /i "%LM%"=="7b" set OLM=deepseek-r1:7b

rem ========== 2) 先找 Ollama，有就优先用它 ==========
set "OLLAMA_EXE="
for %%p in (ollama.exe) do if not defined OLLAMA_EXE if exist "%%~$PATH:p" set "OLLAMA_EXE=%%~$PATH:p"
if not defined OLLAMA_EXE if exist "%LOCALAPPDATA%\Programs\Ollama\ollama.exe" set "OLLAMA_EXE=%LOCALAPPDATA%\Programs\Ollama\ollama.exe"
if not defined OLLAMA_EXE if exist "%ProgramFiles%\Ollama\ollama.exe" set "OLLAMA_EXE=%ProgramFiles%\Ollama\ollama.exe"
if not defined OLLAMA_EXE if exist "E:\Comfy-Desktop\gongJu\ollama\ollama.exe" set "OLLAMA_EXE=E:\Comfy-Desktop\gongJu\ollama\ollama.exe"
if not defined OLLAMA_EXE if exist "E:\ollama\ollama.exe" set "OLLAMA_EXE=E:\ollama\ollama.exe"

if not defined OLLAMA_EXE goto :fallback

echo [1/3] 启动 Ollama 服务：!OLLAMA_EXE!
start "" /min "!OLLAMA_EXE!" serve

echo [2/3] 等它在 127.0.0.1:11434 上线...
set /a n=0
:wp
netstat -ano | findstr /C:"127.0.0.1:11434" | findstr /C:"LISTENING" >nul
if not errorlevel 1 goto :wp_ok
set /a n+=1
if !n! GEQ 30 (
  echo [X] Ollama 30 秒没起来，看下是不是显卡驱动/显存的问题，改用内置大脑。
  goto :fallback
)
ping -n 2 127.0.0.1 >nul
goto :wp

:wp_ok
echo [OK] Ollama 已就绪。
echo [3/3] 预热模型 !OLM!（第一次要十几秒，之后就快了）...
"!OLLAMA_EXE!" list > "%TEMP%\ollama_list.txt" 2>nul
findstr /I /C:"!OLM!" "%TEMP%\ollama_list.txt" >nul
if errorlevel 1 (
  echo [!] 本机还没有 !OLM! 这个模型，先跳过预热。
  echo     想要就在命令行跑一次：ollama pull !OLM!
) else (
  "!OLLAMA_EXE!" run !OLM! "你好" >nul 2>&1
  echo [OK] 模型已装进显存。
)
echo.
echo 好了：桌宠现在走 Ollama（模型 !OLM!）。
ping -n 4 127.0.0.1 >nul
exit /b 0

rem ========== 3) 没有 Ollama，退回自带大脑 ==========
:fallback
echo [!] 没找到 Ollama，改用自带大脑（transformers 加载 models\%DIRNAME%）。
echo     这次启动要 10-30 秒，别关窗口。
start "" ".venv\Scripts\pythonw.exe" "ai_brain.py" --model %LM% --port 11434
ping -n 4 127.0.0.1 >nul
exit /b 0
