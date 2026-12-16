<#
  Setup-Assistent durchklicken und fotografieren – nur auf dem GitHub-Runner (Job „setupbilder“ in
  .github/workflows/build.yml), nie auf einem Arbeitsplatz: Labeldrop wird dabei wirklich installiert, gestartet und
  wieder deinstalliert.

  Zwei Durchläufe, beide als Neuinstallation: Deutsch bei hellem Windows, Englisch bei dunklem. Je Seite ein Bild,
  dazu das Programmfenster beim ersten Start. Die Bilder sind nur zum Ansehen – die Release-Probe auf git.fastm.de
  bringt sie mit (docs/RELEASE.md, „Probe“).

    setupbilder.ps1 -Setup <Labeldrop-Setup-X.Y.Z.exe> -Ziel <Ordner für die PNG-Dateien>
#>
param([Parameter(Mandatory = $true)][string]$Setup, [Parameter(Mandatory = $true)][string]$Ziel)
$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Drawing
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
using System.Text;

public static class Fenster {
    delegate bool EnumProc(IntPtr h, IntPtr l);
    [DllImport("user32.dll")] static extern bool EnumWindows(EnumProc f, IntPtr l);
    [DllImport("user32.dll")] static extern bool EnumChildWindows(IntPtr h, EnumProc f, IntPtr l);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetClassName(IntPtr h, StringBuilder s, int n);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)]
    static extern IntPtr SendMessageTimeout(IntPtr h, uint msg, IntPtr w, StringBuilder l, uint flags, uint ms, out IntPtr r);
    [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
    [DllImport("user32.dll")] static extern bool IsWindowEnabled(IntPtr h);
    [DllImport("user32.dll")] static extern IntPtr GetParent(IntPtr h);
    [DllImport("user32.dll")] static extern int GetDlgCtrlID(IntPtr h);
    [DllImport("user32.dll")] static extern bool PostMessage(IntPtr h, uint msg, IntPtr w, IntPtr l);
    [DllImport("user32.dll")] static extern bool SetForegroundWindow(IntPtr h);
    [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr h, out RECT r);
    [DllImport("user32.dll")] static extern bool PrintWindow(IntPtr h, IntPtr hdc, uint flags);
    [DllImport("user32.dll")] static extern int GetSystemMetrics(int i);
    [DllImport("user32.dll")] static extern bool SetWindowPos(IntPtr h, IntPtr after, int x, int y, int cx, int cy, uint flags);
    [DllImport("user32.dll")] static extern bool IsIconic(IntPtr h);
    [DllImport("user32.dll")] static extern bool ShowWindow(IntPtr h, int cmd);
    [DllImport("dwmapi.dll")] static extern int DwmGetWindowAttribute(IntPtr h, int attr, out RECT r, int size);
    [DllImport("dwmapi.dll", EntryPoint = "DwmGetWindowAttribute")] static extern int DwmGetInt(IntPtr h, int attr, out int v, int size);
    [DllImport("user32.dll")] static extern IntPtr MonitorFromWindow(IntPtr h, uint flags);
    [DllImport("user32.dll")] static extern bool GetMonitorInfo(IntPtr m, ref MONITORINFO mi);
    [StructLayout(LayoutKind.Sequential)] struct RECT { public int Left, Top, Right, Bottom; }
    [StructLayout(LayoutKind.Sequential)] struct MONITORINFO { public int cbSize; public RECT Monitor, Work; public uint Flags; }

    // Text eines Fensters auch aus einem anderen Prozess (WM_GETTEXT; GetWindowText liefert dort nur Titel)
    static string Text(IntPtr h) {
        var s = new StringBuilder(1024);
        IntPtr r;
        SendMessageTimeout(h, 0x000D, (IntPtr)s.Capacity, s, 0x0002, 2000, out r);
        return s.ToString();
    }

    // sichtbares Hauptfenster dieser Klasse – ein eben erst angelegtes, noch verstecktes zählt nicht
    public static IntPtr Find(string cls) {
        IntPtr found = IntPtr.Zero;
        EnumWindows(delegate (IntPtr h, IntPtr l) {
            var c = new StringBuilder(256);
            GetClassName(h, c, 256);
            if (c.ToString() == cls && IsWindowVisible(h)) { found = h; return false; }
            return true;
        }, IntPtr.Zero);
        return found;
    }

    // sichtbares Hauptfenster mit genau diesem Titel
    public static IntPtr Top(string title) {
        IntPtr found = IntPtr.Zero;
        EnumWindows(delegate (IntPtr h, IntPtr l) {
            if (IsWindowVisible(h) && Text(h) == title) { found = h; return false; }
            return true;
        }, IntPtr.Zero);
        return found;
    }

    // Beschriftung ohne Tastenkürzel und Pfeile: „&Weiter >“ und „&Weiter“ (Inno Setup 6.6, moderner Stil) sind gleich
    static string Plain(string t) { return t.Replace("&", "").Replace(">", "").Replace("<", "").Trim(); }

    // sichtbarer, bedienbarer Knopf mit einer der Beschriftungen
    public static IntPtr Button(IntPtr top, string[] captions) {
        IntPtr found = IntPtr.Zero;
        EnumChildWindows(top, delegate (IntPtr h, IntPtr l) {
            var cls = new StringBuilder(256);
            GetClassName(h, cls, 256);
            if (!IsWindowVisible(h) || !IsWindowEnabled(h) ||
                cls.ToString().IndexOf("Button", StringComparison.OrdinalIgnoreCase) < 0) return true;
            string t = Plain(Text(h));
            foreach (string c in captions) { if (t == Plain(c)) { found = h; return false; } }
            return true;
        }, IntPtr.Zero);
        return found;
    }

    // klicken ohne Maus und Fokus: WM_COMMAND/BN_CLICKED an das Elternfenster (wie ein Klick auf den Knopf)
    public static bool Click(IntPtr top, string[] captions) {
        IntPtr b = Button(top, captions);
        if (b == IntPtr.Zero) return false;
        return PostMessage(GetParent(b), 0x0111, (IntPtr)(GetDlgCtrlID(b) & 0xFFFF), b);
    }

    // alle sichtbaren Texte – ändern sie sich, ist die nächste Seite da
    public static string Texts(IntPtr top) {
        var all = new StringBuilder();
        EnumChildWindows(top, delegate (IntPtr h, IntPtr l) {
            if (IsWindowVisible(h)) { string t = Text(h); all.Append(t.Length > 200 ? t.Substring(0, 200) : t).Append('|'); }
            return true;
        }, IntPtr.Zero);
        return all.ToString();
    }

    // sichtbarer Rahmen (ohne den unsichtbaren Rand zum Ziehen): x, y, Breite, Höhe; dazu das ganze Fensterrechteck
    public static int[] Frame(IntPtr h) {
        RECT r, w;
        GetWindowRect(h, out w);
        if (DwmGetWindowAttribute(h, 9, out r, Marshal.SizeOf(typeof(RECT))) != 0) r = w;
        return new int[] { r.Left, r.Top, r.Right - r.Left, r.Bottom - r.Top, w.Left, w.Top, w.Right - w.Left, w.Bottom - w.Top };
    }

    // Arbeitsbereich (ohne Taskleiste) des Bildschirms mit dem Fenster: links, oben, rechts, unten
    public static int[] Work(IntPtr h) {
        var mi = new MONITORINFO();
        mi.cbSize = Marshal.SizeOf(typeof(MONITORINFO));
        if (!GetMonitorInfo(MonitorFromWindow(h, 2), ref mi)) return null;    // MONITOR_DEFAULTTONEAREST
        return new int[] { mi.Work.Left, mi.Work.Top, mi.Work.Right, mi.Work.Bottom };
    }

    // Steuerelemente zur Fehlersuche: Klasse, sichtbar/bedienbar, Text
    public static string Dump(IntPtr top) {
        var all = new StringBuilder();
        EnumChildWindows(top, delegate (IntPtr h, IntPtr l) {
            var cls = new StringBuilder(256);
            GetClassName(h, cls, 256);
            string t = Text(h);
            all.Append(cls).Append(IsWindowVisible(h) ? "" : "(unsichtbar)").Append(IsWindowEnabled(h) ? "" : "(aus)")
               .Append('=').Append(t.Length > 40 ? t.Substring(0, 40) : t).Append("; ");
            return true;
        }, IntPtr.Zero);
        return all.ToString();
    }

    // minimiertes Fenster wiederherstellen (SW_RESTORE)
    public static void Restore(IntPtr h) { if (IsIconic(h)) ShowWindow(h, 9); }

    // Zustand für Fehlermeldungen: sichtbar, minimiert, von DWM verborgen (DWMWA_CLOAKED)
    public static string State(IntPtr h) {
        int cloaked;
        if (DwmGetInt(h, 14, out cloaked, 4) != 0) cloaked = -1;
        return "sichtbar=" + IsWindowVisible(h) + ", minimiert=" + IsIconic(h) + ", verborgen=" + cloaked;
    }

    public static void Move(IntPtr h, int x, int y) { SetWindowPos(h, IntPtr.Zero, x, y, 0, 0, 0x0015); }   // NOSIZE|NOZORDER|NOACTIVATE

    public static int[] Screen() { return new int[] { 0, 0, GetSystemMetrics(0), GetSystemMetrics(1) }; }
    public static void Front(IntPtr h) { SetForegroundWindow(h); }
    public static bool Print(IntPtr h, IntPtr hdc) { return PrintWindow(h, hdc, 2); }    // PW_RENDERFULLCONTENT
}
'@

