@echo off
chcp 936 >nul
setlocal enabledelayedexpansion
cd /d "%~dp0"
title MOCO 桌宠 - 一键安装

echo ==================================================
echo   MOCO 桌宠 一键安装（源码版）
echo   会建 .venv 并装依赖；已装过的自动跳过，可反复运行
echo ==================================================
echo.

set "PYEXE=py"
where py >nul 2>nul
if errorlevel 1 (
  where python >nul 2>nul
  if errorlevel 1 (
    echo [X] 这台电脑没有 Python。请先装 Python 3.10（勾选 Add to PATH）：
    echo     https://www.python.org/downloads/release/python-31011/
    start "" https://www.python.org/downloads/release/python-31011/
    pause
    exit /b 1
  )
  set "PYEXE=python"
)

rem ---------- 1. 虚拟环境 ----------
if exist ".venv\Scripts\python.exe" (
  echo [1/4] 运行环境已存在，跳过创建
) else (
  echo [1/4] 创建独立运行环境 .venv ...
  %PYEXE% -m venv .venv
  if errorlevel 1 ( echo [X] 创建失败 & pause & exit /b 1 )
)

set "VPY=%~dp0.venv\Scripts\python.exe"
set "MIRROR=-i https://mirrors.huaweicloud.com/repository/pypi/simple"

rem ---------- 2. 核心依赖 ----------
echo [2/4] 检查核心依赖（PySide6 / 语音识别 / 朗读）...
"%VPY%" -c "import PySide6, numpy, rapidocr_onnxruntime, edge_tts, soundcard" >nul 2>nul
if errorlevel 1 (
  echo       正在安装，第一次会比较久...
  "%VPY%" -m pip install -U pip %MIRROR%
  "%VPY%" -m pip install -r requirements.txt %MIRROR%
  if errorlevel 1 ( echo [X] 依赖安装失败，检查网络后重跑 & pause & exit /b 1 )
) else (
  echo       已装好，跳过
)

rem ---------- 3. 本地大模型（可选） ----------
echo.
set "WANT_AI="
if exist "models\Qwen2.5-1.5B-Instruct\config.json" goto ai_ready
if exist "models\DeepSeek-R1-Distill-Qwen-1.5B\config.json" goto ai_ready
set /p WANT_AI=要不要用本地大模型对话？（约 3GB，y=要 回车=跳过）:
if /i not "%WANT_AI%"=="y" goto ai_skip
:ai_ready
"%VPY%" -c "import torch" >nul 2>nul
if errorlevel 1 (
  echo [3/4] 安装模型运行库...
  "%VPY%" -m pip install -r requirements-ai.txt %MIRROR%
)
if not exist "models\Qwen2.5-1.5B-Instruct\config.json" (
  if not exist "models\DeepSeek-R1-Distill-Qwen-1.5B\config.json" (
    if exist "download_model.py" (
      echo       下载模型 Qwen2.5-1.5B（约 3GB，走国内镜像）...
      "%VPY%" download_model.py
    )
  )
)
goto voice
:ai_skip
echo [3/4] 跳过本地大模型（以后重跑本文件即可）

rem ---------- 4. 声音克隆（可选） ----------
:voice
echo.
if exist ".venv\Lib\site-packages\f5_tts" goto done
set /p WANT_V=要装「我的声音」（F5-TTS，约 3GB）吗？y=要 回车=跳过:
if /i "%WANT_V%"=="y" (
  echo [4/4] 安装声音克隆依赖...
  "%VPY%" -m pip install -r requirements-voice.txt %MIRROR%
) else (
  echo [4/4] 跳过声音克隆
)

:done
echo.
echo ==================================================
echo   装好了！双击 2_启动桌宠.bat 就会出现她要的桌面
echo ==================================================
pause
endlocal