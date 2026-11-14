; Inno Setup script for ByteBell Code. Built by build.ps1 (passes /DAppVersion=x.y.z).
#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

[Setup]
AppId={{6F0B2B8E-5C1D-4C77-9E0A-BB0C0DE0001A}
AppName=ByteBell Code
AppVersion={#AppVersion}
AppPublisher=ByteBellSoftware
DefaultDirName={autopf}\ByteBell Code
DefaultGroupName=ByteBell Code
; per-user install by default: no administrator rights needed
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=..\..\dist
OutputBaseFilename=ByteBellCode-Setup-{#AppVersion}
SetupIconFile=icon.ico
UninstallDisplayIcon={app}\ByteBellCode.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "dutch"; MessagesFile: "compiler:Languages\Dutch.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "openwith"; Description: "Add ""Edit with ByteBell Code"" to the right-click menu of files"; GroupDescription: "Explorer:"; Flags: unchecked

[Files]
Source: "..\..\dist\ByteBellCode\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{group}\ByteBell Code"; Filename: "{app}\ByteBellCode.exe"
Name: "{autodesktop}\ByteBell Code"; Filename: "{app}\ByteBellCode.exe"; Tasks: desktopicon

[Registry]
Root: HKA; Subkey: "Software\Classes\*\shell\ByteBellCode"; ValueType: string; ValueName: ""; ValueData: "Edit with ByteBell Code"; Tasks: openwith; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\*\shell\ByteBellCode"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\ByteBellCode.exe"; Tasks: openwith
Root: HKA; Subkey: "Software\Classes\*\shell\ByteBellCode\command"; ValueType: string; ValueName: ""; ValueData: """{app}\ByteBellCode.exe"" ""%1"""; Tasks: openwith

[Run]
Filename: "{app}\ByteBellCode.exe"; Description: "{cm:LaunchProgram,ByteBell Code}"; Flags: nowait postinstall skipifsilent
