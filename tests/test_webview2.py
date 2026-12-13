"""Setup-Skript: WebView2-Prüfung (packaging/webview2.iss) mit Inno Setup übersetzt und ausgeführt.
  .venv\\Scripts\\python.exe tests\\test_webview2.py

Ein Mini-Setup ruft nur die Funktionen aus webview2.iss auf und endet sofort wieder (installiert nichts):
  - WebView2Version() findet dasselbe wie Python in der Registry (pro Maschine unter WOW6432Node, pro Benutzer)
  - SignedByMicrosoft(): Windows-Datei ja – auch mit Leerzeichen und Apostroph im Pfad –, eine gültig, aber
    nicht von Microsoft signierte Datei nein, eine unsignierte nein
Außerdem muss das echte Setup-Skript (labeldrop.iss) mit Platzhalter-Dateien fehlerfrei übersetzen.
Ohne Windows oder ohne Inno Setup: übersprungen (Rückgabe 77).
"""
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

if sys.platform != "win32":
    print("übersprungen: nur unter Windows")
    sys.exit(77)
import winreg  # noqa: E402

import build  # noqa: E402

try:
    ISCC = build.find_iscc()
except SystemExit:
    print("übersprungen: Inno Setup 6 (ISCC.exe) nicht gefunden")
    sys.exit(77)

KEY = r"Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"


def pv(root, sub, view=0):
    try:
        with winreg.OpenKey(root, sub, 0, winreg.KEY_READ | view) as k:
            v = winreg.QueryValueEx(k, "pv")[0]
    except OSError:
        return ""
    return "" if v in ("", "0.0.0.0") else v


def pas(s):
    return "'" + s.replace("'", "''") + "'"


def compile_iss(script, *defines):
    r = subprocess.run([ISCC, "/Q", *defines, script], capture_output=True, text=True, errors="replace")
    assert r.returncode == 0, f"ISCC {os.path.basename(script)}:\n{r.stdout}\n{r.stderr}"


expected = pv(winreg.HKEY_LOCAL_MACHINE, "SOFTWARE\\" + KEY, winreg.KEY_WOW64_32KEY) or \
    pv(winreg.HKEY_CURRENT_USER, "Software\\" + KEY)

