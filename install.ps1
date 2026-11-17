<#
  Etikettomat einrichten (einmalig).
  - Python-Umgebung (.venv) mit allen Paketen
  - Verknuepfungen: Autostart, Startmenue, "Senden an"
  - virtueller Drucker "Versandetikett (Etikettomat)" (normalerweise ohne Adminrechte, sonst einmal UAC)
  Voraussetzungen: Python 3.13 (py -3.13), Brother-Treiber mit den Papierformaten (siehe README.md)
  Rueckgaengig: uninstall.ps1
#>
param([switch]$OhneDrucker, [switch]$NurDrucker, [string]$SpoolDatei)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$PrinterName = "Versandetikett (Etikettomat)"
if (-not $SpoolDatei) { $SpoolDatei = Join-Path $env:LOCALAPPDATA "Etikettomat\spool\drucker.pdf" }

function Install-VirtualPrinter([string]$Port) {
    New-Item -ItemType Directory -Force (Split-Path $Port) | Out-Null
    if (-not (Get-PrinterPort -Name $Port -ErrorAction SilentlyContinue)) {
        Add-PrinterPort -Name $Port
    }
    if (-not (Get-Printer -Name $PrinterName -ErrorAction SilentlyContinue)) {
        Add-Printer -Name $PrinterName -DriverName "Microsoft Print To PDF" -PortName $Port
    }
    Write-Host "Drucker '$PrinterName' -> $Port"
}

if ($NurDrucker) {           # zweiter Aufruf mit Adminrechten
    Install-VirtualPrinter $SpoolDatei
    exit 0
}

# 1) Python-Umgebung
$py = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) {
    Write-Host "Lege Python-Umgebung an ..."
    & py -3.13 -m venv (Join-Path $Root ".venv")
}
# exakt die getesteten Versionen (requirements.lock.txt), sonst die Mindestversionen
$req = Join-Path $Root "requirements.lock.txt"
if (-not (Test-Path $req)) { $req = Join-Path $Root "requirements.txt" }
& $py -m pip install -q --disable-pip-version-check -r $req
if ($LASTEXITCODE -ne 0) { throw "Paketinstallation fehlgeschlagen ($req)" }
$pyw = Join-Path $Root ".venv\Scripts\pythonw.exe"
$entry = Join-Path $Root "Etikettomat.pyw"

# 2) Symbol
$ico = Join-Path $Root "etikettomat.ico"
& $py -c "import sys; sys.path.insert(0, r'$Root'); from etikettomat.app import tray_icon_image; tray_icon_image().save(r'$ico', sizes=[(16,16),(32,32),(48,48),(64,64)])"

# 3) Verknuepfungen
$shell = New-Object -ComObject WScript.Shell
function New-Link([string]$Path, [string]$Desc, [string]$Extra = "") {
    $l = $shell.CreateShortcut($Path)
    $l.TargetPath = $pyw
    $l.Arguments = ("`"$entry`" " + $Extra).Trim()
    $l.WorkingDirectory = $Root
    $l.IconLocation = $ico
    $l.Description = $Desc
    $l.Save()
    Write-Host "Verknuepfung: $Path"
}
$startup = [Environment]::GetFolderPath("Startup")
$programs = [Environment]::GetFolderPath("Programs")
$sendto = [Environment]::GetFolderPath("SendTo")
$desktop = [Environment]::GetFolderPath("Desktop")
New-Link (Join-Path $startup "Etikettomat.lnk") "Etikettomat im Hintergrund starten" "--tray"
New-Link (Join-Path $desktop "Etikettomat.lnk") "Etikettomat - Versand-PDFs hierher ziehen oder doppelklicken"
New-Link (Join-Path $programs "Etikettomat.lnk") "Etikettomat - Versandetiketten drucken"
New-Link (Join-Path $sendto "Etikettomat (Versandetikett drucken).lnk") "Versandetikett mit Etikettomat drucken"

# 4) virtueller Drucker (erst ohne, notfalls mit Adminrechten)
if (-not $OhneDrucker) {
    $ok = $false
    try { Install-VirtualPrinter $SpoolDatei; $ok = $true } catch { Write-Host "Ohne Adminrechte nicht moeglich: $($_.Exception.Message)" }
    if (-not $ok) {
        Write-Host "Richte den Drucker '$PrinterName' ein (Windows fragt nach Administratorrechten) ..."
        $argList = "-NoProfile -ExecutionPolicy Bypass -File `"$($MyInvocation.MyCommand.Path)`" -NurDrucker -SpoolDatei `"$SpoolDatei`""
        $p = Start-Process powershell.exe -Verb RunAs -ArgumentList $argList -Wait -PassThru
        if ($p.ExitCode -ne 0) { Write-Warning "Drucker konnte nicht eingerichtet werden (Exit $($p.ExitCode))." }
    }
}

# 5) im Hintergrund starten (Fenster per Desktop-Symbol)
Start-Process -FilePath $pyw -ArgumentList "`"$entry`" --tray" -WorkingDirectory $Root
Write-Host "Fertig. Etikettomat laeuft (Symbol im Infobereich rechts unten)."
