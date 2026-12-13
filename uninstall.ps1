<#
  Labeldrop entfernen (Einrichtung aus dem Quellordner, install.ps1): Verknuepfungen und virtuellen Drucker loeschen,
  auch die unter dem alten Namen Etikettomat. Programmordner, Einstellungen (%APPDATA%\Labeldrop) und Archiv
  (%LOCALAPPDATA%\Labeldrop) bleiben.
#>
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path

Get-CimInstance Win32_Process -Filter "Name='pythonw.exe'" |
    Where-Object { ($_.CommandLine -like "*Labeldrop.pyw*") -or ($_.CommandLine -like "*Etikettomat.pyw*") } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force }

$ordner = @{ Startup = [Environment]::GetFolderPath("Startup"); Programs = [Environment]::GetFolderPath("Programs")
             Desktop = [Environment]::GetFolderPath("Desktop"); SendTo = [Environment]::GetFolderPath("SendTo") }
foreach ($name in @("Labeldrop", "Etikettomat")) {
    foreach ($p in @((Join-Path $ordner.Startup "$name.lnk"), (Join-Path $ordner.Programs "$name.lnk"),
                     (Join-Path $ordner.Desktop "$name.lnk"), (Join-Path $ordner.SendTo "$name (Versandetikett drucken).lnk"))) {
        if (Test-Path $p) { Remove-Item $p; Write-Host "entfernt: $p" }
    }
}

# Windows PowerShell mit den eigenen Modulen (aus PowerShell 7 heraus fände es sonst dessen Fassungen)
$env:PSModulePath = Join-Path $env:SystemRoot "System32\WindowsPowerShell\v1.0\Modules"
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $Root "packaging\drucker.ps1") -Entfernen
if ($LASTEXITCODE -eq 0) { Write-Host "Drucker entfernt." } else { Write-Warning "Drucker nicht entfernt (Exit $LASTEXITCODE)." }
