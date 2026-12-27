; Inno Setup script: builds installer\Output\CacheSimulator-Setup.exe
; Build everything with:  powershell -File build.ps1
#define AppName "Cache Simulator"
#define AppVersion "1.0"
#define AppExe "CacheSimulator.exe"

[Setup]
AppId={{8F3C2A4E-6B1D-4E7A-9C55-2D7E1F0A9B31}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=COAL Cache Simulator Project
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
; Per-user install: no admin rights / UAC prompt needed.
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=Output
OutputBaseFilename=CacheSimulator-Setup
SetupIconFile=..\assets\icon.ico
UninstallDisplayIcon={app}\{#AppExe}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
; The app has no window of its own to close politely, so end it before replacing files.
CloseApplications=force

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\CacheSimulator\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{group}\Uninstall {#AppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{sys}\taskkill.exe"; Parameters: "/F /IM {#AppExe}"; Flags: runhidden; RunOnceId: "StopApp"

[UninstallDelete]
; Traces the app generated on first launch.
Type: filesandordirs; Name: "{localappdata}\CacheSimulator"
