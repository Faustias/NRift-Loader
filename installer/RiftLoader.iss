; Rift Loader Installer (Inno Setup 6)
#define MyAppName "Rift Loader"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "SNT"
#define MyAppExe "RiftLoader.exe"

[Setup]
AppId={{6F1C2B7A-3D4E-4A8B-9C21-5E7F0A1B2C3D}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
DisableWelcomePage=no
; Installs for the current user without requiring administrator privileges
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=RiftLoader-Setup
SetupIconFile=..\icon.ico
UninstallDisplayIcon={app}\{#MyAppExe}
UninstallDisplayName={#MyAppName}
WizardStyle=modern dark
WizardImageFile=wizard_100.bmp,wizard_125.bmp,wizard_150.bmp,wizard_200.bmp,wizard_250.bmp
WizardSmallImageFile=small_100.bmp,small_125.bmp,small_150.bmp,small_200.bmp,small_250.bmp
WizardImageStretch=yes
Compression=lzma2/ultra64
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\build_onedir\RiftLoader\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExe}"; Description: "{cm:LaunchProgram,{#MyAppName}}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; App config and downloaded FFmpeg
Type: filesandordirs; Name: "{localappdata}\RiftLoader"
