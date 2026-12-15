@echo off
chcp 936 >nul
cd /d "%~dp0"
title 佳佳桌宠 - 修复 torch（装回 CUDA 版）
color 0E
set "PY=%~dp0engine\python.exe"
if not exist "%PY%" (
    echo 还没装运行库，先双击 一键安装依赖.bat
    pause
    exit /b 1
)
echo 当前 torch 状态：
"%PY%" -c "import torch; print('  ', torch.__version__, '| CUDA可用', torch.cuda.is_available())"
echo.
echo 正在装回 CUDA 12.8 版（约 2.5GB）...
"%PY%" -m pip install --force-reinstall torch torchaudio --index-url https://download.pytorch.org/whl/cu128
if errorlevel 1 goto fail
echo.
"%PY%" -c "import torch; print('  现在：', torch.__version__, '| CUDA可用', torch.cuda.is_available())"
echo.
echo 好了。回桌宠点「检测」看看。
pause
exit /b 0
:fail
echo 装失败：多半是网络。换个时间再跑一次。
pause
exit /b 1
