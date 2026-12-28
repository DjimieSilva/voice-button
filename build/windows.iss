; Instalador para Windows (Inno Setup). Só para a pessoa que instala: não pede administrador.
; iscc /DVersion=1.0.0 build\windows.iss
[Setup]
AppId={{6E0B7C1B-52D1-4C1E-9B2A-7F5D8E0A41C3}
AppName=Voice Button
AppVersion={#Version}
AppPublisher=Jaime Silva
DefaultDirName={localappdata}\Programs\Voice Button
DisableProgramGroupPage=yes
DisableDirPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir=..\dist
OutputBaseFilename=Voice-Button-Setup
SetupIconFile=icon.ico
UninstallDisplayIcon={app}\Voice Button.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=force

[Files]
Source: "..\dist\Voice Button\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{autoprograms}\Voice Button"; Filename: "{app}\Voice Button.exe"
Name: "{autoprograms}\Voice Button Notes"; Filename: "{app}\Notes.exe"

[Registry]
; se a pessoa ligou «Always on», desinstalar tira-o
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueName: "Voice Button"; ValueType: none; Flags: uninsdeletevalue dontcreatekey

[Run]
Filename: "{app}\Voice Button.exe"; Description: "Open Voice Button"; Flags: nowait postinstall skipifsilent

[Code]
{ Atualizar com as apps abertas: fecham-se todas de uma vez, para nenhuma voltar a abrir outra a meio. }
function PrepareToInstall(var NeedsRestart: Boolean): String;
var Code: Integer;
begin
  Exec(ExpandConstant('{sys}\taskkill.exe'), '/f /im "Voice Button.exe" /im Notes.exe', '', SW_HIDE, ewWaitUntilTerminated, Code);
  Result := '';
end;

[UninstallRun]
Filename: "{sys}\taskkill.exe"; Parameters: "/f /im ""Voice Button.exe"" /im Notes.exe"; Flags: runhidden; RunOnceId: "stop"
; As notas e gravações ficam em C:\Users\<nome>\Voice Button. O instalador nunca lhes mexe.
