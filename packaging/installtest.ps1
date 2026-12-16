<#
  Installationstest auf einem frischen Windows (GitHub Actions, windows-2022/-2025) – nie auf einem Arbeits-PC:
  Das Setup beendet ein laufendes Labeldrop, der Umzugstest installiert Etikettomat und verschiebt dessen Daten.

    pwsh -File packaging\installtest.ps1 -Setup dist\Labeldrop-Setup-0.5.0.exe [-AltVersion 0.4.0] [-OhneUmzug]

  A. Erstinstallation: still mit allen Aufgaben (Desktop-Symbol, Autostart, Drucker, Updates), WebView2 Runtime
     danach vorhanden, Dateien, Verknüpfungen, Deinstallations-Eintrag, Versionsnummer der EXE, Selbsttest der
     installierten EXE, Wahl „Updates“ an Labeldrop übergeben und beim Start übernommen, Update-Installation über
     sich selbst (wie das Auto-Update), stille Deinstallation ohne Reste.
  B. Umzug von Etikettomat (so hieß Labeldrop bis 0.4.x): das veröffentlichte Etikettomat-Setup -AltVersion
     installieren (0.4.1, mit dem die PCs per Auto-Update kommen, oder 0.4.0 für Nachzügler; SHA-256 fest), Daten
     anlegen und Labeldrop so darüber installieren, wie es das Auto-Update von Etikettomat tut.
     Prüft Programmordner, Verknüpfungen, Einstellungen, Archiv, Verlauf, den alten virtuellen Drucker (druckt weiter,
     bis er umbenannt ist), das Umbenennen und die Deinstallation.
#>
param([Parameter(Mandatory = $true)][string]$Setup, [string]$AltVersion = "0.4.1", [switch]$OhneUmzug)
$ErrorActionPreference = "Stop"
$fehler = New-Object System.Collections.Generic.List[string]

function Pruefe([bool]$Bedingung, [string]$Text) {
    if ($Bedingung) { Write-Host "  ok      $Text" } else { Write-Host "  FEHLER  $Text"; $fehler.Add($Text) }
}

