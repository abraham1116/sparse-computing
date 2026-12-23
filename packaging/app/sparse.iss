; Inno Setup script for the Windows installer. Built by .github/workflows/app.yml:  iscc /DVersion=0.36.0 packaging\app\sparse.iss
; The result is dist-installer\SparseComputing-<version>-Windows-x64-Setup.exe. It installs for the current user only (no administrator
; prompt), adds a Start-menu entry, optionally a desktop icon, and offers to open the app at the end. It is not signed.
#ifndef Version
  #define Version "0.0.0"
#endif

[Setup]
AppName=Sparse Computing
AppVersion={#Version}
AppPublisher=Sparse Computing
AppPublisherURL=https://github.com/abraham1116/sparse-computing
DefaultDirName={autopf}\Sparse Computing
DefaultGroupName=Sparse Computing
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\..\dist-installer
OutputBaseFilename=SparseComputing-{#Version}-Windows-x64-Setup
SetupIconFile=icon.ico
UninstallDisplayIcon={app}\sparse.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
DisableProgramGroupPage=yes

[Tasks]
Name: "desktopicon"; Description: "Create a desktop icon"; GroupDescription: "Shortcuts:"; Flags: unchecked

[Files]
Source: "..\..\dist\sparse\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{group}\Sparse Computing"; Filename: "{app}\sparse.exe"; WorkingDir: "{app}"
Name: "{autodesktop}\Sparse Computing"; Filename: "{app}\sparse.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\sparse.exe"; Description: "Open Sparse Computing now"; Flags: postinstall nowait skipifsilent
