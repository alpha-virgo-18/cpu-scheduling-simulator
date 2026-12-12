; Inno Setup script: turns the PyInstaller folder into one Setup.exe.
; Built by packaging\build.py (which passes the version and the folder paths).
; Per-user install (no administrator rights): %LOCALAPPDATA%\Programs\CPU Scheduling Simulator.
; The user's data (%LOCALAPPDATA%\CPU Scheduling Simulator) is kept when uninstalling.

#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif
#ifndef SourceDir
  #define SourceDir "..\build\dist\CPU Scheduling Simulator"
#endif
#ifndef OutputDir
  #define OutputDir "..\exports\installer"
#endif

#define AppName "CPU Scheduling Simulator"
#define AppExe "CPU Scheduling Simulator.exe"
; Same taskbar identity as the running app (gui/window_chrome.py), so pinned icons match.
#define AppUserModelID "CPUSchedulingSimulator.Desktop"

[Setup]
AppId={{6C6A619C-DB7F-4E37-B1FD-A520E5B9E725}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=Huzaifa Ali
AppComments=Educational CPU scheduling simulator. It does not control the Windows scheduler.
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir={#OutputDir}
OutputBaseFilename=CPU_Scheduling_Simulator_Setup_{#AppVersion}
SetupIconFile=..\assets\app.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"; AppUserModelID: "{#AppUserModelID}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon; AppUserModelID: "{#AppUserModelID}"

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent
