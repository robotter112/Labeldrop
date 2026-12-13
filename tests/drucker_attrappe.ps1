<#
  Attrappen-Test für packaging/drucker.ps1 (aufgerufen von tests/test_drucker.py): lädt nur die Funktionen des
  Skripts und ersetzt alle Drucker-Befehle durch Attrappen – fasst keinen echten Drucker und keinen Anschluss an.
#>
param([Parameter(Mandatory = $true)][string]$Skript)
$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [Text.Encoding]::UTF8     # Ausgabe an tests/test_drucker.py
$ast = [System.Management.Automation.Language.Parser]::ParseFile($Skript, [ref]$null, [ref]$null)
$funcs = $ast.FindAll({ param($n) $n -is [System.Management.Automation.Language.FunctionDefinitionAst] }, $false)

# alles, was echte Drucker ändern könnte und hier nicht nachgebildet ist: sofort Fehler
foreach ($cmd in "Add-Printer", "Add-PrinterPort", "Add-PrinterDriver", "Set-Printer", "Rename-Printer", "Get-PrintJob",
                 "Remove-PrintJob", "Restart-Service", "Stop-Service", "Start-Service") {
    Set-Item "function:$cmd" ([scriptblock]::Create("throw 'Attrappe: $cmd darf hier nicht laufen'"))
}
function Start-Sleep { param([int]$Milliseconds, [int]$Seconds) }      # nicht warten
$script:fehler = 0
function Pruefe($ok, $text) { if ($ok) { "ok      $text" } else { "FEHLER  $text"; $script:fehler++ } }
$Daten = Join-Path $env:TEMP "labeldrop-drucker-test-$PID"
New-Item -ItemType Directory -Force $Daten | Out-Null
$logDatei = Join-Path $Daten "drucker.log"

# $portFehler: so oft scheitert Remove-PrinterPort, $xcvFehler: so oft der Anschlussmonitor (Win32-Fehler 170, belegt)
function Setze($drucker, $ports, $haengt = 0, $portFehler = 0, $xcvFehler = 999) {
    $script:drucker = [System.Collections.ArrayList]@($drucker)
    $script:ports = [System.Collections.ArrayList]@($ports)
    $script:haengt = $haengt; $script:portFehler = $portFehler; $script:entfernt = $null
    $script:xcvFehler = $xcvFehler; $script:xcvAufrufe = 0
    $script:gestartet = @()
    if (Test-Path $logDatei) { Remove-Item $logDatei }
}
function Get-Printer { param([string]$Name, $ErrorAction)
    $liste = @($script:drucker)
    if ($script:entfernt -and $script:haengt -gt 0) { $script:haengt--; $liste += $script:entfernt }  # wird noch gelöscht
    if ($Name) { $liste | Where-Object { $_.Name -eq $Name } } else { $liste } }
function Remove-Printer { param([string]$Name)
    $p = $script:drucker | Where-Object { $_.Name -eq $Name }; $script:drucker.Remove($p); $script:entfernt = $p }
function Get-PrinterPort { param([string]$Name, $ErrorAction) $script:ports | Where-Object { $_ -eq $Name } }
function Remove-PrinterPort { param([string]$Name)
    if ($script:portFehler -gt 0) { $script:portFehler--; throw "Der Anschluss wird verwendet" }
    $script:ports.Remove($Name) }
function Start-Process { param($FilePath, $WindowStyle, $WorkingDirectory, $ArgumentList)
    $script:gestartet += [pscustomobject]@{ Datei = $FilePath; Stil = $WindowStyle; Ordner = $WorkingDirectory; Args = $ArgumentList } }

# Anschlussmonitor: Klasse gleichen Namens vorab – Remove-EtkPortXcv übersetzt den echten Helfer dann nicht
Add-Type -TypeDefinition @'
public static class EtkXcv {
    public static System.Func<string, int> Handler;
    public static int DeletePort(string port) { return Handler(port); }
}
'@
[EtkXcv]::Handler = [Func[string, int]] { param($p)
    $script:xcvAufrufe++
    if ($script:xcvFehler -gt 0) { $script:xcvFehler--; return 170 }
    $script:ports.Remove($p); return 0 }

foreach ($f in $funcs) { . ([scriptblock]::Create($f.Extent.Text)) }
if ("${function:Remove-EtkPortXcv}" -notlike "*[[]EtkXcv]::DeletePort(*") { throw "Attrappe passt nicht mehr zu drucker.ps1" }
function Log { if (Test-Path $logDatei) { (Get-Content $logDatei -Encoding UTF8) -join " / " } else { "" } }

$alt = "C:\U\AppData\Local\Etikettomat\spool\drucker.pdf"
$neu = "C:\U\AppData\Local\Labeldrop\spool\drucker.pdf"
$D = { param($n, $p, $s = "Normal") [pscustomobject]@{ Name = $n; PortName = $p; PrinterStatus = $s } }

