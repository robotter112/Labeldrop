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
# Anschluss des alten Druckers, wie Etikettomat ihn anlegte (neben dem Datenordner von Labeldrop)
$AlterAnschluss = Join-Path (Split-Path (Split-Path (Split-Path $SpoolDatei))) "Etikettomat\spool\drucker.pdf"

# Nur einen Datei-Anschluss entfernen, und nur wenn kein anderer Drucker ihn benutzt. Gleich nach Remove-Printer hält
# der Spooler ihn manchmal noch kurz fest, der gelöschte Drucker steht dann noch in der Liste (Windows Server 2025).
function Remove-EtkPort([string]$Port, [string]$Geloescht) {
    if ($Port -notlike "*.pdf") { return }
    for ($i = 1; $i -le 20; $i++) {
        if (-not (Get-PrinterPort -Name $Port -ErrorAction SilentlyContinue)) { return }
        if (Get-Printer | Where-Object { $_.PortName -eq $Port -and $_.Name -ne $Geloescht }) { return }
        try { Remove-PrinterPort -Name $Port; return } catch { if ($i -eq 20) { throw } }
        Start-Sleep -Milliseconds 500
    }
}

# Drucker entfernen, dann seinen Anschluss und die übrigen genannten. Die Liste hilft auch, wenn der Drucker schon fehlt –
# etwa im zweiten, erhöhten Durchlauf, nachdem im ersten nur der Anschluss gescheitert ist.
function Remove-EtkPrinter([string]$Name, [string[]]$Ports) {
    $p = Get-Printer -Name $Name -ErrorAction SilentlyContinue
    if ($p) {
        $Ports = @($p.PortName) + $Ports
        Remove-Printer -Name $Name
    }
    foreach ($port in @($Ports | Where-Object { $_ } | Select-Object -Unique)) { Remove-EtkPort $port $Name }
}

function Add-EtkPrinter {
    New-Item -ItemType Directory -Force (Split-Path $SpoolDatei) | Out-Null
    if (-not (Get-PrinterPort -Name $SpoolDatei -ErrorAction SilentlyContinue)) { Add-PrinterPort -Name $SpoolDatei }
    if (-not (Get-Printer -Name $PrinterName -ErrorAction SilentlyContinue)) {
        Add-Printer -Name $PrinterName -DriverName "Microsoft Print To PDF" -PortName $SpoolDatei
    }
    Remove-EtkPrinter $AlterName @($AlterAnschluss)     # der Drucker von Etikettomat ist damit ersetzt
}

if (-not ($Einrichten -or $Entfernen)) { Write-Error "Aufruf: drucker.ps1 -Einrichten | -Entfernen"; exit 2 }
try {
    if ($Einrichten) { Add-EtkPrinter } else {
        Remove-EtkPrinter $PrinterName @($SpoolDatei)
        Remove-EtkPrinter $AlterName @($AlterAnschluss)
    }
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
