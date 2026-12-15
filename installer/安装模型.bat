@echo off
chcp 936 >nul
cd /d "%~dp0"
title 佳佳桌宠 - 下载本地模型 / 权重
set "PY=%~dp0engine\python.exe"
set "HF_ENDPOINT=https://hf-mirror.com"
set "HF_HUB_ENABLE_HF_TRANSFER=0"
set "OL="
where ollama >nul 2>nul && set "OL=ollama"
if not defined OL if exist "%LOCALAPPDATA%\Programs\Ollama\ollama.exe" set "OL=%LOCALAPPDATA%\Programs\Ollama\ollama.exe"
if not defined OL if exist "%ProgramFiles%\Ollama\ollama.exe" set "OL=%ProgramFiles%\Ollama\ollama.exe"
if not exist "%PY%" (
    echo 还没装运行库，先双击 一键安装依赖.bat
    pause
    exit /b 1
)

:menu
cls
echo ============================================================
echo    下模型（小模型走 hf-mirror，大模型走 ollama；断了重跑接着下）
echo    模型不随安装包，想用哪个下哪个
echo    ★ 是按显存挑的推荐项；8G->D/E  12G->E  16G->7  24G->7  32G->8/A
echo ------------------------------------------------------------
echo    ---- 日常小模型（HF 直下）----
echo    1  Qwen2.5-1.5B-Instruct        约 3GB   ★ 8G 及以下首选
echo    2  DeepSeek-R1-1.5B             约 3GB   备选，答得更绕
echo    3  Qwen2.5-3B-Instruct          约 7GB   8G 想更聪明就它
echo    4  DeepSeek-R1-7B               约 15GB  不推荐：8G 卡跑不动
echo    5  whisper 语音识别             约 460MB 按住说话必装
echo    6  F5-TTS 克隆权重              约 1.3GB 声音克隆必装
echo    ---- ollama 大模型（按显卡选，自动 Q4 量化）----
echo    D  Qwen2.5-3B                  约 2GB   ★ 5060 8G 首选
echo    E  Qwen2.5-7B                  约 5GB   ★ 5060 / 5070 推荐
echo    F  DeepSeek-R1-7B              约 5GB   5060 / 5070 先思考版
echo    7  Qwen2.5-14B                 约 9GB   ★ 5070Ti / 5080 推荐
echo    9  DeepSeek-R1-14B             约 9GB   5070Ti / 5080 先思考版
echo    8  Qwen2.5-32B                 约 20GB  ★ 5090 推荐
echo    A  DeepSeek-R1-32B             约 20GB  5090 长推理版
echo    ---- HF 全量（不量化，要 32G 显存，占盘大）----
echo    B  Qwen2.5-14B-Instruct        约 28GB  不推荐：先试 8 号(ollama)
echo    C  DeepSeek-R1-14B             约 28GB  不推荐：先试 A 号(ollama)
echo    L  看已经下好了哪些
echo    0  退出
echo ============================================================
set "c="
set "K="
set "OT="
set /p c=输入数字 / 字母后回车：
if "%c%"=="1" set "K=qwen"
if "%c%"=="2" set "K=1.5b"
if "%c%"=="3" set "K=3b"
if "%c%"=="4" set "K=7b"
if "%c%"=="5" set "K=whisper"
if "%c%"=="6" goto f5
if "%c%"=="D" set "OT=qwen2.5:3b"
if "%c%"=="d" set "OT=qwen2.5:3b"
if "%c%"=="E" set "OT=qwen2.5:7b"
if "%c%"=="e" set "OT=qwen2.5:7b"
if "%c%"=="F" set "OT=deepseek-r1:7b"
if "%c%"=="f" set "OT=deepseek-r1:7b"
if "%c%"=="7" set "OT=qwen2.5:14b"
if "%c%"=="8" set "OT=qwen2.5:32b"
if "%c%"=="9" set "OT=deepseek-r1:14b"
if "%c%"=="A" set "OT=deepseek-r1:32b"
if "%c%"=="a" set "OT=deepseek-r1:32b"
if "%c%"=="B" set "K=14b"
if "%c%"=="b" set "K=14b"
if "%c%"=="C" set "K=ds14b"
if "%c%"=="c" set "K=ds14b"
if "%c%"=="L" goto list
if "%c%"=="l" goto list
if "%c%"=="0" exit /b 0
if defined OT goto ol
if not "%K%"=="" goto dl
echo 没这个选项，重来
timeout /t 2 >nul
goto menu

:dl
echo.
echo 正在下载 %K% ...
"%PY%" "%~dp0download_model.py" %K%
echo.
echo 下完了。（中途断了就再跑一次，会接着下）
pause
goto menu

:ol
if not defined OL (
    echo.
    echo 这台还没装 ollama，大模型要靠它跑。
    echo   1^) 现在帮你打开下载页：https://ollama.com/download/windows
    echo   2^) 装完关掉这个窗口重开，再选一次
    start "" https://ollama.com/download/windows
    pause
    goto menu
)
echo.
echo 正在拉 %OT%（约几 GB 到 20GB，断了重跑会接着下）...
"%OL%" pull %OT%
echo.
echo 拉完了。桌宠里：右键 - 本地模型 - 打开本地模型 就会用它。
pause
goto menu

:f5
echo.
echo 正在下 F5-TTS 权重（只下 v1_Base 这一套，约 1.3GB）...
"%PY%" -c "import os;os.environ.setdefault('HF_ENDPOINT','https://hf-mirror.com');from huggingface_hub import snapshot_download as s;s('SWivid/F5-TTS', allow_patterns=['F5TTS_v1_Base/*','*.txt','*.json','*.yaml'])"
echo.
pause
goto menu

:list
echo.
echo --- 本地 HF 权重 ---
if exist "%~dp0models\Qwen2.5-1.5B-Instruct"         echo   [有] Qwen2.5-1.5B
if exist "%~dp0models\DeepSeek-R1-Distill-Qwen-1.5B" echo   [有] DeepSeek-R1-1.5B
if exist "%~dp0models\Qwen2.5-3B-Instruct"           echo   [有] Qwen2.5-3B
if exist "%~dp0models\DeepSeek-R1-Distill-Qwen-7B"   echo   [有] DeepSeek-R1-7B
if exist "%~dp0models\Qwen2.5-14B-Instruct"          echo   [有] Qwen2.5-14B（HF 全量）
if exist "%~dp0models\DeepSeek-R1-Distill-Qwen-14B"  echo   [有] DeepSeek-R1-14B（HF 全量）
if exist "%~dp0models\whisper"                       echo   [有] whisper 语音识别
if exist "%USERPROFILE%\.cache\huggingface\hub\models--SWivid--F5-TTS" echo   [有] F5-TTS 克隆权重
echo --- ollama 里的 ---
if defined OL (
    "%OL%" list
) else (
    echo   没装 ollama（装了大模型才有）
)
echo.
pause
goto menu
