; Etikettomat – Setup (Inno Setup 6). Gebaut von tools/build.py, nicht direkt:
;   ISCC.exe /DAppVersion=0.4.0 /DSourceDir=<…\Etikettomat> /DOutputDir=<…> packaging\etikettomat.iss
; Installiert pro Benutzer ohne Administratorrechte nach %LOCALAPPDATA%\Programs\Etikettomat.
; Auto-Update: Etikettomat startet das Setup mit
;   /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /SP- /AUTOUPDATE=1 /STARTARGS=<Startparameter>
; und beendet sich. Das Setup wartet darauf, installiert und startet das Programm wieder.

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
#define MutexName "Local\Etikettomat-SingleInstance"
#define RepoUrl "https://git.fastm.de/Max/etikettomat"

[Setup]
AppId={{{#AppGuid}}
AppName=Etikettomat
AppVersion={#AppVersion}
AppVerName=Etikettomat {#AppVersion}
AppPublisher=Max Berndt
AppPublisherURL={#RepoUrl}
AppSupportURL={#RepoUrl}/issues
AppUpdatesURL={#RepoUrl}/releases
AppCopyright=Copyright (C) 2026 Max Berndt – GNU AGPL 3.0
VersionInfoVersion={#AppVersion}
VersionInfoProductName=Etikettomat
VersionInfoDescription=Etikettomat Setup
DefaultDirName={autopf}\Etikettomat
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
OutputDir={#OutputDir}
OutputBaseFilename=Etikettomat-Setup-{#AppVersion}
SetupIconFile={#SourceDir}\_internal\etikettomat.ico
UninstallDisplayIcon={app}\Etikettomat.exe
UninstallDisplayName=Etikettomat
WizardStyle=modern
Compression=lzma2/max
SolidCompression=yes
CloseApplications=no
RestartApplications=no
SetupMutex=EtikettomatSetup
SetupLogging=yes
ShowLanguageDialog=no

[Languages]
Name: "de"; MessagesFile: "compiler:Languages\German.isl"

[Tasks]
Name: "desktopicon"; Description: "Symbol auf dem &Desktop (Versand-PDFs darauf ziehen)"; Check: not IsUpgrade
Name: "autostart"; Description: "Beim Anmelden im &Hintergrund starten – nimmt Downloads und Druckaufträge an (empfohlen)"; Check: not IsUpgrade
Name: "drucker"; Description: "Drucker „Versandetikett (Etikettomat)“ &einrichten – Windows fragt dafür evtl. nach Administratorrechten"; Check: not IsUpgrade

[InstallDelete]
; Erstinstallation über eine Quellordner-Einrichtung (install.ps1): deren Verknüpfungen ersetzen bzw. entfernen
Type: files; Name: "{userstartup}\Etikettomat.lnk"; Check: not IsUpgrade
Type: files; Name: "{userdesktop}\Etikettomat.lnk"; Check: not IsUpgrade

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "drucker.ps1"; DestDir: "{app}"; Flags: ignoreversion
Source: "beenden.ps1"; Flags: dontcopy

[Icons]
Name: "{autoprograms}\Etikettomat"; Filename: "{app}\Etikettomat.exe"; Comment: "Versandetiketten drucken"
Name: "{autodesktop}\Etikettomat"; Filename: "{app}\Etikettomat.exe"; Comment: "Versand-PDFs hierher ziehen oder doppelklicken"; Tasks: desktopicon
Name: "{userstartup}\Etikettomat"; Filename: "{app}\Etikettomat.exe"; Parameters: "--tray"; Comment: "Etikettomat im Hintergrund starten"; Tasks: autostart
Name: "{usersendto}\Etikettomat (Versandetikett drucken)"; Filename: "{app}\Etikettomat.exe"; Comment: "Versandetikett mit Etikettomat drucken"

[Run]
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\drucker.ps1"" -Einrichten"; Flags: runhidden waituntilterminated; Tasks: drucker; StatusMsg: "Richte den Drucker „Versandetikett (Etikettomat)“ ein …"
Filename: "{app}\Etikettomat.exe"; Description: "Etikettomat jetzt starten"; Flags: nowait postinstall skipifsilent
Filename: "{app}\Etikettomat.exe"; Parameters: "{param:STARTARGS|}"; Flags: nowait; Check: IsAutoUpdate

[UninstallRun]
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\drucker.ps1"" -Entfernen"; Flags: runhidden waituntilterminated; RunOnceId: "DruckerEntfernen"

[UninstallDelete]
Type: files; Name: "{userstartup}\Etikettomat.lnk"
Type: filesandordirs; Name: "{app}\_internal"

#include "webview2.iss"

[Code]
var
  InstallDone: Boolean;

function IsUpgrade(): Boolean;
begin
  Result := RegKeyExists(HKCU, '{#UninstKey}') or RegKeyExists(HKLM, '{#UninstKey}');
end;

function IsAutoUpdate(): Boolean;
begin
  Result := ExpandConstant('{param:AUTOUPDATE|0}') = '1';
end;

function AppRunning(): Boolean;
begin
  Result := CheckForMutexes('{#MutexName}');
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

{ Laufendes Etikettomat beenden: erst freundlich (Marke im Eingangsordner), notfalls hart. }
function StopApp(Silent: Boolean): Boolean;
var
  Dir: String;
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
    if MsgBox('Etikettomat läuft gerade und wird dafür beendet.' + #13#10 +
              'Etiketten, die noch in der Liste stehen, werden dabei verworfen.', mbConfirmation, MB_OKCANCEL) <> IDOK then
    begin
      Result := False;
      Exit;
    end;
  end;
  Dir := ExpandConstant('{localappdata}\Etikettomat\spool\eingang');
  ForceDirectories(Dir);
  SaveStringToFile(Dir + '\__beenden__', '', False);
  Stopped := WaitForAppExit(10);
  if not Stopped then
  begin
    if IsUninstaller() then
      Exec(ExpandConstant('{sys}\taskkill.exe'), '/F /IM Etikettomat.exe', '', SW_HIDE, ewWaitUntilTerminated, RC)
    else
    begin
      { beendet auch eine aus dem Quellordner gestartete Fassung (pythonw.exe ... Etikettomat.pyw) }
      ExtractTemporaryFile('beenden.ps1');
      Exec('powershell.exe', '-NoProfile -ExecutionPolicy Bypass -File "' + ExpandConstant('{tmp}\beenden.ps1') + '"',
           '', SW_HIDE, ewWaitUntilTerminated, RC);
    end;
    Stopped := WaitForAppExit(5);
  end;
  { eine nicht gelesene Marke (Fassung bis 0.3.1, haengendes Programm) entfernen – sonst beendete sich der
    naechste Start sofort wieder }
  DeleteFile(Dir + '\__beenden__');
  if Stopped then
    Exit;
  if not Silent then
    MsgBox('Etikettomat ließ sich nicht beenden. Bitte über das Symbol im Infobereich schließen ' +
           '(Rechtsklick → „Etikettomat beenden“) und es dann noch einmal versuchen.', mbError, MB_OK);
  Result := False;
end;

function InitializeSetup(): Boolean;
begin
  UseWindowsPowerShellModules();                  { vor beenden.ps1, drucker.ps1 und der WebView2-Prüfung }
  Result := True;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := '';
  if not StopApp(WizardSilent()) then
    Result := 'Etikettomat läuft noch und ließ sich nicht beenden.';
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  { vor den Dateien und damit sicher vor jedem Programmstart aus [Run] }
  if CurStep = ssInstall then
    InstallWebView2();
  if CurStep = ssPostInstall then
    InstallDone := True;
end;

{ Ein automatisches Update ist gescheitert: die bisherige Version wieder starten. }
procedure DeinitializeSetup();
var
  Dir: String;
  RC: Integer;
begin
  if IsAutoUpdate() and (not InstallDone) and (not AppRunning()) then
    if RegQueryStringValue(HKCU, '{#UninstKey}', 'InstallLocation', Dir) then
      if FileExists(AddBackslash(Dir) + 'Etikettomat.exe') then
        Exec(AddBackslash(Dir) + 'Etikettomat.exe', ExpandConstant('{param:STARTARGS|}'), Dir, SW_SHOWNORMAL, ewNoWait, RC);
end;

function InitializeUninstall(): Boolean;
begin
  UseWindowsPowerShellModules();                  { drucker.ps1 -Entfernen }
  Result := StopApp(UninstallSilent());
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  Roaming, Local: String;
begin
  if (CurUninstallStep = usPostUninstall) and (not UninstallSilent()) then
  begin
    Roaming := ExpandConstant('{userappdata}\Etikettomat');
    Local := ExpandConstant('{localappdata}\Etikettomat');
    if MsgBox('Auch Einstellungen, Archiv der gedruckten Etiketten und Protokoll löschen?' + #13#10#13#10 +
              Roaming + #13#10 + Local, mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
    begin
      DelTree(Roaming, True, True, True);
      DelTree(Local, True, True, True);
    end;
  end;
end;
