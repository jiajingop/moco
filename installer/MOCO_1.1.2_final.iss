; MOCO 1.1.2 安装程序 —— 规范完全照 1.1.1（installer\佳佳桌宠.iss）
; 做法：PyInstaller 目录版 dist_112\MOCOAI\* → Inno Setup 打包
; 装完就是 MOCOAI.exe + 全部依赖 DLL 的普通文件夹，不做任何自解压，启动即普通进程。
#ifndef MyVer
  #define MyVer "1.1.6"
#endif
#ifndef SrcDist
  #define SrcDist "dist_116"
#endif
#define SrcRoot "E:\Comfy-Desktop\gongJu\desktop_pet"
#ifndef MyOut
  #define MyOut "MOCOAI_v1.1.6"
#endif

[Setup]
AppId={{7C3E9A54-8B21-4F6D-9A3E-5D8C1B2A4F60}
AppName=MOCO
AppVersion={#MyVer}
VersionInfoVersion=1.1.6.0
VersionInfoProductVersion={#MyVer}
VersionInfoProductName=MOCO
VersionInfoDescription=MOCO 1.1.6 安装程序
AppVerName=MOCO {#MyVer} 全功能版
DefaultDirName={autopf}\MOCOAI
DefaultGroupName=MOCO
DisableProgramGroupPage=yes
DisableDirPage=no
UsePreviousAppDir=no
OutputDir={#SrcRoot}\dist_installer
OutputBaseFilename={#MyOut}
Compression=lzma2/max
SolidCompression=yes
; 2026-12-19：1.1.6 打包时 islzma.dll 在 lzma2/max 多线程压缩阶段抛过
; 「Worker thread terminated unexpectedly / Access violation」，改成让压缩在线程独立进程里跑，
; 内存也算在子进程里，装包结果不变（体积、安装流程一致）。
LZMAUseSeparateProcess=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest
UninstallDisplayIcon={app}\MOCOAI.exe
SetupIconFile={#SrcRoot}\icon_girl.ico

[Languages]
Name: "cn"; MessagesFile: "compiler:Languages\ChineseSimplified.isl"

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"; GroupDescription: "附加任务："
Name: "startup"; Description: "开机自动出现（推荐）"; GroupDescription: "附加任务："

[Files]
; 整个目录版一次性装进去：MOCOAI.exe + 依赖 DLL + 形象 + 5 个官方音色 + 文档
Source: "{#SrcRoot}\{#SrcDist}\MOCOAI\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
; 「环境检测」面板里一键装便携 Python 靠的就是这个 runtime 目录（照 1.1.1 的规范）
Source: "{#SrcRoot}\installer\runtime\*"; DestDir: "{app}\runtime"; Flags: ignoreversion recursesubdirs createallsubdirs
; 面板「一键BAT」要找的一键安装依赖.bat，以及它要用的全量清单（照源码 .venv 导出）
Source: "{#SrcRoot}\一键安装依赖.bat"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#SrcRoot}\requirements-engine.txt"; DestDir: "{app}"; Flags: ignoreversion
; 说明文档：PyInstaller 会把 datas 里的 md 塞进 _internal\，快捷方式和"打开说明"都找不到，
; 所以在这里再放一份到根目录（几十 KB，用户双击就能看）
Source: "{#SrcRoot}\使用说明.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#SrcRoot}\使用說明_繁體.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#SrcRoot}\README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#SrcRoot}\README_EN.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#SrcRoot}\CHANGELOG.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#SrcRoot}\RELEASE_NOTES_1.1.5.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#SrcRoot}\RELEASE_NOTES_1.1.5_繁體.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#SrcRoot}\RELEASE_NOTES_1.1.5_EN.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#SrcRoot}\RELEASE_NOTES_1.1.5_JA.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#SrcRoot}\RELEASE_NOTES_1.1.5_KO.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#SrcRoot}\USER_GUIDE_EN.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#SrcRoot}\USER_GUIDE_JA.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#SrcRoot}\USER_GUIDE_KO.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#SrcRoot}\资源占用说明.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#SrcRoot}\docs_assets\*"; DestDir: "{app}\docs_assets"; Flags: ignoreversion recursesubdirs createallsubdirs

[Dirs]
Name: "{app}\voices"

[Icons]
Name: "{group}\MOCO"; Filename: "{app}\MOCOAI.exe"; WorkingDir: "{app}"
Name: "{group}\一键安装依赖（装便携 Python）"; Filename: "{app}\一键安装依赖.bat"; WorkingDir: "{app}"
Name: "{group}\使用说明"; Filename: "{app}\使用说明.md"
Name: "{group}\卸载 MOCO"; Filename: "{uninstallexe}"
Name: "{autodesktop}\MOCO"; Filename: "{app}\MOCOAI.exe"; WorkingDir: "{app}"; Tasks: desktopicon
Name: "{userstartup}\MOCO"; Filename: "{app}\MOCOAI.exe"; WorkingDir: "{app}"; Tasks: startup

[Run]
Filename: "{sys}\cmd.exe"; Parameters: "/c taskkill /f /im MOCOAI.exe >nul 2>&1"; Flags: runhidden nowait skipifdoesntexist
Filename: "{app}\MOCOAI.exe"; WorkingDir: "{app}"; Description: "立即运行 MOCO（没反应就用桌面图标启动）"; Flags: nowait postinstall unchecked skipifsilent

[UninstallRun]
; 卸载前先把还挂在这个目录上的进程（MOCOAI.exe、便携 Python、pip、ollama 子进程）全按掉，
; 否则 engine\python.exe 占着文件，删不掉就变成"卸载有残留"
Filename: "{sys}\WindowsPowerShell\v1.0\powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -Command ""Get-CimInstance Win32_Process | Where-Object {{ $_.ExecutablePath -ne $null -and $_.ExecutablePath.StartsWith('{app}') }} | ForEach-Object {{ Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }}"""; Flags: runhidden waituntilterminated; RunOnceId: "KillProcsByPath"
Filename: "{sys}\cmd.exe"; Parameters: "/c taskkill /f /im MOCOAI.exe >nul 2>&1"; Flags: runhidden waituntilterminated skipifdoesntexist; RunOnceId: "KillMOCOAI"

[UninstallDelete]
; 安装包自己释放的文件 Inno 会记账，但"运行时装出来"的这些东西它不认识，
; 不写在这里就是卸载残留：便携 Python、pip 装进 engine 的一堆包、缓存、配置、日志、模型
Type: filesandordirs; Name: "{app}\engine"
Type: filesandordirs; Name: "{app}\runtime"
Type: filesandordirs; Name: "{app}\venv-tts"
Type: filesandordirs; Name: "{app}\docs"
Type: filesandordirs; Name: "{app}\__pycache__"
Type: files; Name: "{app}\icon_girl.ico"
Type: files; Name: "{app}\icon_girl.png"
Type: files; Name: "{app}\splash.png"
Type: files; Name: "{app}\config*.json"
Type: files; Name: "{app}\*.log"
Type: files; Name: "{app}\install_marker.txt"
Type: files; Name: "{app}\thermo_cache.json"
Type: filesandordirs; Name: "{app}\docs_assets"

[Code]
{ 装之前先"扫一遍屋子"：
  上一次装/卸留下的 engine（便携 Python、pip 装进去的包）可能还被 python.exe 占着，
  这时直接往里写文件就会报"无法创建文件夹"。所以先按路径把挂在安装目录下的进程停掉，
  再清掉 runtime 目录，保证还能往老位置装。用户数据（模型、声音样本、自建形象）一律不动。 }
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  rc: Integer;
  cmd: String;
begin
  Result := '';
  cmd := '-NoProfile -ExecutionPolicy Bypass -Command "' +
         'Get-CimInstance Win32_Process | Where-Object ' + Chr(123) + ' $_.ExecutablePath -ne $null -and $_.ExecutablePath.StartsWith(''' + ExpandConstant('{app}') + ''') ' + Chr(125) + ' | ' +
         'ForEach-Object ' + Chr(123) + ' Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue ' + Chr(125) + '"';
  Exec(ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe'), cmd, '', SW_HIDE,
       ewWaitUntilTerminated, rc);

  if not NeedsRestart then
  begin
    DelTree(ExpandConstant('{app}\engine'), True, True, True);
    DelTree(ExpandConstant('{app}\__pycache__'), True, True, True);
    DeleteFile(ExpandConstant('{app}\install_marker.txt'));
  end;
end;

{ 装完写一个 install_marker.txt：程序看到它就知道"这是刚装的新包"，
  于是第一次启动会把环境检测面板自动摆出来，并且把联网灯打开。 }
procedure CurStepChanged(CurStep: TSetupStep);
var
  mark: String;
begin
  if CurStep = ssPostInstall then
  begin
    mark := 'install-' + GetDateTimeString('yyyymmddhhnnss', '-', ':');
    SaveStringToFile(ExpandConstant('{app}\install_marker.txt'), mark, False);
  end;
end;

{ 卸载前问一句：模型 / 录音样本 / 自建形象 要不要留？
  这几样重装后能直接接着用，但用户既然点了卸载，默认选项还是"全删干净"。 }
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  keepData: Boolean;
begin
  if CurUninstallStep = usUninstall then
  begin
    keepData := False;
    if not UninstallSilent then
      keepData := (MsgBox('要不要把「模型 / 声音样本 / 自建形象」留下来？' + #13#10 + #13#10 +
                          '选「是」：这几样删不掉，重装后能直接用（占用空间不变）。' + #13#10 +
                          '选「否」：连它们一起删干净，卸载后不留一个文件。',
                          mbConfirmation, MB_YESNO) = IDYES);

    if not keepData then
    begin
      DelTree(ExpandConstant('{app}\models'), True, True, True);
      DelTree(ExpandConstant('{app}\voice'), True, True, True);
      DelTree(ExpandConstant('{app}\voices'), True, True, True);
      DelTree(ExpandConstant('{app}\voice_pack'), True, True, True);
      DelTree(ExpandConstant('{app}\voice_samples'), True, True, True);
      DelTree(ExpandConstant('{app}\assets'), True, True, True);
      DelTree(ExpandConstant('{app}\assets_girl'), True, True, True);
      DelTree(ExpandConstant('{app}\assets_lib'), True, True, True);
      DelTree(ExpandConstant('{app}\形象'), True, True, True);
      DelTree(ExpandConstant('{app}\开源模型上传'), True, True, True);
    end;
  end;
end;