$Setup = (Resolve-Path $Setup).Path
New-Item -ItemType Directory -Force $Ziel | Out-Null
$app = Join-Path $env:LOCALAPPDATA "Programs\Labeldrop"
$uninstKey = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\{6D3B0F7E-2C4A-4E7B-9A51-3F2E8C1D7A90}_is1"
$personalize = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
$knoepfe = @{
    de = @{ Weiter = [string[]]@("Weiter"); Installieren = [string[]]@("Installieren"); Fertig = [string[]]@("Fertigstellen") }
    en = @{ Weiter = [string[]]@("Next"); Installieren = [string[]]@("Install"); Fertig = [string[]]@("Finish") }
}
$seiten = @("1-willkommen", "2-lizenz", "3-zielordner", "4-aufgaben", "4b-weitere", "4c-weitere")
$fehler = 0

function Warte([scriptblock]$Bedingung, [int]$Sekunden, [string]$Was) {
    $bis = (Get-Date).AddSeconds($Sekunden)
    while ($true) {
        $ergebnis = & $Bedingung
        if ($ergebnis) { return $ergebnis }
        if ((Get-Date) -gt $bis) { throw "nach $Sekunden s nicht da: $Was" }
        Start-Sleep -Milliseconds 300
    }
}

# Rahmen eines Fensters mit Fläche – ein eben erst erscheinendes oder minimiertes Fenster hat noch keine
function Rahmen([IntPtr]$Hwnd, [string]$Name) {
    for ($i = 0; $i -lt 20; $i++) {
        [Fenster]::Restore($Hwnd)
        $f = [Fenster]::Frame($Hwnd)
        if ($f[2] -gt 0 -and $f[3] -gt 0 -and $f[6] -gt 0 -and $f[7] -gt 0) { return , $f }
        Start-Sleep -Milliseconds 500
    }
    throw "Fenster für $Name ohne Fläche (Rahmen $($f -join ','); $([Fenster]::State($Hwnd)))"
}

