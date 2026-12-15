@echo off
chcp 936 >nul
setlocal enabledelayedexpansion
cd /d "%~dp0"
title 佳佳桌宠 - 一键安装运行库（联网下载）
color 0F

echo ============================================================
echo    佳佳桌宠 - 运行库安装（自动联网下载，不用源码版）
echo    装完 EXE 版就能用：本地大脑 / 语音识别 / 声音克隆
echo    当前位置：%CD%
echo ============================================================
echo.

set "PY=%~dp0engine\python.exe"
set "PYDIR=%~dp0engine"
set "RT=%~dp0runtime"
set "HF_ENDPOINT=https://hf-mirror.com"
set "PIP_DISABLE_PIP_VERSION_CHECK=1"

rem ================= 1. 便携 Python =================
if exist "%PY%" goto haspy
echo [1/6] 第一步：装 Python（便携版，8MB，后面所有东西都装在它里面）
if not exist "%RT%" mkdir "%RT%"
if not exist "%RT%\python-embed.zip" (
    echo       包里没带，正在从 python.org 下载（约 8MB）...
    powershell -NoProfile -ExecutionPolicy Bypass -Command "Invoke-WebRequest -Uri 'https://www.python.org/ftp/python/3.10.11/python-3.10.11-embed-amd64.zip' -OutFile '%RT%\python-embed.zip'"
    if errorlevel 1 goto fail
)
if exist "%PYDIR%" rmdir /s /q "%PYDIR%"
powershell -NoProfile -ExecutionPolicy Bypass -Command "Expand-Archive -LiteralPath '%RT%\python-embed.zip' -DestinationPath '%PYDIR%' -Force"
if errorlevel 1 goto fail
> "%PYDIR%\python310._pth" echo python310.zip
>> "%PYDIR%\python310._pth" echo .
>> "%PYDIR%\python310._pth" echo Lib\site-packages
>> "%PYDIR%\python310._pth" echo import site
if not exist "%PYDIR%\Lib\site-packages" mkdir "%PYDIR%\Lib\site-packages"
:haspy
if not exist "%PY%" goto fail
for /f "delims=" %%v in ('"%PY%" -V 2^>^&1') do echo [1/6] 装好了：%%v
echo.

rem ================= 2. pip =================
echo [2/6] 给这个 Python 装 pip（有了它才能装别的）
if not exist "%RT%\get-pip.py" (
    powershell -NoProfile -ExecutionPolicy Bypass -Command "Invoke-WebRequest -Uri 'https://bootstrap.pypa.io/get-pip.py' -OutFile '%RT%\get-pip.py'"
    if errorlevel 1 goto fail
)
"%PY%" "%RT%\get-pip.py" --no-warn-script-location
if errorlevel 1 goto fail
"%PY%" -m pip install --upgrade pip
echo.

rem ================= 3. torch =================
echo [3/6] 装 torch + torchaudio（CUDA 12.8 版，约 2.5GB，慢是正常的）
echo       想中断就关窗口，重跑会接着来。
"%PY%" -m pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu128
if errorlevel 1 (
    echo       CUDA 版没装上，先退回 CPU 版（能跑，只是慢）
    "%PY%" -m pip install torch torchaudio --index-url https://download.pytorch.org/whl/cpu
)
echo.

rem ================= 4. 全部依赖（照源码版） =================
echo [4/6] 装全部依赖（照源码版 .venv 的清单，179 个包，联网下载）
if exist "%~dp0requirements-engine.txt" (
    "%PY%" -m pip install -r "%~dp0requirements-engine.txt" -i https://pypi.tuna.tsinghua.edu.cn/simple
    if errorlevel 1 (
        echo       整单没全成，个别包重试一遍 ...
        "%PY%" -m pip install -r "%~dp0requirements-engine.txt" -i https://pypi.tuna.tsinghua.edu.cn/simple --retries 5
    )
) else (
    echo       没找到 requirements-engine.txt，改装常用件
    "%PY%" -m pip install soundfile soundcard numpy edge-tts pydub
    "%PY%" -m pip install faster-whisper
    "%PY%" -m pip install transformers accelerate safetensors huggingface_hub
)
echo.

rem ================= 5. F5-TTS 本体 =================
echo [5/6] 装 F5-TTS 本体（--no-deps：只放本体，不再动 torch）
"%PY%" -m pip install f5-tts --no-deps -i https://pypi.tuna.tsinghua.edu.cn/simple
if errorlevel 1 echo        [提示] 本体没装上，往上看报错（大多是网络断了）
echo.

rem ================= 6. 自检 =================
echo [6/6] 自检 ...
"%PY%" -c "import torch; print('  torch', torch.__version__, '| CUDA可用', torch.cuda.is_available())"
"%PY%" -c "import torchaudio, soundfile, edge_tts; print('  torchaudio / soundfile / edge-tts OK')"
"%PY%" -c "import faster_whisper; print('  faster-whisper OK')"
"%PY%" -c "import transformers; print('  transformers', transformers.__version__)"
"%PY%" -c "import f5_tts.api; print('  F5-TTS 声音克隆 OK')"
where ffmpeg >nul 2>nul
if errorlevel 1 echo   提示：没找到 ffmpeg（视频转码才用，不影响说话和克隆）

echo.
echo ============================================================
echo   完成了。回桌宠：右键 - 安装依赖 - 点「检测」，绿了就能用。
echo   如果上面写着 CUDA可用 False，跑一下 修复torch-CUDA.bat
echo   模型不随包：用 安装模型.bat 选着下，或自己拷 models 目录
echo ============================================================
pause
exit /b 0

:fail
echo.
echo [失败] 上一步没成功。常见原因：没网、网络被拦、磁盘空间不够。
echo        直接重新双击本文件再跑一次，已经下好的不会重下。
pause
exit /b 1
