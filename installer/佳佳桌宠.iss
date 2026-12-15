[Setup]
AppId={{7C3E9A54-8B21-4F6D-9A3E-5D8C1B2A4F60}
AppName=MOCO
AppVersion=1.1.1
VersionInfoVersion=1.1.1.0
VersionInfoProductVersion=1.1.1
VersionInfoProductName=MOCO
VersionInfoDescription=MOCO 1.1.1 安装程序
AppVerName=MOCO 1.0 全功能版
DefaultDirName={autopf}\MOCOAI
DefaultGroupName=MOCO
DisableProgramGroupPage=yes
DisableDirPage=no
UsePreviousAppDir=no
OutputDir=E:\Comfy-Desktop\gongJu\桌面萌宠纯净版
OutputBaseFilename=MOCOAI_v1.1.1
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest
UninstallDisplayIcon={app}\MOCOAI.exe
SetupIconFile=E:\Comfy-Desktop\gongJu\desktop_pet\icon_girl.ico

[Languages]
Name: "cn"; MessagesFile: "compiler:Languages\ChineseSimplified.isl"

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"; GroupDescription: "附加任务："
Name: "startup"; Description: "开机自动出现（推荐）"; GroupDescription: "附加任务："

[Files]
Source: "E:\Comfy-Desktop\gongJu\desktop_pet\dist_exe\MOCOAI\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "E:\Comfy-Desktop\gongJu\desktop_pet\ai_brain.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "E:\Comfy-Desktop\gongJu\desktop_pet\asr_once.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "E:\Comfy-Desktop\gongJu\desktop_pet\clone_tts.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "E:\Comfy-Desktop\gongJu\desktop_pet\download_model.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "E:\Comfy-Desktop\gongJu\desktop_pet\USER_GUIDE_zh.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "E:\Comfy-Desktop\gongJu\desktop_pet\README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "E:\Comfy-Desktop\gongJu\desktop_pet\CHANGELOG.md"; DestDir: "{app}"; Flags: ignoreversion
; ---- 多语言文档（中文 / 繁體 / English / 日本語 / 한국어）----
Source: "E:\Comfy-Desktop\gongJu\desktop_pet\USER_GUIDE_zh-Hant.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "E:\Comfy-Desktop\gongJu\desktop_pet\USER_GUIDE_EN.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "E:\Comfy-Desktop\gongJu\desktop_pet\USER_GUIDE_JA.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "E:\Comfy-Desktop\gongJu\desktop_pet\USER_GUIDE_KO.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "E:\Comfy-Desktop\gongJu\desktop_pet\README_EN.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "E:\Comfy-Desktop\gongJu\desktop_pet\RELEASE_NOTES_EN.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "E:\Comfy-Desktop\gongJu\desktop_pet\installer\runtime\*"; DestDir: "{app}\runtime"; Flags: ignoreversion
Source: "E:\Comfy-Desktop\gongJu\desktop_pet\installer\requirements-engine.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "E:\Comfy-Desktop\gongJu\desktop_pet\installer\install_deps.bat"; DestDir: "{app}"; Flags: ignoreversion
Source: "E:\Comfy-Desktop\gongJu\desktop_pet\installer\安装模型.bat"; DestDir: "{app}"; Flags: ignoreversion
Source: "E:\Comfy-Desktop\gongJu\desktop_pet\installer\修复torch-CUDA.bat"; DestDir: "{app}"; Flags: ignoreversion
Source: "E:\Comfy-Desktop\gongJu\desktop_pet\installer\准备环境.bat"; DestDir: "{app}"; Flags: ignoreversion
Source: "E:\Comfy-Desktop\gongJu\desktop_pet\installer\打开日志.bat"; DestDir: "{app}"; Flags: ignoreversion
; 开箱可用的演示参考音：没有它，克隆引擎起来了也只会报「没有参考音」。
; onlyifdoesntexist：用户自己录过样本就别覆盖了。
Source: "E:\Comfy-Desktop\gongJu\desktop_pet\installer\runtime\master_ref.wav"; DestDir: "{app}\voice_samples"; Flags: onlyifdoesntexist
Source: "E:\Comfy-Desktop\gongJu\desktop_pet\installer\runtime\master_ref.txt"; DestDir: "{app}\voice_samples"; Flags: onlyifdoesntexist

[Dirs]
Name: "{app}\voices"

[Icons]
Name: "{group}\MOCO"; Filename: "{app}\MOCOAI.exe"; WorkingDir: "{app}"
Name: "{group}\使用说明"; Filename: "{app}\USER_GUIDE_zh.md"
Name: "{group}\查看运行日志"; Filename: "{app}\打开日志.bat"
Name: "{group}\卸载 MOCO"; Filename: "{uninstallexe}"
Name: "{autodesktop}\MOCO"; Filename: "{app}\MOCOAI.exe"; WorkingDir: "{app}"; Tasks: desktopicon
Name: "{userstartup}\MOCO"; Filename: "{app}\MOCOAI.exe"; WorkingDir: "{app}"; Tasks: startup

[Run]
Filename: "{sys}\cmd.exe"; Parameters: "/c taskkill /f /im MOCOAI.exe >nul 2>&1"; Flags: runhidden nowait skipifdoesntexist
Filename: "{app}\准备环境.bat"; WorkingDir: "{app}"; StatusMsg: "正在准备运行环境（展开便携 Python、装 pip，约 20 秒）…"; Flags: runhidden nowait skipifdoesntexist
Filename: "{app}\MOCOAI.exe"; WorkingDir: "{app}"; Description: "立即运行 MOCO（可选，没反应就用桌面图标启动）"; Flags: nowait postinstall unchecked skipifsilent
Filename: "{app}\打开日志.bat"; WorkingDir: "{app}"; Description: "打开运行日志（卡住/闪退时把最后几行发我）"; Flags: postinstall shellexec nowait unchecked skipifsilent
Filename: "{app}\USER_GUIDE_zh.md"; Description: "看一眼使用说明（第一次装建议看）"; Flags: postinstall shellexec skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}\__pycache__"
Type: filesandordirs; Name: "{app}\engine"

[Code]
procedure CurPageChanged(CurPageID: Integer);
begin
  if CurPageID = wpFinished then
    WizardForm.FinishedLabel.Caption :=
      'MOCO 已经装好了（v1.0）。' + #13#10 + #13#10 +
      '★ 第一次启动大概要等 30 秒到 1 分钟：程序在解压运行库、初始化形象和语音，' + #13#10 +
      '   这段时间屏幕上什么都没有是正常的，请耐心等，不要反复双击。' + #13#10 +
      '   如果超过 2 分钟还没出现，看 %TEMP%\pet_crash.log 里最后那段报错。' + #13#10 + #13#10 +
      '启动方式：双击桌面上的 MOCO 图标（安装后不会自动启动）。' + #13#10 +
      '第一次打开会自动弹出「依赖环境安装」面板，缺什么勾什么，点「安装勾选」即可。';
end;
