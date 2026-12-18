; Instalator programu SnapStart (Inno Setup 6). Budowany przez zbuduj.ps1.
#define Wersja "1.0.0"

[Setup]
AppId={{6E0B6C1B-3C0E-4B6B-9B53-7C0D5A2F4E11}
AppName=SnapStart
AppVersion={#Wersja}
AppVerName=SnapStart {#Wersja}
VersionInfoVersion={#Wersja}
DefaultDirName={autopf}\SnapStart
DefaultGroupName=SnapStart
DisableProgramGroupPage=yes
DisableDirPage=auto
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
CloseApplications=no
OutputDir=..\package
OutputBaseFilename=SnapStart-Setup
SetupIconFile=..\ui\icon.ico
UninstallDisplayIcon={app}\SnapStart.exe
UninstallDisplayName=SnapStart
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "pl"; MessagesFile: "compiler:Languages\Polish.isl"

[Tasks]
Name: "pulpit"; Description: "Utwórz skrót na pulpicie"

[InstallDelete]
; Aktualizacja nie może zostawić plików z poprzedniej wersji.
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\build\dist\SnapStart\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs

[Icons]
Name: "{autoprograms}\SnapStart"; Filename: "{app}\SnapStart.exe"
Name: "{autodesktop}\SnapStart"; Filename: "{app}\SnapStart.exe"; Tasks: pulpit

[Registry]
; Wpis tworzy sam program, gdy ktoś włączy autostart; odinstalowanie go usuwa.
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: none; ValueName: "SnapStart"; Flags: dontcreatekey uninsdeletevalue

[Run]
Filename: "{app}\SnapStart.exe"; Description: "Uruchom SnapStart"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{app}\SnapStart.exe"; Parameters: "--quit"; RunOnceId: "zamknij"

[Code]
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Kod: Integer;
begin
  { Przy aktualizacji zamyka działającą wersję, także schowaną w zasobniku. }
  if FileExists(ExpandConstant('{app}\SnapStart.exe')) then
    Exec(ExpandConstant('{app}\SnapStart.exe'), '--quit', '', SW_HIDE, ewWaitUntilTerminated, Kod);
  Result := '';
end;

procedure CurUninstallStepChanged(Krok: TUninstallStep);
begin
  if (Krok = usPostUninstall) and not UninstallSilent and DirExists(ExpandConstant('{userappdata}\SnapStart')) then
    if MsgBox('Usunąć też Twoje tryby i ustawienia?', mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
      DelTree(ExpandConstant('{userappdata}\SnapStart'), True, True, True);
end;
