<#
  Etikettomat entfernen: Verknuepfungen und virtuellen Drucker loeschen.
  Programmordner, Einstellungen (%APPDATA%\Etikettomat) und Archiv (%LOCALAPPDATA%\Etikettomat) bleiben.
#>
param([switch]$NurDrucker, [string]$SpoolDatei)
$PrinterName = "Versandetikett (Etikettomat)"
if (-not $SpoolDatei) { $SpoolDatei = Join-Path $env:LOCALAPPDATA "Etikettomat\spool\drucker.pdf" }

if ($NurDrucker) {
    Remove-Printer -Name $PrinterName -ErrorAction SilentlyContinue
    Remove-PrinterPort -Name $SpoolDatei -ErrorAction SilentlyContinue
    exit 0
}

Get-CimInstance Win32_Process -Filter "Name='pythonw.exe'" |
    Where-Object { $_.CommandLine -like "*Etikettomat.pyw*" } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force }

foreach ($p in @(
        (Join-Path ([Environment]::GetFolderPath("Startup")) "Etikettomat.lnk"),
        (Join-Path ([Environment]::GetFolderPath("Programs")) "Etikettomat.lnk"),
        (Join-Path ([Environment]::GetFolderPath("Desktop")) "Etikettomat.lnk"),
        (Join-Path ([Environment]::GetFolderPath("SendTo")) "Etikettomat (Versandetikett drucken).lnk"))) {
    if (Test-Path $p) { Remove-Item $p; Write-Host "entfernt: $p" }
}
if (Get-Printer -Name $PrinterName -ErrorAction SilentlyContinue) {
    $argList = "-NoProfile -ExecutionPolicy Bypass -File `"$($MyInvocation.MyCommand.Path)`" -NurDrucker -SpoolDatei `"$SpoolDatei`""
    Start-Process powershell.exe -Verb RunAs -ArgumentList $argList -Wait
    Write-Host "Drucker '$PrinterName' entfernt."
}
