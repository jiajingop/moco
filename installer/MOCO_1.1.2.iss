; MOCO 桌面萌宠 v1.1.2 安装程序（Inno Setup 6）
; 用：ISCC.exe MOCO_1.1.2.iss
; 产物：E:\Comfy-Desktop\gongJu\desktop_pet\dist_installer\MOCOAI_v1.1.2_setup.exe

#define MyAppName "MOCO 桌面萌宠"
#define MyAppVersion "1.1.2"
#define MyAppExeName "MOCOAI.exe"
#define SrcRoot "E:\Comfy-Desktop\gongJu\desktop_pet"
#define SrcExe SrcRoot + "\dist_lite\MOCOAI_v1.1.2.exe"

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
; 主程序：单文件，内置素材（首次运行自动释放到安装目录）
Source: {#SrcExe}; DestDir: "{app}"; DestName: "{#MyAppExeName}"; Flags: ignoreversion
; 文档
Source: "{#SrcRoot}\USER_GUIDE_zh.md";        DestDir: "{app}"; Flags: ignoreversion
Source: "{#SrcRoot}\USER_GUIDE_zh-Hant.md";   DestDir: "{app}"; Flags: ignoreversion
Source: "{#SrcRoot}\README.md";          DestDir: "{app}"; Flags: ignoreversion
Source: "{#SrcRoot}\README_EN.md";       DestDir: "{app}"; Flags: ignoreversion
Source: "{#SrcRoot}\CHANGELOG.md";       DestDir: "{app}"; Flags: ignoreversion
Source: "{#SrcRoot}\RELEASE_NOTES_1.1.2.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#SrcRoot}\USER_GUIDE_EN.md";   DestDir: "{app}"; Flags: ignoreversion
Source: "{#SrcRoot}\USER_GUIDE_JA.md";   DestDir: "{app}"; Flags: ignoreversion
Source: "{#SrcRoot}\USER_GUIDE_KO.md";   DestDir: "{app}"; Flags: ignoreversion
Source: "{#SrcRoot}\LICENSE";            DestDir: "{app}"; Flags: ignoreversion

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
var
  KeepData: Boolean;

function InitializeSetup(): Boolean;
begin
  Result := True;
end;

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

 procedure CurStepChanged(CurStep: TSetupStep);
 begin
 end;
