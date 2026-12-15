@echo off
chcp 936 >nul
cd /d "%~dp0"
echo ============================================
echo  安装“我的声音”（F5-TTS 零样本克隆）
echo  装在 .venv 里，和桌宠共用一个环境
echo  需要约 3GB 空间 + 支持 CUDA 的显卡
echo ============================================
if not exist ".venv\Scripts\python.exe" (
  echo [X] 没找到 .venv，先双击 一键安装.bat
  pause
  exit /b 1
)
set "PY=%~dp0.venv\Scripts\python.exe"
set "MIRROR=-i https://mirrors.huaweicloud.com/repository/pypi/simple"

echo [1/4] 检查 torch 的 CUDA 版...
"%PY%" -c "import torch;assert torch.cuda.is_available()" >nul 2>nul
if errorlevel 1 (
  echo       装 cu128 版 torch / torchaudio，约 2.7GB，慢慢等
  "%PY%" -m pip install --force-reinstall --no-deps torch==2.11.0+cu128 torchaudio==2.11.0+cu128 --index-url https://download.pytorch.org/whl/cu128
  if errorlevel 1 ( echo [X] torch 装失败，检查网络或显卡驱动 & pause & exit /b 1 )
) else (
  echo       已经有了，跳过
)

echo [2/4] 装 f5-tts 运行库...
"%PY%" -m pip install f5-tts soundfile %MIRROR%
"%PY%" -m pip install --no-deps torchaudio==2.11.0+cu128 --index-url https://download.pytorch.org/whl/cu128
if errorlevel 1 ( echo [X] f5-tts 装失败 & pause & exit /b 1 )

echo [3/4] 预先下权重（约 1.3GB，走 hf-mirror）...
set HF_ENDPOINT=https://hf-mirror.com
"%PY%" -c "from f5_tts.api import F5TTS; F5TTS(model='F5TTS_v1_Base', device='cuda'); print('model ok')"
if errorlevel 1 ( echo [X] 权重没下来，回头再双击一次本文件 & pause & exit /b 1 )

echo [4/4] 自检...
"%PY%" -c "import f5_tts,torch,torchaudio,soundfile;print('f5_tts ok  torch',torch.__version__,'cuda',torch.cuda.is_available())"
echo.
echo 装好了：右键萌宠 - 声音 - 现场录一段
pause