# GitHub zeigt Protokolle nur angemeldet – Fehler zusätzlich als Annotation (Lauf-Seite, API ohne Anmeldung)
function Annotation([string]$Titel, [string[]]$Zeilen, [string]$Art = "error") {
    if ($env:GITHUB_ACTIONS -ne "true") { return }
    $esc = { param($t) $t.Replace("%", "%25").Replace("`r", "%0D").Replace("`n", "%0A") }
    $cv = Get-ItemProperty "HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion"
    $os = "$((Get-CimInstance Win32_OperatingSystem).Caption) $($cv.CurrentBuild).$($cv.UBR)$(if ($env:ImageVersion) { " (Image $env:ImageVersion)" })"
    $titel = (& $esc "$Titel – $os").Replace(":", "%3A").Replace(",", "%2C")
    Write-Host "::${Art} title=${titel}::$(& $esc (($Zeilen | Where-Object { $_ }) -join "`n"))"
}

trap {
    Annotation "Installationstest abgebrochen" @("$_", $_.InvocationInfo.PositionMessage)
    break
}

$Setup = (Resolve-Path $Setup).Path
if ((Split-Path $Setup -Leaf) -notmatch '^Labeldrop-Setup-(\d+\.\d+\.\d+)\.exe$') { throw "unerwarteter Name: $Setup" }
$version = $Matches[1]
$app = Join-Path $env:LOCALAPPDATA "Programs\Labeldrop"
$exe = Join-Path $app "Labeldrop.exe"
$uninstKey = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\{6D3B0F7E-2C4A-4E7B-9A51-3F2E8C1D7A90}_is1"
$drucker = "Versandetikett (Labeldrop)"
$neuRoaming = Join-Path $env:APPDATA "Labeldrop"
$neuLocal = Join-Path $env:LOCALAPPDATA "Labeldrop"
$installerJson = Join-Path $neuRoaming "installer.json"
$cfgNeu = Join-Path $neuRoaming "config.json"
$ordner = @{ Programme = [Environment]::GetFolderPath("Programs"); Desktop = [Environment]::GetFolderPath("Desktop")
             Autostart = [Environment]::GetFolderPath("Startup"); SendTo = [Environment]::GetFolderPath("SendTo") }
$links = @{
    "Startmenü"  = Join-Path $ordner.Programme "Labeldrop.lnk"
    "Desktop"    = Join-Path $ordner.Desktop "Labeldrop.lnk"
    "Autostart"  = Join-Path $ordner.Autostart "Labeldrop.lnk"
    "Senden an"  = Join-Path $ordner.SendTo "Labeldrop.lnk"
}
# Vorgänger für den Umzugstest: veröffentlicht, Prüfsummen aus ihren signierten update.json.
# $altVersion ist der Parameter -AltVersion (PowerShell unterscheidet bei Variablen keine Groß-/Kleinschreibung).
$altPruefsummen = @{
    "0.4.0" = "2f65472df593a0479fdc1b25d8eb65763ed4692e842baf927dbda2ea2c740df1"
    "0.4.1" = "e17064192e96d18ed16284030ba6c63644281213196afc21501677458e8cc0d5"
}
if (-not $altPruefsummen.ContainsKey($altVersion)) { throw "Für Etikettomat $altVersion ist keine Prüfsumme hinterlegt" }
$altUrl = "https://git.fastm.de/Max/Labeldrop/releases/download/v$altVersion/Etikettomat-Setup-$altVersion.exe"
$altSha256 = $altPruefsummen[$altVersion]
$altDrucker = "Versandetikett (Etikettomat)"
$altApp = Join-Path $env:LOCALAPPDATA "Programs\Etikettomat"
$altRoaming = Join-Path $env:APPDATA "Etikettomat"
$altLocal = Join-Path $env:LOCALAPPDATA "Etikettomat"
$altLinks = @{
    "Startmenü"  = Join-Path $ordner.Programme "Etikettomat.lnk"
    "Desktop"    = Join-Path $ordner.Desktop "Etikettomat.lnk"
    "Autostart"  = Join-Path $ordner.Autostart "Etikettomat.lnk"
    "Senden an"  = Join-Path $ordner.SendTo "Etikettomat (Versandetikett drucken).lnk"
}
$wv2Key = "SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
# Windows PowerShell mit seinen eigenen Modulen – aus PowerShell 7 heraus fände es sonst dessen Fassungen
$winPsModule = Join-Path $env:SystemRoot "System32\WindowsPowerShell\v1.0\Modules"

function WebView2-Version {
    foreach ($k in @("HKLM:\SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}",
                     "HKCU:\$wv2Key")) {
        $pv = (Get-ItemProperty -Path $k -Name pv -ErrorAction SilentlyContinue).pv
        if ($pv -and $pv -ne "0.0.0.0") { return $pv }
    }
    return $null
}

# Nur auf den Prozess selbst warten: Start-Process -Wait wartet auch auf alles, was er startet – nach dem Update
# startet das Setup Labeldrop neu, das liefe ewig.
function Starte([string]$Datei, [string[]]$Argumente, [int]$Sekunden = 600, [string]$Ordner = $PWD.Path) {
    $p = Start-Process -FilePath $Datei -ArgumentList $Argumente -WorkingDirectory $Ordner -PassThru
    $null = $p.Handle                                  # sonst liefert ExitCode nach dem Ende nichts
    if (-not $p.WaitForExit($Sekunden * 1000)) { $p.Kill(); throw "$Datei hängt (> $Sekunden s)" }
    return $p.ExitCode
}

function Installiere([string[]]$Argumente, [string]$Log) {
    return Starte $Setup ($Argumente + "/LOG=`"$Log`"")
}

function Warte([scriptblock]$Bedingung, [int]$Sekunden) {
    $bis = (Get-Date).AddSeconds($Sekunden)
    while (-not (& $Bedingung)) {
        if ((Get-Date) -gt $bis) { return $false }
        Start-Sleep -Milliseconds 500
    }
    return $true
}

function Labeldrop-Stoppen {
    Get-Process -Name Labeldrop -ErrorAction SilentlyContinue | Stop-Process -Force
    $null = Warte { $null -eq (Get-Process -Name Labeldrop -ErrorAction SilentlyContinue) } 20
    Start-Sleep -Seconds 1
}

