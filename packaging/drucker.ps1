<#
  Virtueller Drucker "Versandetikett (Etikettomat)" - wird vom Setup aufgerufen:  -Einrichten | -Entfernen
  Druckauftraege landen als PDF in %LOCALAPPDATA%\Etikettomat\spool\drucker.pdf, Etikettomat uebernimmt sie.
  Versucht es erst ohne Administratorrechte; klappt das nicht, fragt Windows einmal nach (UAC).
#>
param([switch]$Einrichten, [switch]$Entfernen, [switch]$Erhoeht, [string]$SpoolDatei)
$ErrorActionPreference = "Stop"
$PrinterName = "Versandetikett (Etikettomat)"
# beim Aufruf mit Adminrechten kommt der Pfad des Benutzers mit (sonst waere es das Profil des Admins)
if (-not $SpoolDatei) { $SpoolDatei = Join-Path $env:LOCALAPPDATA "Etikettomat\spool\drucker.pdf" }

function Add-EtkPrinter {
    New-Item -ItemType Directory -Force (Split-Path $SpoolDatei) | Out-Null
    if (-not (Get-PrinterPort -Name $SpoolDatei -ErrorAction SilentlyContinue)) { Add-PrinterPort -Name $SpoolDatei }
    if (-not (Get-Printer -Name $PrinterName -ErrorAction SilentlyContinue)) {
        Add-Printer -Name $PrinterName -DriverName "Microsoft Print To PDF" -PortName $SpoolDatei
    }
}

function Remove-EtkPrinter {
    if (Get-Printer -Name $PrinterName -ErrorAction SilentlyContinue) { Remove-Printer -Name $PrinterName }
    if (Get-PrinterPort -Name $SpoolDatei -ErrorAction SilentlyContinue) { Remove-PrinterPort -Name $SpoolDatei }
}

if (-not ($Einrichten -or $Entfernen)) { Write-Error "Aufruf: drucker.ps1 -Einrichten | -Entfernen"; exit 2 }
try {
    if ($Einrichten) { Add-EtkPrinter } else { Remove-EtkPrinter }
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
