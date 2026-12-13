<#
  Labeldrop einrichten (einmalig).
  - Python-Umgebung (.venv) mit allen Paketen
  - Verknuepfungen: Autostart, Startmenue, "Senden an"
  - virtueller Drucker "Versandetikett (Labeldrop)" (normalerweise ohne Adminrechte, sonst einmal UAC)
  Voraussetzungen: Python 3.13 (py -3.13), Brother-Treiber mit den Papierformaten (siehe README.md)
  Rueckgaengig: uninstall.ps1
#>
param([switch]$OhneDrucker)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path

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
$entry = Join-Path $Root "Labeldrop.pyw"

# 2) Symbol
$ico = Join-Path $Root "labeldrop.ico"
& $py -c "import sys; sys.path.insert(0, r'$Root'); from labeldrop.app import tray_icon_image; tray_icon_image().save(r'$ico', sizes=[(16,16),(32,32),(48,48),(64,64)])"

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
# bis 0.4.x hiess Labeldrop Etikettomat: dessen Verknuepfungen ersetzen
foreach ($alt in @((Join-Path $startup "Etikettomat.lnk"), (Join-Path $desktop "Etikettomat.lnk"),
                   (Join-Path $programs "Etikettomat.lnk"), (Join-Path $sendto "Etikettomat (Versandetikett drucken).lnk"))) {
    if (Test-Path $alt) { Remove-Item $alt; Write-Host "alte Verknuepfung entfernt: $alt" }
}
New-Link (Join-Path $startup "Labeldrop.lnk") "Labeldrop im Hintergrund starten" "--tray"
New-Link (Join-Path $desktop "Labeldrop.lnk") "Labeldrop - Versand-PDFs hierher ziehen oder doppelklicken"
New-Link (Join-Path $programs "Labeldrop.lnk") "Labeldrop - Versandetiketten drucken"
New-Link (Join-Path $sendto "Labeldrop (Versandetikett drucken).lnk") "Versandetikett mit Labeldrop drucken"

# 4) virtueller Drucker "Versandetikett (Labeldrop)" (erst ohne, notfalls mit Adminrechten; ersetzt den alten von
#    Etikettomat). Windows PowerShell mit den eigenen Modulen – aus PowerShell 7 heraus fände es sonst dessen Fassungen.
if (-not $OhneDrucker) {
    $modulePath = $env:PSModulePath
    $env:PSModulePath = Join-Path $env:SystemRoot "System32\WindowsPowerShell\v1.0\Modules"
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $Root "packaging\drucker.ps1") -Einrichten
    $rc = $LASTEXITCODE
    $env:PSModulePath = $modulePath
    if ($rc -ne 0) { Write-Warning "Drucker konnte nicht eingerichtet werden (Exit $rc)." }
    else { Write-Host "Drucker 'Versandetikett (Labeldrop)' eingerichtet" }
}

# 5) im Hintergrund starten (Fenster per Desktop-Symbol)
Start-Process -FilePath $pyw -ArgumentList "`"$entry`" --tray" -WorkingDirectory $Root
Write-Host "Fertig. Labeldrop laeuft (Symbol im Infobereich rechts unten)."
