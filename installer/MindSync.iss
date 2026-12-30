; Inno Setup. Use make_installer.py. No administrator rights: everything is in the own folder of this Windows user
#define Folder "..\build\dist\MindSync"
[Setup]
AppId={{6E0B1B5C-2C1B-4E55-9C0B-3D9A6C1F7A10}
AppName=Veronica
AppVersion={#Version} build {#Build}
AppVerName=Veronica {#Version} build {#Build}
VersionInfoVersion={#Version}.{#Build}
PrivilegesRequired=lowest
DefaultDirName={localappdata}\Programs\MindSync
DisableProgramGroupPage=yes
DisableDirPage=yes
DefaultGroupName=Veronica
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir=..\build\out
OutputBaseFilename=Veronica-Setup-{#Version}-build{#Build}
SetupIconFile=..\veronica.ico
UninstallDisplayIcon={app}\MindSync.exe
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
AppMutex=MindSyncIsRunning
CloseApplications=no

[Messages]
SetupAppRunningError=Veronica is running. Please quit it first: right-click its icon next to the Windows clock (the blue flower, in the old MindSync a green clock), then Quit. Then click OK.
UninstallAppRunningError=Veronica is running. Please quit it first: right-click its icon next to the Windows clock (the blue flower, in the old MindSync a green clock), then Quit. Then click OK.

[InstallDelete]
; an older version: no old parts stay
Type: filesandordirs; Name: "{app}\_internal"
; the old program was called MindSync: its entry in the Start menu goes. Folder, data and sign-in keep the old name inside, so nothing has to be moved
Type: files; Name: "{autoprograms}\MindSync.lnk"

[Files]
Source: "{#Folder}\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{autoprograms}\Veronica"; Filename: "{app}\MindSync.exe"

[Run]
Filename: "{app}\MindSync.exe"; Description: "Start Veronica now"; Flags: nowait postinstall skipifsilent

[Code]
{ The data is only deleted after a Yes. Without an answer, and in a silent uninstall, it stays. /DELETEDATA=yes is for tests }
procedure CurUninstallStepChanged(Step: TUninstallStep);
var
  Data, Item: String;
begin
  if Step = usUninstall then begin
    { the start at sign-in, if it belongs to this program }
    if RegQueryStringValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', 'MindSync', Item) then
      if Pos(Lowercase(ExpandConstant('{app}\MindSync.exe')), Lowercase(Item)) > 0 then
        RegDeleteValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', 'MindSync');
  end;
  if Step = usPostUninstall then begin
    Data := ExpandConstant('{localappdata}\MindSync');
    if DirExists(Data) then
      if (ExpandConstant('{param:DELETEDATA|no}') = 'yes') or ((not UninstallSilent) and
         (MsgBox('Veronica is removed.' + #13#10#13#10 + 'Do you also want to delete your Veronica data: history, notes, later plans and settings? This is for good.' + #13#10#13#10 + Data,
                 mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES)) then
        DelTree(Data, True, True, True);
  end;
end;
