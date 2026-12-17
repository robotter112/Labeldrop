<#
  Virtueller Drucker "Versandetikett (Labeldrop)" - aufgerufen vom Setup, von Labeldrop (Einstellungen) und von
  install.ps1/uninstall.ps1:  -Einrichten | -Entfernen
  Druckauftraege landen als PDF in %LOCALAPPDATA%\Labeldrop\spool\drucker.pdf, Labeldrop uebernimmt sie.
  Bis 0.4.x hiess der Drucker "Versandetikett (Etikettomat)": -Einrichten ersetzt ihn, -Entfernen entfernt beide.
  Versucht es erst ohne Administratorrechte; klappt das nicht, fragt Windows einmal nach (UAC).
  Was nicht klappt, steht in %LOCALAPPDATA%\Labeldrop\drucker.log.
#>
param([switch]$Einrichten, [switch]$Entfernen, [switch]$Erhoeht, [string]$SpoolDatei)
$ErrorActionPreference = "Stop"
$PrinterName = "Versandetikett (Labeldrop)"
$AlterName = "Versandetikett (Etikettomat)"
# beim Aufruf mit Adminrechten kommt der Pfad des Benutzers mit (sonst waere es das Profil des Admins)
if (-not $SpoolDatei) { $SpoolDatei = Join-Path $env:LOCALAPPDATA "Labeldrop\spool\drucker.pdf" }
$Daten = Split-Path (Split-Path $SpoolDatei)                   # %LOCALAPPDATA%\Labeldrop
# Anschluss des alten Druckers, wie Etikettomat ihn anlegte (neben dem Datenordner von Labeldrop)
$AlterAnschluss = Join-Path (Split-Path $Daten) "Etikettomat\spool\drucker.pdf"

function Protokoll {
    param([string]$Text)
    try {
        $log = Join-Path $Daten "drucker.log"
        if ((Test-Path $log) -and (Get-Item $log).Length -gt 64KB) { Remove-Item $log }
        New-Item -ItemType Directory -Force $Daten | Out-Null
        Add-Content -Path $log -Encoding UTF8 -Value "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') $Text"
    } catch { }
}

# Anschluss direkt beim Anschlussmonitor „Local Port“ löschen – so wie „Anschluss löschen“ in den Druckereigenschaften.
# Remove-PrinterPort scheitert gleich nach dem Löschen des Druckers oft mit 0x80070709 („server or printer name is
# invalid“) – unter Windows Server 2022 und 2025, unter 2025 auch minutenlang. Über den Anschlussmonitor klappt es auch dann.
# Rückgabe: Win32-Fehlercode (0 = gelöscht) oder ein Text, wenn sich der Helfer nicht laden lässt.
function Remove-EtkPortXcv {
    param([string]$Port)
    try {
        if (-not ("EtkXcv" -as [type])) {
            Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class EtkXcv {
    [StructLayout(LayoutKind.Sequential)]
    struct Defaults { public IntPtr Datatype; public IntPtr DevMode; public int DesiredAccess; }
    [DllImport("winspool.drv", EntryPoint = "OpenPrinterW", CharSet = CharSet.Unicode, SetLastError = true)]
    static extern bool OpenPrinter(string name, out IntPtr handle, ref Defaults defaults);
    [DllImport("winspool.drv", SetLastError = true)]
    static extern bool ClosePrinter(IntPtr handle);
    [DllImport("winspool.drv", EntryPoint = "XcvDataW", CharSet = CharSet.Unicode, SetLastError = true)]
    static extern bool XcvData(IntPtr handle, string command, byte[] input, int inputSize, byte[] output,
                               int outputSize, out int needed, out int status);
    public static int DeletePort(string port) {
        Defaults d = new Defaults();
        d.DesiredAccess = 1;                                      // SERVER_ACCESS_ADMINISTER
        IntPtr h;
        if (!OpenPrinter(",XcvMonitor Local Port", out h, ref d)) return Marshal.GetLastWin32Error();
        try {
            byte[] input = System.Text.Encoding.Unicode.GetBytes(port + "\0");
            int needed, status;
            if (!XcvData(h, "DeletePort", input, input.Length, null, 0, out needed, out status))
                return Marshal.GetLastWin32Error();
            return status;
        } finally { ClosePrinter(h); }
    }
}
'@
        }
        return [EtkXcv]::DeletePort($Port)
    } catch { return $_.Exception.Message }
}

