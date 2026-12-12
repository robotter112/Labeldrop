<#
  Vom Setup aufgerufen, wenn sich Etikettomat nicht von selbst beendet hat: beendet Etikettomat.exe und eine aus dem
  Quellordner gestartete Fassung (pythonw.exe ... Etikettomat.pyw, eingerichtet mit install.ps1; bis 0.3.1 kannte
  sie die Beenden-Marke des Setups noch nicht).
#>
$ErrorActionPreference = "SilentlyContinue"
Get-CimInstance Win32_Process | Where-Object {
    ($_.Name -eq "Etikettomat.exe") -or
    (($_.Name -in @("pythonw.exe", "python.exe")) -and ($_.CommandLine -like "*Etikettomat.pyw*"))
} | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
exit 0
