; TekStudio Windows installer (Inno Setup 6, free and open source).
;   iscc /DAppVersion=0.1.0 installer\TekStudio.iss
; Input: dist\TekStudio\ (PyInstaller one-folder build). Output: release\TekStudio_<ver>_x64-setup.exe
;
; In-place upgrades: the AppId below never changes, so a newer installer updates the same folder and keeps the
; same Start-menu and desktop shortcuts (same names, same target). Old program files are cleaned out of {app}
; before the new ones land, so no stale DLL from an older version stays behind. Your settings in
; %APPDATA%\TekStudio and your videos/projects are never touched, also not on uninstall.

#ifndef AppVersion
  #define AppVersion "0.1.0"
#endif

[Setup]
AppId={{6F3B2C1E-7A0D-4E8B-9C35-5E1D7A9B4F21}
AppName=TekStudio
AppVersion={#AppVersion}
AppVerName=TekStudio {#AppVersion}
AppPublisher=TekTribe
AppPublisherURL=https://overseer.ae
AppSupportURL=https://github.com/Napistu69/TekStudio/issues
AppUpdatesURL=https://github.com/Napistu69/TekStudio/releases
DefaultDirName={autopf}\TekStudio
DefaultGroupName=TekStudio
UsePreviousAppDir=yes
UsePreviousGroup=yes
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
LicenseFile=..\LICENSE
SetupIconFile=..\assets\icon.ico
UninstallDisplayIcon={app}\TekStudio.exe
OutputDir=..\release
OutputBaseFilename=TekStudio_{#AppVersion}_x64-setup
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"

[InstallDelete]
; clear the previous version's program files (not settings, not user files) so upgrades are clean
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\dist\TekStudio\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\CHANGELOG.md"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\TekStudio"; Filename: "{app}\TekStudio.exe"; WorkingDir: "{app}"
Name: "{group}\Uninstall TekStudio"; Filename: "{uninstallexe}"
Name: "{autodesktop}\TekStudio"; Filename: "{app}\TekStudio.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\TekStudio.exe"; Description: "Open TekStudio"; Flags: nowait postinstall skipifsilent
