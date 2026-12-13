<#
  Installationstest auf einem frischen Windows (GitHub Actions, windows-2022/-2025) – nie auf einem Arbeits-PC:
  Das Setup beendet ein laufendes Etikettomat.

    pwsh -File packaging\installtest.ps1 -Setup dist\Etikettomat-Setup-0.4.1.exe

  Prüft: stille Installation mit allen Aufgaben (Desktop-Symbol, Autostart, Drucker), WebView2 Runtime danach
  vorhanden, Dateien, Verknüpfungen, Deinstallations-Eintrag, Versionsnummer der EXE, Selbsttest der installierten
  EXE, Update-Installation über sich selbst (wie das Auto-Update), stille Deinstallation ohne Reste.
#>
param([Parameter(Mandatory = $true)][string]$Setup)
$ErrorActionPreference = "Stop"
$fehler = New-Object System.Collections.Generic.List[string]

function Pruefe([bool]$Bedingung, [string]$Text) {
    if ($Bedingung) { Write-Host "  ok      $Text" } else { Write-Host "  FEHLER  $Text"; $fehler.Add($Text) }
}

# GitHub zeigt Protokolle nur angemeldet – Fehler zusätzlich als Annotation (Lauf-Seite, API ohne Anmeldung)
function Annotation([string]$Titel, [string[]]$Zeilen) {
    if ($env:GITHUB_ACTIONS -ne "true") { return }
    $esc = { param($t) $t.Replace("%", "%25").Replace("`r", "%0D").Replace("`n", "%0A") }
    $titel = (& $esc "$Titel – $((Get-CimInstance Win32_OperatingSystem).Caption)").Replace(":", "%3A").Replace(",", "%2C")
    Write-Host "::error title=${titel}::$(& $esc (($Zeilen | Where-Object { $_ }) -join "`n"))"
}

trap {
    Annotation "Installationstest abgebrochen" @("$_", $_.InvocationInfo.PositionMessage)
    break
}

$Setup = (Resolve-Path $Setup).Path
if ((Split-Path $Setup -Leaf) -notmatch '^Etikettomat-Setup-(\d+\.\d+\.\d+)\.exe$') { throw "unerwarteter Name: $Setup" }
$version = $Matches[1]
$app = Join-Path $env:LOCALAPPDATA "Programs\Etikettomat"
$exe = Join-Path $app "Etikettomat.exe"
$uninstKey = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\{6D3B0F7E-2C4A-4E7B-9A51-3F2E8C1D7A90}_is1"
$drucker = "Versandetikett (Etikettomat)"
$programme = [Environment]::GetFolderPath("Programs")
$links = @{
    "Startmenü"  = Join-Path $programme "Etikettomat.lnk"
    "Desktop"    = Join-Path ([Environment]::GetFolderPath("Desktop")) "Etikettomat.lnk"
    "Autostart"  = Join-Path ([Environment]::GetFolderPath("Startup")) "Etikettomat.lnk"
    "Senden an"  = Join-Path ([Environment]::GetFolderPath("SendTo")) "Etikettomat (Versandetikett drucken).lnk"
}
$wv2Key = "SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"

function WebView2-Version {
    foreach ($k in @("HKLM:\SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}",
                     "HKCU:\$wv2Key")) {
        $pv = (Get-ItemProperty -Path $k -Name pv -ErrorAction SilentlyContinue).pv
        if ($pv -and $pv -ne "0.0.0.0") { return $pv }
    }
    return $null
}

# Nur auf den Prozess selbst warten: Start-Process -Wait wartet auch auf alles, was er startet – nach dem Update
# startet das Setup Etikettomat neu, das liefe ewig.
function Starte([string]$Datei, [string[]]$Argumente, [int]$Sekunden = 600) {
    $p = Start-Process -FilePath $Datei -ArgumentList $Argumente -PassThru
    $null = $p.Handle                                  # sonst liefert ExitCode nach dem Ende nichts
    if (-not $p.WaitForExit($Sekunden * 1000)) { $p.Kill(); throw "$Datei hängt (> $Sekunden s)" }
    return $p.ExitCode
}

function Installiere([string[]]$Argumente, [string]$Log) {
    return Starte $Setup ($Argumente + "/LOG=`"$Log`"")
}

Write-Host "Etikettomat $version – Installationstest auf $((Get-CimInstance Win32_OperatingSystem).Caption) $([Environment]::OSVersion.Version)"
$wv2Vorher = WebView2-Version
# Drucker: Warteschlange muss laufen, der Treiber „Microsoft Print To PDF“ da sein (auf Windows Server optional)
Set-Service -Name Spooler -StartupType Automatic -ErrorAction SilentlyContinue
Start-Service -Name Spooler -ErrorAction SilentlyContinue
$mitDrucker = $null -ne (Get-PrinterDriver -Name "Microsoft Print To PDF" -ErrorAction SilentlyContinue)
if (-not $mitDrucker) { Write-Host "::warning::Treiber „Microsoft Print To PDF“ fehlt auf diesem Windows – Druckerprüfung übersprungen" }
Write-Host "WebView2 Runtime vorher: $(if ($wv2Vorher) { $wv2Vorher } else { 'nicht installiert – das Setup muss sie einrichten' })"