# Einen Datei-Anschluss entfernen, nur wenn kein anderer Drucker ihn benutzt. Gleich nach Remove-Printer hält der
# Spooler ihn oft noch fest: Der gelöschte Drucker steht noch in der Liste oder wartet unsichtbar, bis er wirklich weg
# ist. Im Hintergrund zählt auch ein neu angelegter Drucker gleichen Namens (deinstalliert und gleich wieder
# installiert) – nur der gelöschte, der noch auf sein Ende wartet, nicht. $true, wenn der Anschluss weg ist oder
# bleiben soll.
function Remove-EtkPort {
    param([string]$Port, [string]$Geloescht, [int]$Versuche = 10, [int]$Pause = 500, [switch]$Hintergrund)
    if ($Port -notlike "*.pdf") { return $true }
    $grund = ""
    for ($i = 1; $i -le $Versuche; $i++) {
        if (-not (Get-PrinterPort -Name $Port -ErrorAction SilentlyContinue)) { return $true }
        if (Get-Printer | Where-Object { $_.PortName -eq $Port -and ($_.Name -ne $Geloescht -or
                ($Hintergrund -and "$($_.PrinterStatus)" -ne "PendingDeletion")) }) { return $true }
        try { Remove-PrinterPort -Name $Port; return $true }
        catch { $grund = "$($_.Exception.Message.Trim()) [$($_.FullyQualifiedErrorId)]" }
        $xcv = Remove-EtkPortXcv $Port
        if ($xcv -is [int] -and $xcv -eq 0) {
            Protokoll "Anschluss $Port über den Anschlussmonitor gelöscht (Remove-PrinterPort: $grund)"
            return $true
        }
        $grund += "; Anschlussmonitor: $xcv"
        Start-Sleep -Milliseconds $Pause
    }
    $nutzer = @(Get-Printer | Where-Object { $_.PortName -eq $Port } | ForEach-Object { "$($_.Name) [$($_.PrinterStatus)]" })
    Protokoll "Anschluss $Port nach $Versuche Versuchen noch da: $grund; benutzt von: $(if ($nutzer) { $nutzer -join ', ' } else { 'keinem Drucker' })"
    return $false
}

# Belegten Anschluss im Hintergrund weiter freigeben (bis 5 Minuten), statt so lange zu warten. Ein übrig gebliebener
# Anschluss stört nicht – Einrichten und Entfernen scheitern daran nicht. Der Code geht mit (die Deinstallation löscht
# diese Datei gleich), Arbeitsordner %SystemRoot% (sonst hielte der Prozess den Programmordner fest).
function Start-EtkPortCleanup {
    param([string]$Port, [string]$Geloescht)
    $q = { param($t) "'" + $t.Replace("'", "''") + "'" }
    $code = "`$ErrorActionPreference = 'Stop'`n`$Daten = $(& $q $Daten)`n" +
            "function Protokoll {${function:Protokoll}}`nfunction Remove-EtkPortXcv {${function:Remove-EtkPortXcv}}`n" +
            "function Remove-EtkPort {${function:Remove-EtkPort}}`n" +
            "if ((Remove-EtkPort $(& $q $Port) $(& $q $Geloescht) 150 2000 -Hintergrund) -and " +
            "-not (Get-PrinterPort -Name $(& $q $Port) -ErrorAction SilentlyContinue)) { Protokoll $(& $q "Anschluss $Port im Hintergrund entfernt") }"
    $enc = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($code))
    try {
        Start-Process powershell.exe -WindowStyle Hidden -WorkingDirectory $env:SystemRoot -ArgumentList "-NoProfile -EncodedCommand $enc"
    } catch { Protokoll "Aufräumen im Hintergrund nicht gestartet: $($_.Exception.Message)" }
}

# Drucker entfernen, dann seinen Anschluss und die übrigen genannten. Die Liste hilft auch, wenn der Drucker schon fehlt –
# etwa wenn ein früherer Lauf ihn entfernt hat und nur der Anschluss übrig blieb.
function Remove-EtkPrinter {
    param([string]$Name, [string[]]$Ports)
    $p = Get-Printer -Name $Name -ErrorAction SilentlyContinue
    if ($p) {
        $Ports = @($p.PortName) + $Ports
        Remove-Printer -Name $Name
    }
    foreach ($port in @($Ports | Where-Object { $_ } | Select-Object -Unique)) {
        if (-not (Remove-EtkPort $port $Name)) { Start-EtkPortCleanup $port $Name }
    }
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
    Protokoll "$(if ($Erhoeht) { 'mit Adminrechten' } else { 'ohne Adminrechte' }): $($_.Exception.Message)"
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
