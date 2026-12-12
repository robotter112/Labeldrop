; Microsoft Edge WebView2 Runtime – die Oberfläche von Etikettomat läuft darin (pywebview).
; In Windows 11 enthalten, unter Windows 10 meist per Windows Update installiert. Fehlt sie (z. B. Windows 10 LTSC,
; abgeschottete PCs), lädt das Setup den offiziellen Installer von Microsoft, prüft dessen Microsoft-Signatur und
; installiert die Runtime für diesen Benutzer (ohne Administratorrechte). Klappt das nicht, startet Etikettomat mit
; der einfachen Oberfläche. Eingebunden von etikettomat.iss (vor dessen [Code]); geprüft von tests/test_webview2.py.

#define WebView2Key "Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
#define WebView2Url "https://go.microsoft.com/fwlink/p/?LinkId=2124703"
#define WebView2Info "https://developer.microsoft.com/microsoft-edge/webview2/"

[Code]
{ Version der Runtime laut Registry ('' = nicht installiert); Prüfung wie von Microsoft beschrieben:
  per Maschine unter WOW6432Node (32-Bit-Ansicht), per Benutzer unter HKCU. }
function WebView2Version(): String;
begin
  if not RegQueryStringValue(HKLM32, 'SOFTWARE\{#WebView2Key}', 'pv', Result) then
    Result := '';
  if (Result = '') or (Result = '0.0.0.0') then
    if not RegQueryStringValue(HKCU, 'Software\{#WebView2Key}', 'pv', Result) then
      Result := '';
  if Result = '0.0.0.0' then
    Result := '';
end;

function WebView2Installed(): Boolean;
begin
  Result := WebView2Version() <> '';
end;

{ Nur ausführen, was gültig von Microsoft signiert ist (Authenticode, geprüft von Windows selbst). }
function SignedByMicrosoft(FileName: String): Boolean;
var
  RC: Integer;
begin
  StringChangeEx(FileName, '''', '''''', True);      { Apostroph im Pfad (Benutzername) für PowerShell verdoppeln }
  Result := Exec('powershell.exe', '-NoProfile -NonInteractive -ExecutionPolicy Bypass -Command "' +
    '$s = Get-AuthenticodeSignature -LiteralPath ''' + FileName + '''; ' +
    'if ($s.Status -eq ''Valid'' -and $s.SignerCertificate.Subject -like ''*O=Microsoft Corporation*'') ' +
    '{ exit 0 } else { exit 1 }"', '', SW_HIDE, ewWaitUntilTerminated, RC) and (RC = 0);
end;

procedure SetStatus(const Text: String);
begin
  WizardForm.StatusLabel.Caption := Text;
  WizardForm.StatusLabel.Repaint;
end;

procedure InstallWebView2();
var
  Setup: String;
  RC: Integer;
begin
  if WebView2Installed() then
  begin
    Log('WebView2 Runtime vorhanden: ' + WebView2Version());
    Exit;
  end;
  Log('WebView2 Runtime fehlt - lade den Installer von Microsoft');
  Setup := ExpandConstant('{tmp}\MicrosoftEdgeWebview2Setup.exe');
  SetStatus('Lade Microsoft Edge WebView2 Runtime …');
  try
    DownloadTemporaryFile('{#WebView2Url}', 'MicrosoftEdgeWebview2Setup.exe', '', nil);
  except
    Log('WebView2: Download fehlgeschlagen: ' + GetExceptionMessage());
  end;
  if FileExists(Setup) then
  begin
    if SignedByMicrosoft(Setup) then
    begin
      SetStatus('Installiere Microsoft Edge WebView2 Runtime …');
      if Exec(Setup, '/silent /install', '', SW_HIDE, ewWaitUntilTerminated, RC) then
        Log(Format('WebView2-Installer beendet mit Code %d', [RC]))
      else
        Log('WebView2-Installer ließ sich nicht starten');
    end
    else
      Log('WebView2: geladene Datei ist nicht gültig von Microsoft signiert - nicht ausgeführt');
    DeleteFile(Setup);
  end;
  if WebView2Installed() then
    Log('WebView2 Runtime installiert: ' + WebView2Version())
  else
    { keine Zeile mit # beginnen lassen – das hielte der Präprozessor für eine Anweisung }
    SuppressibleMsgBox('Die Microsoft Edge WebView2 Runtime ließ sich nicht installieren (keine Internetverbindung?).' + #13#10#13#10 +
      'Etikettomat startet dann mit der einfachen Oberfläche. Die Runtime gibt es kostenlos bei ' +
      'Microsoft: {#WebView2Info}', mbInformation, MB_OK, IDOK);
end;
