<#
  Vom Setup aufgerufen, wenn sich Labeldrop nicht von selbst beendet hat: beendet Labeldrop.exe und eine aus dem
  Quellordner gestartete Fassung (pythonw.exe ... Labeldrop.pyw, eingerichtet mit install.ps1) - ebenso die
  Vorgaenger unter dem alten Namen (Etikettomat.exe, Etikettomat.pyw; bis 0.3.1 kannten sie die Beenden-Marke des
  Setups noch nicht).
#>
$ErrorActionPreference = "SilentlyContinue"
Get-CimInstance Win32_Process | Where-Object {
    ($_.Name -in @("Labeldrop.exe", "Etikettomat.exe")) -or
    (($_.Name -in @("pythonw.exe", "python.exe")) -and
     (($_.CommandLine -like "*Labeldrop.pyw*") -or ($_.CommandLine -like "*Etikettomat.pyw*")))
} | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
exit 0
