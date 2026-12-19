@echo off
chcp 936 >nul
cd /d "%~dp0"
title MOCO 桌宠 - 编辑工具

set "VPY=%~dp0.venv\Scripts\python.exe"
if not exist "%VPY%" (
  echo [X] 还没装运行环境，请先双击 1_一键安装.bat
  pause
  exit /b 1
)

:menu
cls
echo ==================================================
echo   MOCO 桌宠 编辑工具
echo   调完记得在桌宠里右键重新加载，或重启桌宠
echo ==================================================
echo.
echo   1. 键盘摆放 / 飘字位置   （键盘贴在立绘哪儿、角度、大小）
echo   2. 鼠标摆放             （鼠标位置、大小、按住效果）
echo   3. 手臂手指             （手臂跟随、袖口）
echo   4. 左手                 （左手局部微调）
echo   5. 右手                 （右手局部微调）
echo   6. 生成发亮字母         （按键盘重出键帽图）
echo   7. 重新抠图             （白底图 -> 透明，高级）
echo.
echo   0. 退出
echo.
set /p C=请输入序号再回车:
if "%C%"=="1" goto k1
if "%C%"=="2" goto k2
if "%C%"=="3" goto k3
if "%C%"=="4" goto k4
if "%C%"=="5" goto k5
if "%C%"=="6" goto k6
if "%C%"=="7" goto k7
if "%C%"=="0" exit /b 0
goto menu

:k1
if not exist "tools_key_glow_editor.py" goto nofile
"%VPY%" tools_key_glow_editor.py
goto back

:k2
if not exist "tools_mouse_place_editor.py" goto nofile
"%VPY%" tools_mouse_place_editor.py
goto back

:k3
if not exist "tools_arm_editor.py" goto nofile
"%VPY%" tools_arm_editor.py
goto back

:k4
if not exist "tools_hand_editor.py" goto nofile
"%VPY%" tools_hand_editor.py --left
goto back

:k5
if not exist "tools_hand_editor.py" goto nofile
"%VPY%" tools_hand_editor.py --right
goto back

:k6
if not exist "tools_gen_key_glow.py" goto nofile
echo 正在生成发亮字母（键帽）...
"%VPY%" tools_gen_key_glow.py
echo 产物：assets_lib\桌宠_03_少女\keys_glow
goto back

:k7
if not exist "tools_cutout_v2.py" goto nofile
echo 正在重新抠图（白底 -> 透明）...
"%VPY%" tools_cutout_v2.py --sheet
echo 产物：assets_lib 里的透明图，对照图在 _grid 目录（如有）
goto back

:nofile
echo [X] 这个工具脚本不在本目录里，跳过。
:back
echo.
pause
goto menu