# Bildschirmausschnitt: x, y, Breite, Höhe – $null, wenn es keinen sichtbaren Bildschirm gibt
function Ausschnitt([int[]]$F) {
    if ($F[2] -le 0 -or $F[3] -le 0) { return $null }
    $bmp = New-Object System.Drawing.Bitmap $F[2], $F[3]
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    try { $g.CopyFromScreen($F[0], $F[1], 0, 0, $bmp.Size); return $bmp }
    catch { $bmp.Dispose(); return $null }
    finally { $g.Dispose() }
}

# Schwarz oder sonst einfarbig: Der Bildschirm zeigt das Fenster nicht (gesperrt, außerhalb, verdeckt)
function Einfarbig($Bmp) {
    $erste = $Bmp.GetPixel(0, 0).ToArgb()
    for ($i = 1; $i -le 40; $i++) {
        $x = [int](($Bmp.Width - 1) * (($i * 37) % 41) / 40)
        $y = [int](($Bmp.Height - 1) * (($i * 53) % 41) / 40)
        if ($Bmp.GetPixel($x, $y).ToArgb() -ne $erste) { return $false }
    }
    return $true
}

# das Fenster sich selbst zeichnen lassen und auf den sichtbaren Rahmen zuschneiden
function Selbstgezeichnet([IntPtr]$Hwnd, [int[]]$F) {
    $ganz = New-Object System.Drawing.Bitmap $F[6], $F[7]
    $g = [System.Drawing.Graphics]::FromImage($ganz)
    $hdc = $g.GetHdc()
    try { $null = [Fenster]::Print($Hwnd, $hdc) } finally { $g.ReleaseHdc($hdc); $g.Dispose() }
    $rahmen = New-Object System.Drawing.Rectangle ($F[0] - $F[4]), ($F[1] - $F[5]), $F[2], $F[3]
    $bmp = $ganz.Clone($rahmen, $ganz.PixelFormat)
    $ganz.Dispose()
    return $bmp
}

