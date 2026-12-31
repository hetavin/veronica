; Inno Setup. Use make_installer.py. No administrator rights: everything is in the own folder of this Windows user
; The only name of the old program (up to 30 December 2026) in this file: its folder, sign-in entry and Start menu entry are taken over
#define Old "MindSync"
#define Folder "..\build\dist\Veronica"
[Setup]
AppId={{6E0B1B5C-2C1B-4E55-9C0B-3D9A6C1F7A10}
AppName=Veronica
AppVersion={#Version} build {#Build}
AppVerName=Veronica {#Version} build {#Build}
VersionInfoVersion={#Version}.{#Build}
PrivilegesRequired=lowest
DefaultDirName={localappdata}\Programs\Veronica
UsePreviousAppDir=no
DisableProgramGroupPage=yes
DisableDirPage=yes
DefaultGroupName=Veronica
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir=..\build\out
OutputBaseFilename=Veronica-Setup-{#Version}-build{#Build}
SetupIconFile=..\veronica.ico
WizardImageFile=flower_big.bmp
WizardSmallImageFile=flower_small.bmp
UninstallDisplayIcon={app}\Veronica.exe
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
AppMutex=VeronicaIsRunning,{#Old}IsRunning
CloseApplications=no

[Messages]
SetupAppRunningError=Veronica is running. Please quit it first: right-click its icon next to the Windows clock, then Quit. Then click OK.
UninstallAppRunningError=Veronica is running. Please quit it first: right-click its icon next to the Windows clock, then Quit. Then click OK.

[InstallDelete]
; an older version: no old parts stay
Type: filesandordirs; Name: "{app}\_internal"
Type: files; Name: "{autoprograms}\{#Old}.lnk"

[Files]
Source: "{#Folder}\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{autoprograms}\Veronica"; Filename: "{app}\Veronica.exe"

[Run]
Filename: "{app}\Veronica.exe"; Description: "Start Veronica now"; Flags: nowait postinstall skipifsilent

[Code]
{ After the new program is there: the start at sign-in goes over to the new name, also if it is switched off in Windows, and the old program folder goes. The data is moved by the program itself, see home.py }
procedure CurStepChanged(Step: TSetupStep);
var
  Item, Old, Run, Approved: String;
  State: AnsiString;
begin
  if Step <> ssPostInstall then Exit;
  Run := 'Software\Microsoft\Windows\CurrentVersion\Run';
  Approved := 'Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run';
  Old := ExpandConstant('{localappdata}\Programs\{#Old}');
  if RegQueryStringValue(HKCU, Run, '{#Old}', Item) then
    if Pos(Lowercase(Old + '\{#Old}.exe'), Lowercase(Item)) > 0 then begin
      RegWriteStringValue(HKCU, Run, 'Veronica', '"' + ExpandConstant('{app}\Veronica.exe') + '" --hidden');
      if RegQueryBinaryValue(HKCU, Approved, '{#Old}', State) then begin
        RegWriteBinaryValue(HKCU, Approved, 'Veronica', State);
        RegDeleteValue(HKCU, Approved, '{#Old}');
      end;
      RegDeleteValue(HKCU, Run, '{#Old}');
    end;
  if FileExists(Old + '\{#Old}.exe') then
    DelTree(Old, True, True, True);
end;

{ The data is only deleted after a Yes. Without an answer, and in a silent uninstall, it stays. /DELETEDATA=yes is for tests }
procedure CurUninstallStepChanged(Step: TUninstallStep);
var
  Data, Item, Copies: String;
  Found: TFindRec;
  I: Integer;
  Old: TArrayOfString;
begin
  if Step = usUninstall then begin
    { the start at sign-in, if it belongs to this program }
    if RegQueryStringValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', 'Veronica', Item) then
      if Pos(Lowercase(ExpandConstant('{app}\Veronica.exe')), Lowercase(Item)) > 0 then begin
        RegDeleteValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', 'Veronica');
        { it was on: the next installation switches it on again. Was it off, this file stays, and it stays off }
        DeleteFile(ExpandConstant('{localappdata}\Veronica\sign_in.json'));
      end;
  end;
  if Step = usPostUninstall then begin
    Data := ExpandConstant('{localappdata}\Veronica');
    { the copies from the time of the old name: home.py makes them once }
    if FindFirst(ExpandConstant('{localappdata}\Veronica_data_copy_*'), Found) then
      try
        repeat
          if Found.Attributes and FILE_ATTRIBUTE_DIRECTORY <> 0 then begin
            SetArrayLength(Old, GetArrayLength(Old) + 1);
            Old[GetArrayLength(Old) - 1] := ExpandConstant('{localappdata}\') + Found.Name;
            Copies := Copies + #13#10 + Old[GetArrayLength(Old) - 1];
          end;
        until not FindNext(Found);
      finally
        FindClose(Found);
      end;
    if DirExists(Data) or (GetArrayLength(Old) > 0) then
      if (ExpandConstant('{param:DELETEDATA|no}') = 'yes') or ((not UninstallSilent) and
         (MsgBox('Veronica is removed.' + #13#10#13#10 + 'Do you also want to delete your Veronica data: history, notes, later plans and settings, also the old copies? This is for good.' + #13#10#13#10 + Data + Copies,
                 mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES)) then begin
        DelTree(Data, True, True, True);
        for I := 0 to GetArrayLength(Old) - 1 do
          DelTree(Old[I], True, True, True);
      end;
  end;
end;
