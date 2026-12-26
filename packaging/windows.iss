; iscc /DVersion=1.1.0 packaging\windows.iss  (after PyInstaller)
[Setup]
AppId={{7E0C6E0B-5B0E-4C57-9B1D-6B7C1D2F64A1}
AppName=White Knight
AppVersion={#Version}
AppPublisher=petarjef
AppPublisherURL=https://github.com/petarjef/white-knight
DefaultDirName={autopf}\White Knight
DisableProgramGroupPage=yes
DisableDirPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
SetupIconFile=..\web\assets\icon.ico
UninstallDisplayIcon={app}\White Knight.exe
WizardStyle=modern
Compression=lzma2
SolidCompression=yes
OutputDir=..\dist
OutputBaseFilename=White-Knight-Windows

[Tasks]
Name: desktopicon; Description: "Put an icon on the desktop"

[InstallDelete]
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\dist\White Knight\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{autoprograms}\White Knight"; Filename: "{app}\White Knight.exe"
Name: "{autodesktop}\White Knight"; Filename: "{app}\White Knight.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\White Knight.exe"; Description: "Open White Knight"; Flags: nowait postinstall skipifsilent