function Labeldrop-Neustart {
    Labeldrop-Stoppen
    Start-Process -FilePath $exe -ArgumentList "--tray" -WorkingDirectory $app
    $null = Warte { $null -ne (Get-Process -Name Labeldrop -ErrorAction SilentlyContinue) } 20
    Start-Sleep -Seconds 8                             # Umzug und Druckerabgleich laufen gleich beim Start
}

function Lies-Json([string]$Pfad) {
    if (-not (Test-Path $Pfad)) { return $null }
    return Get-Content -Path $Pfad -Raw -Encoding UTF8 | ConvertFrom-Json
}

# wie Python es schreibt: UTF-8 ohne BOM (config.py liest ohne BOM)
function Schreibe-Json([string]$Pfad, $Objekt) {
    New-Item -ItemType Directory -Force (Split-Path $Pfad) | Out-Null
    [IO.File]::WriteAllText($Pfad, (ConvertTo-Json -InputObject $Objekt -Depth 6), (New-Object System.Text.UTF8Encoding $false))
}

function Linkziel([string]$Pfad) {
    if (-not (Test-Path $Pfad)) { return $null }
    return (New-Object -ComObject WScript.Shell).CreateShortcut($Pfad).TargetPath
}

function Windows-PowerShell([string[]]$Argumente) {
    $vorher = $env:PSModulePath
    $env:PSModulePath = $winPsModule
    try { & powershell.exe -NoProfile -ExecutionPolicy Bypass @Argumente | Out-Host; return $LASTEXITCODE }   # Ausgabe nicht zurückgeben
    finally { $env:PSModulePath = $vorher }
}

# Deinstallation, still – das Deinstallationsprogramm startet eine Kopie von sich und kehrt sofort zurück
function Deinstalliere {
    $unins = Join-Path $app "unins000.exe"
    if (Test-Path $unins) {
        $null = Starte $unins @("/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART") 300
        $null = Warte { -not (Test-Path $uninstKey) } 120
        Start-Sleep -Seconds 3
    }
    Pruefe (-not (Test-Path $uninstKey)) "Eintrag unter Apps & Features entfernt"
    Pruefe (-not (Test-Path $exe)) "Programmdateien entfernt"
    foreach ($l in $links.GetEnumerator()) { Pruefe (-not (Test-Path $l.Value)) "Verknüpfung $($l.Key) entfernt" }
    if ($mitDrucker) {
        Pruefe ($null -eq (Get-Printer -Name $drucker -ErrorAction SilentlyContinue)) "Drucker „$drucker“ entfernt"
        Pruefe ($null -eq (Get-Printer -Name $altDrucker -ErrorAction SilentlyContinue)) "Drucker „$altDrucker“ entfernt"
    }
}

Write-Host "Labeldrop $version – Installationstest auf $((Get-CimInstance Win32_OperatingSystem).Caption) $([Environment]::OSVersion.Version)"
$wv2Vorher = WebView2-Version
# Drucker: Warteschlange muss laufen, der Treiber „Microsoft Print To PDF“ da sein (auf Windows Server optional)
Set-Service -Name Spooler -StartupType Automatic -ErrorAction SilentlyContinue
Start-Service -Name Spooler -ErrorAction SilentlyContinue
$mitDrucker = $null -ne (Get-PrinterDriver -Name "Microsoft Print To PDF" -ErrorAction SilentlyContinue)
if (-not $mitDrucker) { Write-Host "::warning::Treiber „Microsoft Print To PDF“ fehlt auf diesem Windows – Druckerprüfung übersprungen" }
Write-Host "WebView2 Runtime vorher: $(if ($wv2Vorher) { $wv2Vorher } else { 'nicht installiert – das Setup muss sie einrichten' })"

