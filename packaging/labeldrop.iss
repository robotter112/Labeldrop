; Labeldrop – Setup (Inno Setup 6.6). Gebaut von tools/build.py, nicht direkt:
;   ISCC.exe /DAppVersion=0.5.0 /DSourceDir=<…\Labeldrop> /DOutputDir=<…> [/DWizardImages=… /DWizardSmallImages=…]
;            packaging\labeldrop.iss
; Installiert pro Benutzer ohne Administratorrechte, vorgeschlagen nach %LOCALAPPDATA%\Programs\Labeldrop.
; Spricht Deutsch oder Englisch, je nach Sprache von Windows.
; Auto-Update: Labeldrop startet das Setup mit
;   /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /SP- /AUTOUPDATE=1 /STARTARGS=<Startparameter>
; und beendet sich. Das Setup wartet darauf, installiert und startet das Programm wieder.
; Bis 0.4.x hieß Labeldrop Etikettomat (dieselbe AppId): Das Setup ersetzt dessen Programmordner und Verknüpfungen,
; bei einer Installation von Hand auf Wunsch auch den virtuellen Drucker. Einstellungen und Archiv zieht Labeldrop
; beim ersten Start selbst um (labeldrop/migrate.py).

#ifndef AppVersion
  #error AppVersion fehlt (/DAppVersion=…)
#endif
#ifndef SourceDir
  #error SourceDir fehlt (/DSourceDir=…)
#endif
#ifndef OutputDir
  #define OutputDir "..\dist"
#endif

#define AppGuid "6D3B0F7E-2C4A-4E7B-9A51-3F2E8C1D7A90"
#define UninstKey "Software\Microsoft\Windows\CurrentVersion\Uninstall\{" + AppGuid + "}_is1"
; Labeldrop und – bis 0.4.x – Etikettomat
#define MutexNames "Local\Labeldrop-SingleInstance,Local\Etikettomat-SingleInstance"
#define FormerName "Etikettomat"
#define LegacyPrinter "Versandetikett (Etikettomat)"
#define RepoUrl "https://git.fastm.de/Max/Labeldrop"