with tempfile.TemporaryDirectory(prefix="etk-wv2-") as tmp:
    odd = os.path.join(tmp, "Ordner mit O'Brien")             # Benutzername mit Apostroph und Leerzeichen
    os.makedirs(odd)
    # Wie der WebView2-Installer: eine Microsoft-Datei mit eingebetteter Signatur (Edge ist überall dabei)
    edge = [os.path.join(os.environ.get(v, ""), "Microsoft", "Edge", "Application", "msedge.exe")
            for v in ("ProgramFiles(x86)", "ProgramFiles")]
    ms_src = next((e for e in edge if os.path.isfile(e)), None)
    if not ms_src:
        print("übersprungen: Microsoft Edge (msedge.exe) nicht gefunden – keine Datei mit eingebetteter MS-Signatur")
        sys.exit(77)
    ms_file = os.path.join(odd, "msedge.exe")
    shutil.copy(ms_src, ms_file)
    cat_file = os.path.join(odd, "cmd.exe")                    # Windows-Datei mit Katalog-Signatur
    shutil.copy(os.path.join(os.environ["SystemRoot"], "System32", "cmd.exe"), cat_file)
    other_file = os.path.join(tmp, "python.exe")               # gültig signiert, aber nicht von Microsoft
    shutil.copy(sys._base_executable, other_file)
    plain_file = os.path.join(tmp, "unsigniert.exe")
    with open(plain_file, "wb") as f:
        f.write(b"MZ" + bytes(510))
    out = os.path.join(tmp, "ergebnis.txt")

    script = os.path.join(tmp, "wv2test.iss")
    with open(script, "w", encoding="utf-8-sig") as f:
        f.write(f"""#include "{os.path.join(ROOT, 'packaging', 'webview2.iss')}"

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "de"; MessagesFile: "compiler:Languages\\German.isl"

[Setup]
AppName=WebView2-Test
AppVersion=1
CreateAppDir=no
Uninstallable=no
PrivilegesRequired=lowest
OutputDir={tmp}
OutputBaseFilename=wv2test

[Code]
procedure Put(const Line: String);
begin
  SaveStringToFile({pas(out)}, Line + #13#10, True);
end;

function InitializeSetup(): Boolean;
begin
  Put('version=' + WebView2Version());
  Put('ms=' + IntToStr(Ord(SignedByMicrosoft({pas(ms_file)}))));
  Put('katalog=' + IntToStr(Ord(SignedByMicrosoft({pas(cat_file)}))));
  Put('andere=' + IntToStr(Ord(SignedByMicrosoft({pas(other_file)}))));
  Put('ohne=' + IntToStr(Ord(SignedByMicrosoft({pas(plain_file)}))));
  Result := False;                                             // nichts installieren
end;
""")
    compile_iss(script)
    # Gestartet aus PowerShell 7 (GitHub Actions, winget in PowerShell 7): Der Modulpfad nennt zuerst die PS7-Module,
    # die Windows PowerShell nicht laden kann – ohne Gegenmaßnahme im Setup fehlt dann Get-AuthenticodeSignature.
    ps7 = os.path.join(tmp, "ps7-module")
    for mod, cmdlets in (("Microsoft.PowerShell.Security", "Get-AuthenticodeSignature"),
                         ("CimCmdlets", "Get-CimInstance")):            # das nutzt beenden.ps1
        os.makedirs(os.path.join(ps7, mod))
        with open(os.path.join(ps7, mod, mod + ".psd1"), "w", encoding="utf-8") as f:
            f.write(f'@{{ ModuleVersion = "7.9.0"; RootModule = "nur-fuer-powershell-7.dll"; '
                    f'CompatiblePSEditions = @("Core"); CmdletsToExport = @("{cmdlets}") }}\n')
    env = dict(os.environ, PSModulePath=os.pathsep.join(filter(None, [ps7, os.environ.get("PSModulePath")])))
    subprocess.run([os.path.join(tmp, "wv2test.exe"), "/VERYSILENT", "/SUPPRESSMSGBOXES"], timeout=120, env=env)
    with open(out, encoding="utf-8", errors="replace") as f:
        res = dict(line.split("=", 1) for line in f.read().splitlines() if "=" in line)
    print("Inno:", res, "| Registry:", expected or "keine WebView2 Runtime")
    assert res["version"] == expected, (res["version"], expected)
    assert res["ms"] == "1" and res["katalog"] == "1", \
        "Microsoft-Datei nicht als Microsoft-signiert erkannt (Apostroph im Pfad? Modulpfad von PowerShell 7?)"
    assert res["andere"] == "0", "fremde Signatur als Microsoft durchgegangen"
    assert res["ohne"] == "0", "unsignierte Datei als Microsoft durchgegangen"
    print("WebView2-Erkennung und Signaturprüfung ok")

    app = os.path.join(tmp, "app")                             # Platzhalter für den PyInstaller-Ordner
    os.makedirs(os.path.join(app, "_internal"))
    shutil.copy(os.path.join(ROOT, "labeldrop.ico"), os.path.join(app, "_internal", "labeldrop.ico"))
    shutil.copy(os.path.join(ROOT, "LICENSE"), os.path.join(app, "LICENSE.txt"))       # Lizenzseite
    with open(os.path.join(app, "Labeldrop.exe"), "wb") as f:
        f.write(b"MZ")
    images = build.wizard_images(os.path.join(tmp, "bilder"))
    compile_iss(os.path.join(ROOT, "packaging", "labeldrop.iss"), "/DAppVersion=0.0.1", f"/DSourceDir={app}",
                f"/DOutputDir={tmp}", *images)
    assert os.path.isfile(os.path.join(tmp, "Labeldrop-Setup-0.0.1.exe"))
    print("Setup-Skript übersetzt fehlerfrei (mit Setup-Bildern)")

print("ALLE PRUEFUNGEN OK")