# ================================================================================ A. Erstinstallation
Write-Host "`nA. Erstinstallation"
# 1. still, alle Aufgaben, Setup auf Deutsch (der Runner hat ein englisches Windows: die Sprache wird festgehalten)
$rc = Installiere @("/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/SP-", "/LANG=de", "/TASKS=desktopicon,autostart,drucker,updates") "$env:RUNNER_TEMP\install.log"
Pruefe ($rc -eq 0) "Setup beendet mit 0 (war $rc)"
Pruefe (Test-Path $exe) "Labeldrop.exe installiert ($exe)"
Pruefe (Test-Path (Join-Path $app "unins000.exe")) "Deinstallationsprogramm vorhanden"
Pruefe (Test-Path (Join-Path $app "drucker.ps1")) "drucker.ps1 vorhanden"
Pruefe (Test-Path (Join-Path $app "LICENSE.txt")) "LICENSE.txt vorhanden"
foreach ($l in $links.GetEnumerator()) { Pruefe ((Linkziel $l.Value) -eq $exe) "Verknüpfung $($l.Key) → Labeldrop.exe" }
$eintrag = Get-ItemProperty -Path $uninstKey -ErrorAction SilentlyContinue
Pruefe ($null -ne $eintrag) "Eintrag unter Apps & Features"
if ($eintrag) {
    Pruefe ($eintrag.DisplayName -eq "Labeldrop") "angezeigter Name $($eintrag.DisplayName)"
    Pruefe ($eintrag.DisplayVersion -eq $version) "angezeigte Version $($eintrag.DisplayVersion)"
    Pruefe ($eintrag.Publisher -eq "Max Berndt") "Herausgeber $($eintrag.Publisher)"
}
if (Test-Path $exe) {
    $vi = (Get-Item $exe).VersionInfo
    Pruefe ($vi.ProductVersion -like "$version*") "Produktversion der EXE $($vi.ProductVersion)"
    Pruefe ($vi.ProductName -eq "Labeldrop") "Produktname der EXE $($vi.ProductName)"
}
$wv2 = WebView2-Version
Pruefe ($null -ne $wv2) "WebView2 Runtime vorhanden ($wv2)$(if (-not $wv2Vorher) { ' – vom Setup eingerichtet' })"
if ($mitDrucker) { Pruefe ($null -ne (Get-Printer -Name $drucker -ErrorAction SilentlyContinue)) "Drucker „$drucker“ eingerichtet" }
$wahl = Lies-Json $installerJson
Pruefe ($wahl -and $wahl.updates -eq "auto") "Wahl „Updates automatisch“ für Labeldrop hinterlegt ($installerJson)"
Pruefe ($wahl -and $wahl.language -eq "de") "Sprache des Setups hinterlegt: $($wahl.language)"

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
Pruefe (Warte { $null -ne (Get-Process -Name Labeldrop -ErrorAction SilentlyContinue) } 20) "nach dem Update wieder gestartet (--tray)"
Pruefe (Warte { -not (Test-Path $installerJson) } 30) "Wahl aus dem Setup beim Start übernommen"
$c = Lies-Json $cfgNeu
Pruefe ($c -and $c.updates -eq "auto") "Einstellung Updates: $($c.updates)"
# Deutsch bleibt nur dann „automatisch“, wenn Windows selbst Deutsch spricht – sonst gilt die Wahl im Setup
$sprache = if ((Get-UICulture).TwoLetterISOLanguageName -eq "de") { "auto" } else { "de" }
Pruefe ($c -and $c.language -eq $sprache) "Einstellung Sprache: $($c.language) (erwartet $sprache, Windows $((Get-UICulture).Name))"
Labeldrop-Stoppen                                      # für die Deinstallation beenden
Pruefe (Test-Path $links["Desktop"]) "Desktop-Symbol bleibt beim Update erhalten"
Pruefe (Test-Path $links["Autostart"]) "Autostart bleibt beim Update erhalten"

# 4. Deinstallation
Deinstalliere