# 1. Erstinstallation, still, alle Aufgaben
$rc = Installiere @("/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/SP-", "/TASKS=desktopicon,autostart,drucker") "$env:RUNNER_TEMP\install.log"
Pruefe ($rc -eq 0) "Setup beendet mit 0 (war $rc)"
Pruefe (Test-Path $exe) "Etikettomat.exe installiert ($exe)"
Pruefe (Test-Path (Join-Path $app "unins000.exe")) "Deinstallationsprogramm vorhanden"
Pruefe (Test-Path (Join-Path $app "drucker.ps1")) "drucker.ps1 vorhanden"
foreach ($l in $links.GetEnumerator()) { Pruefe (Test-Path $l.Value) "Verknüpfung $($l.Key)" }
$eintrag = Get-ItemProperty -Path $uninstKey -ErrorAction SilentlyContinue
Pruefe ($null -ne $eintrag) "Eintrag unter Apps & Features"
if ($eintrag) {
    Pruefe ($eintrag.DisplayVersion -eq $version) "angezeigte Version $($eintrag.DisplayVersion)"
    Pruefe ($eintrag.Publisher -eq "Max Berndt") "Herausgeber $($eintrag.Publisher)"
}
if (Test-Path $exe) {
    $vi = (Get-Item $exe).VersionInfo
    Pruefe ($vi.ProductVersion -like "$version*") "Produktversion der EXE $($vi.ProductVersion)"
    Pruefe ($vi.ProductName -eq "Etikettomat") "Produktname der EXE $($vi.ProductName)"
}
$wv2 = WebView2-Version
Pruefe ($null -ne $wv2) "WebView2 Runtime vorhanden ($wv2)$(if (-not $wv2Vorher) { ' – vom Setup eingerichtet' })"
if ($mitDrucker) { Pruefe ($null -ne (Get-Printer -Name $drucker -ErrorAction SilentlyContinue)) "Drucker „$drucker“ eingerichtet" }

# 2. Selbsttest der installierten EXE (dieselbe Prüfung wie beim Build, jetzt am Installationsort)
if (Test-Path $exe) {
    $out = Join-Path $env:RUNNER_TEMP "selbsttest-installiert.txt"
    $rc = Starte $exe @("--selbsttest", "`"$out`"") 300
    if (Test-Path $out) { Get-Content $out | ForEach-Object { Write-Host "    | $_" } }
    Pruefe ($rc -eq 0) "Selbsttest der installierten EXE (Rückgabe $rc)"
}

# 3. Noch einmal darüber installieren, wie es das Auto-Update tut
$rc = Installiere @("/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/SP-", "/AUTOUPDATE=1", "/STARTARGS=--tray") "$env:RUNNER_TEMP\update.log"
Pruefe ($rc -eq 0) "Update-Installation beendet mit 0 (war $rc)"
Start-Sleep -Seconds 3
Pruefe ($null -ne (Get-Process -Name Etikettomat -ErrorAction SilentlyContinue)) "nach dem Update wieder gestartet (--tray)"
Get-Process -Name Etikettomat -ErrorAction SilentlyContinue | Stop-Process -Force   # für die Deinstallation beenden
Pruefe (Test-Path $links["Desktop"]) "Desktop-Symbol bleibt beim Update erhalten"
Pruefe (Test-Path $links["Autostart"]) "Autostart bleibt beim Update erhalten"

# 4. Deinstallation, still – das Deinstallationsprogramm startet eine Kopie von sich und kehrt sofort zurück
$unins = Join-Path $app "unins000.exe"
if (Test-Path $unins) {
    $null = Starte $unins @("/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART") 300
    $bis = (Get-Date).AddSeconds(120)
    while ((Test-Path $uninstKey) -and (Get-Date) -lt $bis) { Start-Sleep -Seconds 2 }
    Start-Sleep -Seconds 3
}
Pruefe (-not (Test-Path $uninstKey)) "Eintrag unter Apps & Features entfernt"
Pruefe (-not (Test-Path $exe)) "Programmdateien entfernt"
foreach ($l in $links.GetEnumerator()) { Pruefe (-not (Test-Path $l.Value)) "Verknüpfung $($l.Key) entfernt" }
if ($mitDrucker) { Pruefe ($null -eq (Get-Printer -Name $drucker -ErrorAction SilentlyContinue)) "Drucker entfernt" }

$auffaellig = New-Object System.Collections.Generic.List[string]
foreach ($log in "install.log", "update.log") {
    $f = Join-Path $env:RUNNER_TEMP $log
    if (Test-Path $f) {
        $hits = Select-String -Path $f -Pattern "error|fehler|failed" -SimpleMatch:$false | Where-Object { $_.Line -notmatch "ErrorCode: 0|Fehler: 0|filename: " }    # Dateinamen wie bgerror.tcl
        if ($hits) {
            Write-Host "Auffällige Zeilen in ${log}:"
            $hits | Select-Object -First 20 | ForEach-Object { Write-Host "    | $($_.Line)"; $auffaellig.Add("$log | $($_.Line)") }
        }
    }
}

if ($fehler.Count) {
    Write-Host "`n$($fehler.Count) Prüfung(en) fehlgeschlagen:"; $fehler | ForEach-Object { Write-Host "  - $_" }
    Annotation "Installationstest: $($fehler.Count) Prüfung(en) fehlgeschlagen" (@($fehler) + @($auffaellig | Select-Object -First 15))
    exit 1
}
Write-Host "`nALLE PRUEFUNGEN OK"