[Setup]
AppId={{{#AppGuid}}
AppName=Labeldrop
AppVersion={#AppVersion}
AppVerName=Labeldrop {#AppVersion}
AppPublisher=Max Berndt
AppPublisherURL={#RepoUrl}
AppSupportURL={#RepoUrl}/issues
AppUpdatesURL={#RepoUrl}/releases
AppCopyright=Copyright (C) 2026 Max Berndt – GNU AGPL 3.0
VersionInfoVersion={#AppVersion}
VersionInfoProductName=Labeldrop
VersionInfoDescription=Labeldrop Setup
; Zielordner: immer anzeigen. Etikettomat lag im Standardordner …\Programs\Etikettomat – dann nach …\Labeldrop
; umziehen; einen selbst gewählten Ordner behalten (DefaultDir).
DefaultDirName={code:DefaultDir}
UsePreviousAppDir=no
DisableDirPage=no
DirExistsWarning=no
AlwaysShowDirOnReadyPage=yes
DisableWelcomePage=no
DisableProgramGroupPage=yes
; Lizenz nur zum Lesen (AGPL, Abschnitt 9: zum Benutzen muss niemand zustimmen) – daher keine LicenseFile mit
; „Ich akzeptiere“, sondern eine Infoseite
InfoBeforeFile={#SourceDir}\LICENSE.txt
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
OutputDir={#OutputDir}
OutputBaseFilename=Labeldrop-Setup-{#AppVersion}
SetupIconFile={#SourceDir}\_internal\labeldrop.ico
UninstallDisplayIcon={app}\Labeldrop.exe
UninstallDisplayName=Labeldrop
WizardStyle=modern dynamic
#ifdef WizardImages
WizardImageFile={#WizardImages}
WizardSmallImageFile={#WizardSmallImages}
; dieselben im Dunkelmodus – sonst zeigt „modern dynamic“ dort Inno Setups eigene Bilder (Karton mit CD)
WizardImageFileDynamicDark={#WizardImages}
WizardSmallImageFileDynamicDark={#WizardSmallImages}
#endif
Compression=lzma2/max
SolidCompression=yes
CloseApplications=no
RestartApplications=no
SetupMutex=LabeldropSetup
SetupLogging=yes
ShowLanguageDialog=no
LanguageDetectionMethod=uilanguage

[Languages]
; die erste Sprache gilt, wenn Windows keine der beiden spricht
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "de"; MessagesFile: "compiler:Languages\German.isl"

[Messages]
en.WelcomeLabel2=Labeldrop prints shipping labels on your label printer: drop in the shipping PDFs from DHL, Hermes, Amazon and others – Labeldrop does the rest.%n%nThis wizard installs [name/ver] for your user account, no administrator rights needed.
de.WelcomeLabel2=Labeldrop druckt Versandetiketten auf dem Etikettendrucker: Versand-PDFs von DHL, Hermes, Amazon & Co. hineinziehen – den Rest erledigt Labeldrop.%n%nDieser Assistent installiert [name/ver] für Ihr Benutzerkonto, ohne Administratorrechte.
en.WizardInfoBefore=License
en.InfoBeforeLabel=Labeldrop is free software under the GNU Affero General Public License 3.0.
en.InfoBeforeClickLabel=For your information – there is nothing to accept to use Labeldrop. The license governs sharing and changing the program. Click Next to continue.
de.WizardInfoBefore=Lizenz
de.InfoBeforeLabel=Labeldrop ist freie Software unter der GNU Affero General Public License 3.0.
de.InfoBeforeClickLabel=Zur Information – zum Benutzen müssen Sie nichts akzeptieren. Die Lizenz (englischer Originaltext) regelt Weitergabe und Änderungen. Klicken Sie auf „Weiter“, um fortzufahren.

[CustomMessages]
en.RenamedNote=Etikettomat is now called Labeldrop. Settings, the archive of printed labels and the shortcuts are carried over.
de.RenamedNote=Etikettomat heißt jetzt Labeldrop. Einstellungen, das Archiv der gedruckten Etiketten und die Verknüpfungen werden übernommen.
en.TaskDesktop=&Desktop icon (drop shipping PDFs onto it)
de.TaskDesktop=Symbol auf dem &Desktop (Versand-PDFs darauf ziehen)
en.TaskAutostart=Start in the &background when signing in – picks up downloads and print jobs (recommended)
de.TaskAutostart=Beim Anmelden im &Hintergrund starten – nimmt Downloads und Druckaufträge an (empfohlen)
en.TaskPrinter=Set up the &printer “Versandetikett (Labeldrop)” – Windows may ask for administrator rights
de.TaskPrinter=Drucker „Versandetikett (Labeldrop)“ &einrichten – Windows fragt dafür evtl. nach Administratorrechten
en.TaskPrinterRename=&Rename the printer “Versandetikett (Etikettomat)” to “Versandetikett (Labeldrop)” – Windows may ask for administrator rights
de.TaskPrinterRename=Drucker „Versandetikett (Etikettomat)“ in „Versandetikett (Labeldrop)“ &umbenennen – Windows fragt dafür evtl. nach Administratorrechten
en.TaskUpdates=Automatically check for &updates and install them (recommended)
de.TaskUpdates=Automatisch nach &Updates suchen und sie installieren (empfohlen)
en.Recommended=(recommended)
de.Recommended=(empfohlen)
en.UpdatesPrivacy=To do so, Labeldrop asks git.fastm.de for a new version every 6 hours – only your IP address and the program version are transmitted. Updates are signed and verified before they are installed. You can change this at any time in the settings.
de.UpdatesPrivacy=Dafür fragt Labeldrop alle 6 Stunden bei git.fastm.de nach einer neuen Version – übertragen werden nur IP-Adresse und Programmversion. Updates sind signiert und werden vor der Installation geprüft. Jederzeit änderbar in den Einstellungen.
en.StatusPrinter=Setting up the printer “Versandetikett (Labeldrop)” …
de.StatusPrinter=Richte den Drucker „Versandetikett (Labeldrop)“ ein …
en.CommentStartMenu=Print shipping labels
de.CommentStartMenu=Versandetiketten drucken
en.CommentDesktop=Drop shipping PDFs here or double-click
de.CommentDesktop=Versand-PDFs hierher ziehen oder doppelklicken
en.CommentStartup=Start Labeldrop in the background
de.CommentStartup=Labeldrop im Hintergrund starten
en.CommentSendTo=Print the shipping label with Labeldrop
de.CommentSendTo=Versandetikett mit Labeldrop drucken
en.AppRunning=Labeldrop is running and will be closed for this.%nLabels still in its list will be discarded.
de.AppRunning=Labeldrop läuft gerade und wird dafür beendet.%nEtiketten, die noch in der Liste stehen, werden dabei verworfen.
en.AppNotClosed=Labeldrop could not be closed. Please quit it via its icon in the notification area (right-click → “Labeldrop beenden”) and try again.
de.AppNotClosed=Labeldrop ließ sich nicht beenden. Bitte über das Symbol im Infobereich schließen (Rechtsklick → „Labeldrop beenden“) und es dann noch einmal versuchen.
en.AppStillRunning=Labeldrop is still running and could not be closed.
de.AppStillRunning=Labeldrop läuft noch und ließ sich nicht beenden.
en.DeleteData=Also delete the settings, the archive of printed labels and the log?%n%n%1
de.DeleteData=Auch Einstellungen, Archiv der gedruckten Etiketten und Protokoll löschen?%n%n%1

[Tasks]
Name: "desktopicon"; Description: "{cm:TaskDesktop}"; Check: not IsUpgrade
Name: "autostart"; Description: "{cm:TaskAutostart}"; Check: not IsUpgrade
Name: "drucker"; Description: "{cm:TaskPrinter}"; Check: not IsUpgrade
Name: "druckerumbenennen"; Description: "{cm:TaskPrinterRename}"; Check: OfferPrinterRename
Name: "updates"; Description: "{cm:TaskUpdates}"; Check: not IsUpgrade

[InstallDelete]
; Verknüpfungen von Etikettomat und einer Quellordner-Einrichtung (install.ps1) – [Icons] legt sie neu an, so wie
; sie vorher da waren (InitializeSetup merkt sich das)
Type: files; Name: "{autodesktop}\{#FormerName}.lnk"
Type: files; Name: "{autodesktop}\Labeldrop.lnk"
Type: files; Name: "{userstartup}\{#FormerName}.lnk"
Type: files; Name: "{userstartup}\Labeldrop.lnk"
Type: files; Name: "{autoprograms}\{#FormerName}.lnk"
Type: files; Name: "{usersendto}\{#FormerName} (Versandetikett drucken).lnk"
Type: files; Name: "{usersendto}\Labeldrop (Versandetikett drucken).lnk"
; Programmdateien der Vorversion: keine veralteten Bibliotheken liegen lassen; alter Programmname in einem selbst
; gewählten Ordner, den das Setup behält
Type: filesandordirs; Name: "{app}\_internal"
Type: files; Name: "{app}\{#FormerName}.exe"

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "drucker.ps1"; DestDir: "{app}"; Flags: ignoreversion
Source: "beenden.ps1"; Flags: dontcopy

[Icons]
Name: "{autoprograms}\Labeldrop"; Filename: "{app}\Labeldrop.exe"; Comment: "{cm:CommentStartMenu}"
Name: "{autodesktop}\Labeldrop"; Filename: "{app}\Labeldrop.exe"; Comment: "{cm:CommentDesktop}"; Check: WantDesktopIcon
Name: "{userstartup}\Labeldrop"; Filename: "{app}\Labeldrop.exe"; Parameters: "--tray"; Comment: "{cm:CommentStartup}"; Check: WantAutostart
Name: "{usersendto}\Labeldrop"; Filename: "{app}\Labeldrop.exe"; Comment: "{cm:CommentSendTo}"

[Run]
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\drucker.ps1"" -Einrichten"; Flags: runhidden waituntilterminated; Tasks: drucker druckerumbenennen; StatusMsg: "{cm:StatusPrinter}"
Filename: "{app}\Labeldrop.exe"; Description: "{cm:LaunchProgram,Labeldrop}"; Flags: nowait postinstall skipifsilent
Filename: "{app}\Labeldrop.exe"; Parameters: "{param:STARTARGS|}"; Flags: nowait; Check: IsAutoUpdate

[UninstallRun]
; entfernt beide virtuellen Drucker: „Versandetikett (Labeldrop)“ und den alten von Etikettomat
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\drucker.ps1"" -Entfernen"; Flags: runhidden waituntilterminated; RunOnceId: "DruckerEntfernen"

[UninstallDelete]
; die Verknüpfung „Mit Windows starten“ legt Labeldrop auch selbst an (Einstellungen)
Type: files; Name: "{userstartup}\Labeldrop.lnk"
Type: filesandordirs; Name: "{app}\_internal"

#include "webview2.iss"

[Code]
var
  InstallDone: Boolean;
  WasInstalled: Boolean;              { Labeldrop oder Etikettomat war schon installiert (Update) }
  PrevDir: String;                    { bisheriger Programmordner ('' = keiner) }
  HadDesktop, HadStartup: Boolean;    { Verknüpfungen vor dem Update }
  PrivacyNote: TNewStaticText;

function IsUpgrade(): Boolean;
begin
  Result := WasInstalled;
end;

function IsAutoUpdate(): Boolean;
begin
  Result := ExpandConstant('{param:AUTOUPDATE|0}') = '1';
end;

function FromFormerName(): Boolean;
begin
  Result := (PrevDir <> '') and FileExists(AddBackslash(PrevDir) + '{#FormerName}.exe');
end;

function LegacyPrinterExists(): Boolean;
begin
  Result := RegKeyExists(HKLM, 'SYSTEM\CurrentControlSet\Control\Print\Printers\{#LegacyPrinter}');
end;

{ Den Drucker von Etikettomat umbenennen geht nur mit Administratorrechten – bei einem stillen Update fragt das Setup
  nicht danach, Labeldrop bietet es dann in den Einstellungen an }
function OfferPrinterRename(): Boolean;
begin
  Result := WasInstalled and (not WizardSilent()) and LegacyPrinterExists();
end;

function DefaultDir(Param: String): String;
begin
  Result := PrevDir;
  if (Result = '') or (CompareText(Result, ExpandConstant('{autopf}\{#FormerName}')) = 0) then
    Result := ExpandConstant('{autopf}\Labeldrop');
end;

{ Bei einer Erstinstallation die Wahl im Assistenten, bei einem Update so wie vorher }
function WantDesktopIcon(): Boolean;
begin
  if WasInstalled then
    Result := HadDesktop
  else
    Result := WizardIsTaskSelected('desktopicon');
end;

function WantAutostart(): Boolean;
begin
  if WasInstalled then
    Result := HadStartup
  else
    Result := WizardIsTaskSelected('autostart');
end;

function AppRunning(): Boolean;
begin
  Result := CheckForMutexes('{#MutexNames}');
end;

function WaitForAppExit(Seconds: Integer): Boolean;
var
  I: Integer;
begin
  for I := 1 to Seconds * 4 do
  begin
    if not AppRunning() then
    begin
      Result := True;
      Exit;
    end;
    Sleep(250);
  end;
  Result := not AppRunning();
end;

{ Eingangsordner, die ein laufendes Programm beobachtet: Labeldrop und – falls noch da – Etikettomat }
function InboxDir(const Name: String): String;
begin
  Result := ExpandConstant('{localappdata}\') + Name + '\spool\eingang';
end;

{ Laufendes Labeldrop (oder Etikettomat) beenden: erst freundlich (Marke im Eingangsordner), notfalls hart. }
function StopApp(Silent: Boolean): Boolean;
var
  RC: Integer;
  Stopped: Boolean;
begin
  Result := True;
  if not AppRunning() then
    Exit;
  if IsAutoUpdate() then
  begin
    { das Programm hat das Setup gestartet und beendet sich gerade selbst }
    if WaitForAppExit(60) then
      Exit;
  end
  else if not Silent then
  begin
    if MsgBox(CustomMessage('AppRunning'), mbConfirmation, MB_OKCANCEL) <> IDOK then
    begin
      Result := False;
      Exit;
    end;
  end;
  ForceDirectories(InboxDir('Labeldrop'));
  SaveStringToFile(InboxDir('Labeldrop') + '\__beenden__', '', False);
  if DirExists(InboxDir('{#FormerName}')) then
    SaveStringToFile(InboxDir('{#FormerName}') + '\__beenden__', '', False);
  Stopped := WaitForAppExit(10);
  if not Stopped then
  begin
    if IsUninstaller() then
      Exec(ExpandConstant('{sys}\taskkill.exe'), '/F /IM Labeldrop.exe /IM {#FormerName}.exe', '', SW_HIDE,
           ewWaitUntilTerminated, RC)
    else
    begin
      { beendet auch eine aus dem Quellordner gestartete Fassung (pythonw.exe ... Labeldrop.pyw) }
      ExtractTemporaryFile('beenden.ps1');
      Exec('powershell.exe', '-NoProfile -ExecutionPolicy Bypass -File "' + ExpandConstant('{tmp}\beenden.ps1') + '"',
           '', SW_HIDE, ewWaitUntilTerminated, RC);
    end;
    Stopped := WaitForAppExit(5);
  end;
  { eine nicht gelesene Marke (Fassung bis 0.3.1, hängendes Programm) entfernen – sonst beendete sich der
    nächste Start sofort wieder }
  DeleteFile(InboxDir('Labeldrop') + '\__beenden__');
  DeleteFile(InboxDir('{#FormerName}') + '\__beenden__');
  if Stopped then
    Exit;
  if not Silent then
    MsgBox(CustomMessage('AppNotClosed'), mbError, MB_OK);
  Result := False;
end;

function InitializeSetup(): Boolean;
begin
  UseWindowsPowerShellModules();                  { vor beenden.ps1, drucker.ps1 und der WebView2-Prüfung }
  WasInstalled := RegKeyExists(HKCU, '{#UninstKey}') or RegKeyExists(HKLM, '{#UninstKey}');
  if not RegQueryStringValue(HKCU, '{#UninstKey}', 'Inno Setup: App Path', PrevDir) then
    if not RegQueryStringValue(HKLM, '{#UninstKey}', 'Inno Setup: App Path', PrevDir) then
      PrevDir := '';
  PrevDir := RemoveBackslashUnlessRoot(PrevDir);
  HadDesktop := FileExists(ExpandConstant('{autodesktop}\{#FormerName}.lnk')) or
                FileExists(ExpandConstant('{autodesktop}\Labeldrop.lnk'));
  HadStartup := FileExists(ExpandConstant('{userstartup}\{#FormerName}.lnk')) or
                FileExists(ExpandConstant('{userstartup}\Labeldrop.lnk'));
  { keine Zeile mit [ beginnen lassen – das hielte der Compiler für einen Abschnitt }
  Log(Format('Update: %d, bisheriger Ordner: %s, Desktop-Symbol: %d, Autostart: %d', [Ord(WasInstalled), PrevDir,
             Ord(HadDesktop), Ord(HadStartup)]));
  Result := True;
end;

procedure InitializeWizard();
begin
  if FromFormerName() then
    WizardForm.WelcomeLabel2.Caption := WizardForm.WelcomeLabel2.Caption + #13#10#13#10 + CustomMessage('RenamedNote');
  { Datenschutzhinweis unter der Aufgabenliste – nur bei der Erstinstallation, dort steht die Update-Wahl }
  PrivacyNote := TNewStaticText.Create(WizardForm);
  PrivacyNote.Parent := WizardForm.SelectTasksPage;
  PrivacyNote.AutoSize := False;
  PrivacyNote.WordWrap := True;
  PrivacyNote.Left := WizardForm.TasksList.Left;
  PrivacyNote.Width := WizardForm.TasksList.Width;
  PrivacyNote.Height := ScaleY(52);
  PrivacyNote.Caption := CustomMessage('UpdatesPrivacy');
  PrivacyNote.Visible := not WasInstalled;
  if not WasInstalled then
  begin
    WizardForm.TasksList.Height := WizardForm.TasksList.Height - PrivacyNote.Height - ScaleY(8);
    PrivacyNote.Top := WizardForm.TasksList.Top + WizardForm.TasksList.Height + ScaleY(8);
  end;
  PrivacyNote.Anchors := [akLeft, akRight, akBottom];
  { Zusammenfassung vor der Installation: zu lange Zeilen umbrechen statt rechts abschneiden }
  WizardForm.ReadyMemo.WordWrap := True;
  WizardForm.ReadyMemo.ScrollBars := ssVertical;
end;

{ Aufgaben in der Zusammenfassung ohne die Erklärung hinter „ – “ und ohne „(empfohlen)“ – dort ist schon gewählt }
function ShortTasks(const Info, NewLine: String): String;
var
  Rest, Line: String;
  P: Integer;
begin
  Result := '';
  Rest := Info;
  while Rest <> '' do
  begin
    P := Pos(NewLine, Rest);
    if P = 0 then
      P := Length(Rest) + 1;
    Line := Copy(Rest, 1, P - 1);
    Delete(Rest, 1, P - 1 + Length(NewLine));
    P := Pos(' ' + #$2013 + ' ', Line);
    if P > 0 then
      Line := Copy(Line, 1, P - 1);
    StringChangeEx(Line, ' ' + CustomMessage('Recommended'), '', True);
    if Result <> '' then
      Result := Result + NewLine;
    Result := Result + Line;
  end;
end;

procedure AddReadyPart(var Memo: String; const Part, NewLine: String);
begin
  if Part = '' then
    Exit;
  if Memo <> '' then
    Memo := Memo + NewLine + NewLine;
  Memo := Memo + Part;
end;

function UpdateReadyMemo(Space, NewLine, MemoUserInfoInfo, MemoDirInfo, MemoTypeInfo, MemoComponentsInfo,
  MemoGroupInfo, MemoTasksInfo: String): String;
begin
  Result := '';
  AddReadyPart(Result, MemoUserInfoInfo, NewLine);
  AddReadyPart(Result, MemoDirInfo, NewLine);
  AddReadyPart(Result, MemoTypeInfo, NewLine);
  AddReadyPart(Result, MemoComponentsInfo, NewLine);
  AddReadyPart(Result, MemoGroupInfo, NewLine);
  AddReadyPart(Result, ShortTasks(MemoTasksInfo, NewLine), NewLine);
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := '';
  if not StopApp(WizardSilent()) then
    Result := CustomMessage('AppStillRunning');
end;

{ Wahl im Assistenten an Labeldrop übergeben: Es übernimmt sie beim ersten Start in seine Einstellungen
  (config.apply_installer_choice) und löscht die Datei. Nur bei der Erstinstallation – ein Update ändert nichts.
  Dazu die Sprache des Setups: Labeldrop hält sie nur fest, wenn sie nicht die von Windows ist (/LANG=). }
procedure WriteInstallerChoice();
var
  Dir, Mode: String;
begin
  if WasInstalled then
    Exit;
  if WizardIsTaskSelected('updates') then
    Mode := 'auto'
  else
    Mode := 'aus';
  Dir := ExpandConstant('{userappdata}\Labeldrop');
  ForceDirectories(Dir);
  if SaveStringToFile(Dir + '\installer.json',
                      '{"updates": "' + Mode + '", "language": "' + ActiveLanguage + '"}', False) then
    Log('Wahl für Labeldrop: Updates ' + Mode + ', Sprache ' + ActiveLanguage)
  else
    Log('installer.json nicht geschrieben');
end;

{ Programmordner der Vorversion leeren, wenn Labeldrop jetzt woanders liegt (Etikettomat → Labeldrop). Nur die
  eigenen Dateien – der Ordner selbst verschwindet nur, wenn danach nichts mehr darin liegt. }
procedure RemovePreviousProgramDir();
var
  Dir: String;
begin
  if (PrevDir = '') or (CompareText(PrevDir, RemoveBackslashUnlessRoot(ExpandConstant('{app}'))) = 0) then
    Exit;
  Dir := AddBackslash(PrevDir);
  if not (FileExists(Dir + '{#FormerName}.exe') or FileExists(Dir + 'Labeldrop.exe')) then
    Exit;
  DelTree(Dir + '_internal', True, True, True);
  DeleteFile(Dir + '{#FormerName}.exe');
  DeleteFile(Dir + 'Labeldrop.exe');
  DeleteFile(Dir + 'drucker.ps1');
  DeleteFile(Dir + 'LICENSE.txt');
  DeleteFile(Dir + 'THIRD-PARTY-NOTICES.txt');
  DeleteFile(Dir + 'unins000.exe');
  DeleteFile(Dir + 'unins000.dat');
  DeleteFile(Dir + 'unins000.msg');
  if RemoveDir(PrevDir) then
    Log('Bisherigen Programmordner entfernt: ' + PrevDir)
  else
    Log('Bisheriger Programmordner ist nicht leer und bleibt: ' + PrevDir);
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  { vor den Dateien und damit sicher vor jedem Programmstart aus [Run] }
  if CurStep = ssInstall then
    InstallWebView2();
  if CurStep = ssPostInstall then
  begin
    WriteInstallerChoice();
    RemovePreviousProgramDir();
    InstallDone := True;
  end;
end;

{ Ein automatisches Update ist gescheitert: die bisherige Version wieder starten. }
procedure DeinitializeSetup();
var
  Exe: String;
  RC: Integer;
begin
  if IsAutoUpdate() and (not InstallDone) and (not AppRunning()) and (PrevDir <> '') then
  begin
    Exe := AddBackslash(PrevDir) + 'Labeldrop.exe';
    if not FileExists(Exe) then
      Exe := AddBackslash(PrevDir) + '{#FormerName}.exe';
    if FileExists(Exe) then
      Exec(Exe, ExpandConstant('{param:STARTARGS|}'), PrevDir, SW_SHOWNORMAL, ewNoWait, RC);
  end;
end;

function InitializeUninstall(): Boolean;
begin
  UseWindowsPowerShellModules();                  { drucker.ps1 -Entfernen }
  Result := StopApp(UninstallSilent());
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  Dirs: array[0..3] of String;
  List: String;
  I: Integer;
begin
  if (CurUninstallStep = usPostUninstall) and (not UninstallSilent()) then
  begin
    { dazu Reste von Etikettomat – etwa der Spool-Ordner des alten Druckers, der eben mit entfernt wurde }
    Dirs[0] := ExpandConstant('{userappdata}\Labeldrop');
    Dirs[1] := ExpandConstant('{localappdata}\Labeldrop');
    Dirs[2] := ExpandConstant('{userappdata}\{#FormerName}');
    Dirs[3] := ExpandConstant('{localappdata}\{#FormerName}');
    List := '';
    for I := 0 to 3 do
      if DirExists(Dirs[I]) then
        List := List + Dirs[I] + #13#10;
    if List = '' then
      Exit;
    if MsgBox(FmtMessage(CustomMessage('DeleteData'), [List]), mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
      for I := 0 to 3 do
        DelTree(Dirs[I], True, True, True);
  end;
end;
