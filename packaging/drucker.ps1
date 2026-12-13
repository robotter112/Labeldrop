<#
  Virtueller Drucker "Versandetikett (Labeldrop)" - aufgerufen vom Setup, von Labeldrop (Einstellungen) und von
  install.ps1/uninstall.ps1:  -Einrichten | -Entfernen
  Druckauftraege landen als PDF in %LOCALAPPDATA%\Labeldrop\spool\drucker.pdf, Labeldrop uebernimmt sie.
  Bis 0.4.x hiess der Drucker "Versandetikett (Etikettomat)": -Einrichten ersetzt ihn, -Entfernen entfernt beide.
  Versucht es erst ohne Administratorrechte; klappt das nicht, fragt Windows einmal nach (UAC).
#>
param([switch]$Einrichten, [switch]$Entfernen, [switch]$Erhoeht, [string]$SpoolDatei)
$ErrorActionPreference = "Stop"
$PrinterName = "Versandetikett (Labeldrop)"
$AlterName = "Versandetikett (Etikettomat)"
# beim Aufruf mit Adminrechten kommt der Pfad des Benutzers mit (sonst waere es das Profil des Admins)
if (-not $SpoolDatei) { $SpoolDatei = Join-Path $env:LOCALAPPDATA "Labeldrop\spool\drucker.pdf" }

function Remove-EtkPrinter([string]$Name, [string]$Port) {
    $p = Get-Printer -Name $Name -ErrorAction SilentlyContinue
    if ($p) {
        if (-not $Port) { $Port = $p.PortName }
        Remove-Printer -Name $Name
    }
    # nur einen Datei-Anschluss entfernen, und nur wenn kein anderer Drucker ihn benutzt
    if ($Port -like "*.pdf" -and (Get-PrinterPort -Name $Port -ErrorAction SilentlyContinue) -and
        -not (Get-Printer | Where-Object { $_.PortName -eq $Port })) {
        Remove-PrinterPort -Name $Port
    }
}

function Add-EtkPrinter {
    New-Item -ItemType Directory -Force (Split-Path $SpoolDatei) | Out-Null
    if (-not (Get-PrinterPort -Name $SpoolDatei -ErrorAction SilentlyContinue)) { Add-PrinterPort -Name $SpoolDatei }
    if (-not (Get-Printer -Name $PrinterName -ErrorAction SilentlyContinue)) {
        Add-Printer -Name $PrinterName -DriverName "Microsoft Print To PDF" -PortName $SpoolDatei
    }
    Remove-EtkPrinter $AlterName ""          # der Drucker von Etikettomat ist damit ersetzt
}

if (-not ($Einrichten -or $Entfernen)) { Write-Error "Aufruf: drucker.ps1 -Einrichten | -Entfernen"; exit 2 }
try {
    if ($Einrichten) { Add-EtkPrinter } else { Remove-EtkPrinter $PrinterName $SpoolDatei; Remove-EtkPrinter $AlterName "" }
    exit 0
} catch {
    if ($Erhoeht) { Write-Error $_; exit 1 }
}
$mode = if ($Einrichten) { "-Einrichten" } else { "-Entfernen" }
$argList = "-NoProfile -ExecutionPolicy Bypass -File `"$($MyInvocation.MyCommand.Path)`" $mode -Erhoeht -SpoolDatei `"$SpoolDatei`""
try {
    $p = Start-Process powershell.exe -Verb RunAs -WindowStyle Hidden -Wait -PassThru -ArgumentList $argList
    exit $p.ExitCode
} catch {
    exit 1      # UAC abgelehnt
}