try {
    Setze @((& $D "Versandetikett (Etikettomat)" $alt), (& $D "Versandetikett (Labeldrop)" $neu)) @($alt, $neu) 3 2
    Remove-EtkPrinter "Versandetikett (Etikettomat)" @($alt)
    Pruefe (-not ($script:ports -contains $alt)) "Anschluss weg, obwohl der Drucker noch kurz gelistet ist und das Entfernen zweimal scheitert"
    Pruefe ($script:ports -contains $neu) "Anschluss des neuen Druckers bleibt"
    Pruefe ($script:gestartet.Count -eq 0 -and (Log) -eq "") "dabei kein Hintergrundprozess und kein Protokoll"

    Setze @((& $D "Versandetikett (Labeldrop)" $neu)) @($alt, $neu)
    Remove-EtkPrinter "Versandetikett (Etikettomat)" @($alt)
    Pruefe (-not ($script:ports -contains $alt)) "Drucker fehlt schon, Anschluss trotzdem entfernt"

    Setze @((& $D "Anderer PDF-Drucker" $alt)) @($alt)
    Remove-EtkPrinter "Versandetikett (Etikettomat)" @($alt)
    Pruefe ($script:ports -contains $alt) "Anschluss bleibt, solange ein anderer Drucker ihn benutzt"

    Setze @((& $D "Versandetikett (Etikettomat)" "USB001")) @("USB001")
    Remove-EtkPrinter "Versandetikett (Etikettomat)" @()
    Pruefe ($script:ports -contains "USB001") "nur Datei-Anschlüsse (*.pdf) werden entfernt"

    # dauerhaft belegt (Windows Server 2025): kein Fehler, Hintergrundprozess, Protokoll
    Setze @((& $D "Versandetikett (Etikettomat)" $alt)) @($alt) 0 40
    $warf = $false; try { Remove-EtkPrinter "Versandetikett (Etikettomat)" @($alt) } catch { $warf = $true; "  Fehler: $_" }
    Pruefe (-not $warf) "belegter Anschluss lässt Einrichten/Entfernen nicht scheitern"
    Pruefe ((Log) -like "*nach 10 Versuchen noch da: Der Anschluss wird verwendet*; Anschlussmonitor: 170; benutzt von: keinem Drucker") "Protokoll nennt Gründe beider Wege und wer den Anschluss benutzt"
    Pruefe ($script:gestartet.Count -eq 1) "ein Hintergrundprozess gestartet ($($script:gestartet.Count))"
    $g = $script:gestartet | Select-Object -First 1
    Pruefe ($g.Datei -eq "powershell.exe" -and $g.Stil -eq "Hidden" -and $g.Ordner -eq $env:SystemRoot) "unsichtbar, Arbeitsordner %SystemRoot% (hält keinen Programmordner fest)"
    $code = [Text.Encoding]::Unicode.GetString([Convert]::FromBase64String(($g.Args -split " ")[-1]))
    $err = $null; [void][System.Management.Automation.Language.Parser]::ParseInput($code, [ref]$null, [ref]$err)
    Pruefe (-not $err -and $code -like "*function Remove-EtkPort*" -and $code -like "*$alt*") "mitgegebener Code vollständig und fehlerfrei – braucht drucker.ps1 nicht mehr"

    # den mitgegebenen Code mit den Attrappen ausführen: der Spooler gibt den Anschluss später frei …
    if (Test-Path $logDatei) { Remove-Item $logDatei }
    & ([scriptblock]::Create($code))
    Pruefe (-not ($script:ports -contains $alt)) "Hintergrund: Anschluss entfernt, sobald er frei ist"
    Pruefe ((Log) -like "*im Hintergrund entfernt*") "Hintergrund protokolliert den Erfolg"

    # … oder nie: nach 150 Versuchen (5 Minuten) aufgeben
    Setze @() @($alt) 0 999
    & ([scriptblock]::Create($code))
    Pruefe ($script:ports -contains $alt) "Hintergrund gibt auf, Anschluss bleibt"
    Pruefe ((Log) -like "*nach 150 Versuchen noch da*") "Hintergrund protokolliert das Aufgeben"

    # Windows Server 2025: Remove-PrinterPort scheitert dauerhaft, der Anschlussmonitor löscht ihn
    Setze @((& $D "Versandetikett (Etikettomat)" $alt)) @($alt) 0 999 0
    Remove-EtkPrinter "Versandetikett (Etikettomat)" @($alt)
    Pruefe (-not ($script:ports -contains $alt) -and $script:xcvAufrufe -eq 1) "Anschlussmonitor löscht, wenn Remove-PrinterPort scheitert"
    Pruefe ($script:gestartet.Count -eq 0) "dabei kein Hintergrundprozess"
    Pruefe ((Log) -like "*über den Anschlussmonitor gelöscht (Remove-PrinterPort: Der Anschluss wird verwendet*") "Protokoll vermerkt den Umweg"

    # Hintergrund nach dem Deinstallieren, und gleich wieder installiert: Der neue Drucker gleichen Namens behält ihn
    Setze @((& $D "Versandetikett (Labeldrop)" $neu)) @($neu) 0 999
    Start-EtkPortCleanup $neu "Versandetikett (Labeldrop)"
    $code2 = [Text.Encoding]::Unicode.GetString([Convert]::FromBase64String((($script:gestartet | Select-Object -Last 1).Args -split " ")[-1]))
    & ([scriptblock]::Create($code2))
    Pruefe ($script:ports -contains $neu -and $script:portFehler -eq 999 -and $script:xcvAufrufe -eq 0 -and (Log) -eq "") "Hintergrund lässt den Anschluss eines neu angelegten Druckers gleichen Namens in Ruhe"

    # … der gelöschte Drucker, der noch auf sein Ende wartet, hält den Hintergrund dagegen nicht auf
    Setze @((& $D "Versandetikett (Labeldrop)" $neu "PendingDeletion")) @($neu) 0 3
    & ([scriptblock]::Create($code2))
    Pruefe (-not ($script:ports -contains $neu) -and (Log) -like "*im Hintergrund entfernt*") "Hintergrund entfernt ihn, wenn nur der gelöschte Drucker noch wartet"

    # Protokoll wächst nicht unbegrenzt
    Set-Content -Path $logDatei -Value ("x" * 70KB) -Encoding ASCII
    Protokoll "neu"
    Pruefe ((Get-Item $logDatei).Length -lt 1KB) "drucker.log beginnt über 64 KB neu"
} finally {
    Remove-Item $Daten -Recurse -Force -ErrorAction SilentlyContinue
}
"$script:fehler Fehler"
