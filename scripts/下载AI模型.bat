@echo off
chcp 65001 >nul
title �������� AI ģ��
cd /d "%~dp0"

set "PY=%~dp0.venv\Scripts\python.exe"
if not exist "%PY%" (
  echo [X] 没找到 .venv，先跑 install.bat
  pause
  exit /b
)

echo ==========================================================
echo   ���ر�������ģ�ͣ��� hf-mirror ���ھ���
echo   Ĭ�� Qwen2.5-1.5B��Լ 3GB����Ҫ DeepSeek ���������� download_model.py 1.5b
echo ==========================================================
echo.

if "%~1"=="" ( "%PY%" download_model.py qwen ) else ( "%PY%" download_model.py %~1 )

echo.
if exist "models\Qwen2.5-1.5B-Instruct\model.safetensors" (
  echo [���] ģ�;�λ�����ڿ���˫��������AI����.bat����
) else (
  echo [û����] ������˿�����˫��һ�Σ��������
)
pause