# ================================================================================ B. Umzug von Etikettomat
if (-not $OhneUmzug) {
    Write-Host "`nB. Umzug von Etikettomat $altVersion"
    # Daten aus Teil A entfernen (die stille Deinstallation lässt sie stehen) – sonst gäbe es schon eine config.json.
    # Vorher drucker.log zeigen: Was beim Entfernen des Druckers nicht glatt lief, steht nur dort.
    $dLog = Join-Path $neuLocal "drucker.log"
    if (Test-Path $dLog) { Annotation "drucker.log nach der Deinstallation (Teil A)" @(Get-Content $dLog -Encoding UTF8) "notice" }
    foreach ($d in @($neuRoaming, $neuLocal)) { if (Test-Path $d) { Remove-Item $d -Recurse -Force } }

    $altSetup = Join-Path $env:RUNNER_TEMP "Etikettomat-Setup-$altVersion.exe"
    Invoke-WebRequest -Uri $altUrl -OutFile $altSetup
    $hash = (Get-FileHash $altSetup -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($hash -ne $altSha256) { throw "Etikettomat-Setup-${altVersion}.exe: SHA-256 $hash, erwartet $altSha256" }
    $rc = Starte $altSetup @("/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/SP-", "/TASKS=desktopicon,autostart,drucker", "/LOG=`"$env:RUNNER_TEMP\etikettomat.log`"")
    Pruefe ($rc -eq 0) "vorher: Etikettomat $altVersion installiert (Rückgabe $rc)"
    foreach ($l in $altLinks.GetEnumerator()) { Pruefe (Test-Path $l.Value) "vorher: Verknüpfung $($l.Key) von Etikettomat" }
    $altPort = $null
    if ($mitDrucker) {
        $p = Get-Printer -Name $altDrucker -ErrorAction SilentlyContinue
        Pruefe ($null -ne $p) "vorher: Drucker „$altDrucker“"
        if ($p) { $altPort = $p.PortName; Write-Host "          Anschluss: $altPort" }
    }

    # Daten wie nach einiger Zeit mit Etikettomat – es speichert seine Einstellungen vollständig, mit allen Pfaden
    $png = Join-Path $altLocal "archiv\2026-12-01_101010_dhl_1_1.png"
    New-Item -ItemType Directory -Force (Split-Path $png) | Out-Null
    [IO.File]::WriteAllBytes($png, [byte[]](0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A))
    Schreibe-Json (Join-Path $altRoaming "config.json") ([ordered]@{
        theme = "light"; updates = "melden"; virtual_printer = $altDrucker
        spool_folder = (Join-Path $altLocal "spool"); archive_folder = (Join-Path $altLocal "archiv") })
    Schreibe-Json (Join-Path $altLocal "verlauf.json") @([ordered]@{
        id = "a1b2c3d4e5"; ts = "2026-12-01T10:10:10"; roll = "paket"; count = 1; cut = "jedes"
        titles = @("Testetikett"); pngs = @($png) })

    # Labeldrop so installieren, wie es das Auto-Update von Etikettomat tut: Setup und Protokoll im Update-Ordner,
    # Etikettomat hat sich schon beendet
    $updOrdner = Join-Path $altLocal "updates"
    New-Item -ItemType Directory -Force $updOrdner | Out-Null
    $updSetup = Join-Path $updOrdner (Split-Path $Setup -Leaf)
    Copy-Item $Setup $updSetup
    $rc = Starte $updSetup @("/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/SP-", "/AUTOUPDATE=1", "/STARTARGS=--tray",
                             "/LOG=`"$updOrdner\setup.log`"") 600 $updOrdner
    Pruefe ($rc -eq 0) "Update Etikettomat → Labeldrop beendet mit 0 (war $rc)"
    Pruefe (Test-Path $exe) "Labeldrop.exe in $app"
    Pruefe (-not (Test-Path $altApp)) "alter Programmordner entfernt ($altApp)"
    $eintrag = Get-ItemProperty -Path $uninstKey -ErrorAction SilentlyContinue
    Pruefe ($eintrag -and $eintrag.DisplayName -eq "Labeldrop") "Apps & Features: $($eintrag.DisplayName) $($eintrag.DisplayVersion)"
    Pruefe ($eintrag -and $eintrag.InstallLocation -eq "$app\") "Installationsort im Eintrag: $($eintrag.InstallLocation)"
    foreach ($l in $altLinks.GetEnumerator()) { Pruefe (-not (Test-Path $l.Value)) "alte Verknüpfung $($l.Key) entfernt" }
    foreach ($l in $links.GetEnumerator()) { Pruefe ((Linkziel $l.Value) -eq $exe) "Verknüpfung $($l.Key) → Labeldrop.exe" }

    # erster Start (vom Setup, --tray): Umzug der Daten
    Pruefe (Warte { $null -ne (Get-Process -Name Labeldrop -ErrorAction SilentlyContinue) } 30) "Labeldrop nach dem Update gestartet (--tray)"
    Pruefe (Warte { Test-Path $cfgNeu } 60) "Einstellungen umgezogen ($cfgNeu)"
    Start-Sleep -Seconds 3
    $c = Lies-Json $cfgNeu
    if ($c) {
        Pruefe ($c.theme -eq "light" -and $c.updates -eq "melden") "Einstellungen übernommen (Design $($c.theme), Updates $($c.updates))"
        Pruefe ($c.spool_folder -eq (Join-Path $neuLocal "spool")) "Pfad umgeschrieben: $($c.spool_folder)"
        Pruefe ($c.archive_folder -eq (Join-Path $neuLocal "archiv")) "Pfad umgeschrieben: $($c.archive_folder)"
        if ($altPort) { Pruefe ($c.virtual_printer -eq $altDrucker) "virtueller Drucker bleibt „$($c.virtual_printer)“, bis er umbenannt ist" }
    }
    Pruefe (-not (Test-Path $altRoaming)) "alter Einstellungsordner entfernt"
    $pngNeu = Join-Path $neuLocal "archiv\2026-12-01_101010_dhl_1_1.png"
    Pruefe (Test-Path $pngNeu) "Archiv umgezogen"
    $v = Lies-Json (Join-Path $neuLocal "verlauf.json")
    Pruefe ($v -and @($v)[0].pngs[0] -eq $pngNeu) "Verlauf zeigt aufs umgezogene Archiv"

    if ($altPort) {
        Pruefe (Test-Path (Split-Path $altPort)) "Ordner des alten Druckers bleibt ($(Split-Path $altPort))"
        # ein Druckauftrag auf den alten Drucker – Labeldrop muss ihn annehmen
        $log = Join-Path $neuLocal "labeldrop.log"
        $rcP = Windows-PowerShell @("-Command", "'Labeldrop Umzugstest' | Out-Printer -Name '$altDrucker'")
        Pruefe (Warte { (Test-Path $log) -and (Select-String -Path $log -Pattern "Druckauftrag" -SimpleMatch -Quiet) } 60) "Druckauftrag auf „$altDrucker“ angenommen (Out-Printer $rcP)"
    }

    # zweiter Start: was eben noch belegt war (das laufende Setup im Update-Ordner), zieht jetzt um
    Labeldrop-Neustart
    $rest = if (Test-Path $altLocal) { @(Get-ChildItem $altLocal -Name) } else { @() }
    if ($altPort) {
        Pruefe (($rest -join ",") -eq "spool") "vom alten Datenordner bleibt nur der Spool-Ordner des alten Druckers ($($rest -join ', '))"
    } else {
        Pruefe (-not (Test-Path $altLocal)) "alter Datenordner entfernt ($($rest -join ', '))"
    }
    foreach ($f in @((Join-Path $neuLocal "updates\setup.log"), (Join-Path $updOrdner "setup.log"))) {
        if (Test-Path $f) { Copy-Item $f (Join-Path $env:RUNNER_TEMP "umzug.log"); break }
    }

    if ($altPort) {
        # „In Versandetikett (Labeldrop) umbenennen“ aus den Einstellungen (der Runner hat Administratorrechte)
        $rcD = Windows-PowerShell @("-File", (Join-Path $app "drucker.ps1"), "-Einrichten")
        Pruefe ($rcD -eq 0) "drucker.ps1 -Einrichten (Rückgabe $rcD)"
        Pruefe ($null -ne (Get-Printer -Name $drucker -ErrorAction SilentlyContinue)) "Drucker „$drucker“ eingerichtet"
        Pruefe ($null -eq (Get-Printer -Name $altDrucker -ErrorAction SilentlyContinue)) "Drucker „$altDrucker“ ersetzt"
        # den Anschluss gibt der Spooler manchmal erst nach einer Weile frei (Server 2025: auch über 20 s) – dann
        # räumt drucker.ps1 im Hintergrund auf (bis 5 Minuten) und vermerkt es in drucker.log
        $t0 = Get-Date
        $frei = Warte { $null -eq (Get-PrinterPort -Name $altPort -ErrorAction SilentlyContinue) } 330
        $dLog = Join-Path $neuLocal "drucker.log"
        $dLogText = if (Test-Path $dLog) { (Get-Content $dLog -Encoding UTF8) -join " / " } else { "" }
        if ($dLogText) {
            Write-Host "          drucker.log: $dLogText"
            Annotation "drucker.log nach dem Umbenennen" @(Get-Content $dLog -Encoding UTF8) "notice"
        }
        $dauer = [int]((Get-Date) - $t0).TotalSeconds
        $festgehalten = $false
        if (-not $frei -and $env:GITHUB_ACTIONS -eq "true") {
            # nur auf dem Testrechner: Zustand festhalten, dann prüfen, ob ein Neustart der Warteschlange ihn löst
            $benutzt = @(Get-Printer | Where-Object { $_.PortName -eq $altPort })
            $zeilen = @("Drucker: " + ((Get-Printer | ForEach-Object { "$($_.Name) → $($_.PortName) [$($_.PrinterStatus)]" }) -join "; "),
                        "Anschluss: " + ((Get-PrinterPort -Name $altPort -ErrorAction SilentlyContinue |
                                          ForEach-Object { "$($_.Name) [$($_.PortMonitor); $($_.Description)]" }) -join "; "))
            Restart-Service Spooler -Force
            $da = Warte { $null -ne (Get-PrinterPort -Name $altPort -ErrorAction SilentlyContinue) } 10
            $geloest = -not $da
            $zeilen += "nach Neustart der Warteschlange: " + $(if (-not $da) { "Anschluss weg" } else {
                try { Remove-PrinterPort -Name $altPort; $geloest = $true; "Remove-PrinterPort klappt" }
                catch { "Remove-PrinterPort: $($_.Exception.Message.Trim()) [$($_.FullyQualifiedErrorId)]" } })
            # Windows hielt ihn nur fest, wenn drucker.ps1 es versucht hat (drucker.log), kein Drucker ihn benutzt und er
            # nach dem Neustart der Warteschlange geht – so unter Server 2025 nach einem Druckauftrag auf diesen
            # Anschluss, oft länger als 5 Minuten. Kein Fehler von Labeldrop: ein übriger Anschluss stört nicht, und
            # drucker.ps1 nimmt ihn beim nächsten Einrichten mit.
            $versucht = @(if (Test-Path $dLog) { Get-Content $dLog -Encoding UTF8 | Where-Object {
                $_.Contains("Anschluss $altPort nach ") -and $_.Contains(" Versuchen noch da: ") -and
                $_.Contains("benutzt von: keinem Drucker") } }).Count -gt 0
            $festgehalten = $geloest -and $benutzt.Count -eq 0 -and $versucht
            $zeilen += "Einordnung: " + $(if ($festgehalten) { "Windows hielt den Anschluss fest – Warnung, kein Fehler" } else {
                "Fehler (versucht laut drucker.log: $versucht; benutzt von: $($benutzt.Count) Drucker; nach Neustart entfernt: $geloest)" })
            $zeilen | ForEach-Object { Write-Host "          $_" }
            Annotation "Anschluss des alten Druckers" $zeilen "warning"
        }
        if ($festgehalten) {
            Write-Host "  Warnung Anschluss des alten Druckers erst nach Neustart der Warteschlange entfernt ($dauer s gewartet)"
        } else {
            Pruefe $frei "Anschluss des alten Druckers entfernt (nach $dauer s)$(if (-not $frei -and $dLogText) { " – drucker.log: $dLogText" })"
        }
        Labeldrop-Neustart
        $c = Lies-Json $cfgNeu
        Pruefe ($c -and $c.virtual_printer -eq $drucker) "Labeldrop nimmt jetzt „$($c.virtual_printer)“"
        $rest = if (Test-Path $altLocal) { @(Get-ChildItem $altLocal -Name -Recurse) } else { @() }
        Pruefe (-not (Test-Path $altLocal)) "alter Datenordner entfernt ($($rest -join ', '))"
    }

    Labeldrop-Stoppen
    Deinstalliere
}

$auffaellig = New-Object System.Collections.Generic.List[string]
foreach ($log in "install.log", "update.log", "umzug.log") {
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