function Foto([IntPtr]$Hwnd, [string]$Name) {
    $datei = Join-Path $Ziel "$Name.png"
    if ($Hwnd -eq [IntPtr]::Zero) { $bmp = Ausschnitt ([Fenster]::Screen()) } else {
        [Fenster]::Front($Hwnd)
        Start-Sleep -Milliseconds 800                      # neu zeichnen lassen
        $f = Rahmen $Hwnd $Name
        $bmp = Ausschnitt $f
        if (-not $bmp -or (Einfarbig $bmp)) {
            if ($bmp) { $bmp.Dispose() }
            $bmp = Selbstgezeichnet $Hwnd $f
            $Name += "-selbst"                             # nicht vom Bildschirm, sondern vom Fenster gezeichnet
            $datei = Join-Path $Ziel "$Name.png"
        }
    }
    if (-not $bmp) { throw "kein Bildschirm für $Name" }
    $bmp.Save($datei, [System.Drawing.Imaging.ImageFormat]::Png)
    Write-Host "  Bild $Name.png ($($bmp.Width) x $($bmp.Height))"
    $bmp.Dispose()
}

function Weiter([IntPtr]$Hwnd, [string[]]$Knopf, [string]$Was) {
    $vorher = [Fenster]::Texts($Hwnd)
    if (-not [Fenster]::Click($Hwnd, $Knopf)) {
        throw "Knopf '$($Knopf -join '/')' nicht gefunden ($Was). Steuerelemente: $([Fenster]::Dump($Hwnd))"
    }
    $null = Warte { [Fenster]::Texts($Hwnd) -ne $vorher } 30 "nächste Seite nach $Was"
    Start-Sleep -Milliseconds 500
}

function Aufraeumen {
    Get-Process -Name Labeldrop -ErrorAction SilentlyContinue | Stop-Process -Force
    Get-Process | Where-Object { $_.ProcessName -like "Labeldrop-Setup*" } | Stop-Process -Force -ErrorAction SilentlyContinue
    $unins = Join-Path $app "unins000.exe"
    if ((Test-Path $uninstKey) -and (Test-Path $unins)) {
        # nicht -Wait: Das wartet auf alle Nachfahren, auch auf das Aufräumen des Druckeranschlusses im Hintergrund
        $p = Start-Process -FilePath $unins -ArgumentList "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART" -PassThru
        $null = $p.WaitForExit(180000)
        $bis = (Get-Date).AddSeconds(120)
        while ((Test-Path $uninstKey) -and (Get-Date) -lt $bis) { Start-Sleep -Milliseconds 500 }
    }
    Write-Host "  aufgeräumt (deinstalliert: $(-not (Test-Path $uninstKey)))"
}

