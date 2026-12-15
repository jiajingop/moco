; MOCO 桌面萌宠 v1.1.2 安装程序（按 1.1.1 的老规范：onedir 文件夹 + Inno Setup）
; 用：ISCC.exe MOCO_1.1.2_dir.iss
; 产物：E:\Comfy-Desktop\gongJu\desktop_pet\dist_installer\MOCOAI_v1.1.2_setup.exe

#define MyAppName "MOCO 桌面萌宠"
#define MyAppVersion "1.1.2"
#define MyAppExeName "MOCOAI.exe"
#define SrcRoot "E:\Comfy-Desktop\gongJu\desktop_pet"
#define SrcApp SrcRoot + "\dist_dir\MOCOAI"

[Setup]
AppId={{7C3E9A54-8B21-4F6D-9A3E-5D8C1B2A4F60}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher=MOCO
AppPublisherURL=https://github.com/jiajingop/moco
AppSupportURL=https://github.com/jiajingop/moco
VersionInfoVersion=1.1.2.0
VersionInfoProductVersion=1.1.2
VersionInfoProductName=MOCO
VersionInfoCompany=MOCO
VersionInfoDescription=MOCO 桌面萌宠 1.1.2 安装程序
DefaultDirName={autopf}\MOCO
DefaultGroupName=MOCO
DisableProgramGroupPage=yes
DisableDirPage=no
UsePreviousAppDir=yes
AllowNoIcons=yes
OutputDir={#SrcRoot}\dist_installer
OutputBaseFilename=MOCOAI_v1.1.2_setup
SetupIconFile={#SrcRoot}\icon_girl.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
LicenseFile={#SrcRoot}\LICENSE
MinVersion=10.0
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "cn"; MessagesFile: "compiler:Languages\ChineseSimplified.isl"

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"; GroupDescription: "附加任务："; Flags: checkedonce

[Files]
; 目录版：exe + 全部依赖 DLL + 素材，原样铺到安装目录（跟 1.1.1 一样，启动就是普通进程，不做自解压）
Source: {#SrcApp}\*; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#SrcRoot}\LICENSE"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; IconFilename: "{app}\{#MyAppExeName}"
Name: "{group}\使用说明"; Filename: "{app}\USER_GUIDE_zh.md"
Name: "{group}\卸载 {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; IconFilename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "立即启动 {#MyAppName}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: files; Name: "{app}\*.log"

[Code]
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  Msg: String;
begin
  if CurUninstallStep = usPostUninstall then
  begin
    Msg := '要不要连你的配置和形象素材一起删掉？' + #13#10 + #13#10 +
           '• 点是：连 config_girl.json、assets_lib 里的形象、语音包一起清空，文件夹删干净' + #13#10 +
           '• 点否：只删程序，配置留着，以后重装还是原来那只';
    if DirExists(ExpandConstant('{app}')) then
    begin
      if MsgBox(Msg, mbConfirmation, MB_YESNO) = IDYES then
        DelTree(ExpandConstant('{app}'), True, True, True);
    end;
  end;
end;
