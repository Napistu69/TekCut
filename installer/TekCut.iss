; TekCut Windows installer (Inno Setup 6, free and open source).
;   iscc /DAppVersion=0.2.1 installer\TekCut.iss
; Input: dist\TekCut\ (PyInstaller one-folder build). Output: release\TekCut-<ver>-win64-setup.exe
;
; TekCut was called TekStudio up to v0.1.0. This installer keeps TekStudio's AppId (the long number below) on
; purpose. Windows sees it as the SAME program, so:
;   - TekCut installs OVER an existing TekStudio, in the same folder it was already in (UsePreviousAppDir). A fresh
;     PC gets {autopf}\TekCut. The old folder name on an upgraded PC stays "TekStudio"; the program inside is TekCut.
;   - Add/Remove Programs shows one entry, now named TekCut.
;   - [InstallDelete] below removes the old TekStudio.exe, tekstudio-cli.exe and the old TekStudio shortcuts, so the
;     Start menu and desktop end up with TekCut only, no duplicates. Setup remembers whether you ticked the desktop
;     shortcut last time and offers it again under the same task name.
; Never change AppId again. Your settings (%APPDATA%\TekStudio, copied to %APPDATA%\TekCut on first run) and your
; videos and projects are never touched, also not on uninstall.

#ifndef AppVersion
  #define AppVersion "0.2.1"
#endif

[Setup]
AppId={{6F3B2C1E-7A0D-4E8B-9C35-5E1D7A9B4F21}
AppName=TekCut
AppVersion={#AppVersion}
AppVerName=TekCut {#AppVersion}
AppPublisher=TekTribe
AppPublisherURL=https://overseer.ae
AppSupportURL=https://github.com/Napistu69/TekCut/issues
AppUpdatesURL=https://github.com/Napistu69/TekCut/releases
DefaultDirName={autopf}\TekCut
DefaultGroupName=TekCut
UsePreviousAppDir=yes
UsePreviousGroup=no
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
LicenseFile=..\LICENSE
SetupIconFile=..\assets\icon.ico
UninstallDisplayIcon={app}\TekCut.exe
OutputDir=..\release
OutputBaseFilename=TekCut-{#AppVersion}-win64-setup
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
; the old TekStudio program files (this installer's own program files are TekCut.exe and tekcut-cli.exe)
Type: files; Name: "{app}\TekStudio.exe"
Type: files; Name: "{app}\tekstudio-cli.exe"
; the old TekStudio shortcuts, so only the TekCut ones remain. Only our own two files and, once empty, our own folder.
Type: files; Name: "{autoprograms}\TekStudio\TekStudio.lnk"
Type: files; Name: "{autoprograms}\TekStudio\Uninstall TekStudio.lnk"
Type: dirifempty; Name: "{autoprograms}\TekStudio"
Type: files; Name: "{autodesktop}\TekStudio.lnk"

[Files]
Source: "..\dist\TekCut\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\CHANGELOG.md"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\TekCut"; Filename: "{app}\TekCut.exe"; WorkingDir: "{app}"
Name: "{group}\Uninstall TekCut"; Filename: "{uninstallexe}"
Name: "{autodesktop}\TekCut"; Filename: "{app}\TekCut.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\TekCut.exe"; Description: "Open TekCut"; Flags: nowait postinstall skipifsilent
