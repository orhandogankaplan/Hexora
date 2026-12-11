; Hexora installer (Inno Setup 6). build.bat compiles this after PyInstaller.
#ifndef AppVersion
  #define AppVersion "3.0.0"
#endif

[Setup]
AppId={{6338C2EE-7C82-4E4E-9B1D-110FB500D674}
AppName=Hexora
AppVersion={#AppVersion}
AppPublisher=Orhan Doğan Kaplan
AppPublisherURL=https://github.com/orhandogankaplan
DefaultDirName={localappdata}\Programs\Hexora
DefaultGroupName=Hexora
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=Hexora-Kurulum
SetupIconFile=..\build\Hexora.ico
UninstallDisplayIcon={app}\Hexora.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ShowLanguageDialog=auto
CloseApplications=yes

[Languages]
Name: "tr"; MessagesFile: "compiler:Languages\Turkish.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[CustomMessages]
tr.Desktop=Masaüstüne kısayol koy
en.Desktop=Create a desktop shortcut
tr.Autostart=Windows açılınca Hexora'yı başlat
en.Autostart=Start Hexora when Windows starts
tr.OpenNow=Hexora'yı şimdi aç
en.OpenNow=Open Hexora now

[Tasks]
Name: "desktopicon"; Description: "{cm:Desktop}"
Name: "autostart"; Description: "{cm:Autostart}"

[Files]
Source: "..\dist\Hexora\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Hexora"; Filename: "{app}\Hexora.exe"
Name: "{autodesktop}\Hexora"; Filename: "{app}\Hexora.exe"; Tasks: desktopicon

[UninstallDelete]
Type: filesandordirs; Name: "{app}"

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "Hexora"; ValueData: """{app}\Hexora.exe"" --background"; Flags: uninsdeletevalue; Tasks: autostart

[Run]
Filename: "{app}\Hexora.exe"; Description: "{cm:OpenNow}"; Flags: nowait postinstall skipifsilent