foreach ($lauf in @(@{ Sprache = "de"; Dunkel = 0 }, @{ Sprache = "en"; Dunkel = 1 })) {
    $k = $knoepfe[$lauf.Sprache]
    $vor = "$($lauf.Sprache)-" + $(if ($lauf.Dunkel) { "dunkel" } else { "hell" })
    Write-Host "`nSetup $vor"
    if (-not (Test-Path $personalize)) { New-Item -Path $personalize -Force | Out-Null }
    foreach ($wert in "AppsUseLightTheme", "SystemUsesLightTheme") {
        Set-ItemProperty -Path $personalize -Name $wert -Value (1 - $lauf.Dunkel) -Type DWord
    }
    try {
        Start-Process -FilePath $Setup -ArgumentList "/LANG=$($lauf.Sprache)"
        $h = Warte { $w = [Fenster]::Find("TWizardForm"); if ($w -ne [IntPtr]::Zero) { $w } } 120 "Setup-Fenster"
        Start-Sleep -Seconds 2
        $n = 0
        while ([Fenster]::Button($h, $k.Installieren) -eq [IntPtr]::Zero) {
            if ($n -ge $seiten.Count) { throw "nach $n Seiten noch keine Seite 'Bereit'" }
            Foto $h "$vor-$($seiten[$n])"
            Weiter $h $k.Weiter $seiten[$n]
            $n++
        }
        Foto $h "$vor-5-bereit"
        Weiter $h $k.Installieren "5-bereit"
        $null = Warte { [Fenster]::Button($h, $k.Fertig) -ne [IntPtr]::Zero } 600 "Abschlussseite"
        Start-Sleep -Seconds 1
        Foto $h "$vor-6-fertig"
        if (-not [Fenster]::Click($h, $k.Fertig)) { throw "Knopf '$($k.Fertig)' nicht gefunden" }
        # „Labeldrop starten“ ist angehakt: das Programmfenster beim ersten Start
        $w = Warte { $x = [Fenster]::Top("Labeldrop"); if ($x -ne [IntPtr]::Zero) { $x } } 90 "Programmfenster"
        Start-Sleep -Seconds 10                            # WebView2 lädt die Oberfläche
        Foto $w "$vor-7-programm"
        # ganz im Arbeitsbereich? Früher stellte Windows es gestaffelt hin – auf dem 1024 x 768 großen Bildschirm
        # des Runners ragte es rechts und unten hinaus.
        $f = [Fenster]::Frame($w)
        $a = [Fenster]::Work($w)
        if (-not $a) { throw "Arbeitsbereich des Programmfensters nicht messbar" }
        $lage = "Programmfenster $($f[2]) x $($f[3]) bei $($f[0]),$($f[1]); Arbeitsbereich $($a[2] - $a[0]) x " +
                "$($a[3] - $a[1]) bei $($a[0]),$($a[1])"
        Write-Host "  $lage"
        if ($f[0] -lt $a[0] -or $f[1] -lt $a[1] -or $f[0] + $f[2] -gt $a[2] -or $f[1] + $f[3] -gt $a[3]) {
            throw "Programmfenster ragt über den Arbeitsbereich hinaus: $lage"
        }
    } catch {
        $fehler++
        $text = "$($_.Exception.Message) ($($_.InvocationInfo.ScriptLineNumber))"
        Write-Host "  FEHLER  $text"
        if ($env:GITHUB_ACTIONS -eq "true") { Write-Host "::warning title=Setup-Bilder $vor::$text" }
        try { Foto ([IntPtr]::Zero) "$vor-fehler-bildschirm" } catch { Write-Host "  kein Bildschirmfoto: $($_.Exception.Message)" }
    } finally {
        Aufraeumen
    }
}
foreach ($wert in "AppsUseLightTheme", "SystemUsesLightTheme") { Set-ItemProperty -Path $personalize -Name $wert -Value 1 -Type DWord }
Write-Host "`n$(@(Get-ChildItem $Ziel -Filter *.png).Count) Bilder in $Ziel, $fehler Durchläufe gescheitert"
if ($fehler) { exit 1 }
