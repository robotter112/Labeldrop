"""Baut Labeldrop.exe (PyInstaller) und das Setup (Inno Setup), prüft die EXE mit ihrem Selbsttest und
schreibt die Update-Beschreibung update.json – mit --sign zusätzlich deren Signatur update.json.sig.

  .venv\\Scripts\\python.exe tools\\build.py           Version aus labeldrop/__init__.py, Ergebnis in dist\\
  .venv\\Scripts\\python.exe tools\\build.py --sign    zusätzlich signieren (für ein Release, siehe docs/RELEASE.md)

Testbuild für den Update-Test (docs/RELEASE.md): andere Version und Update-Adresse, schnelle erste Suche:
  tools\\build.py --version 0.3.99 --update-url http://127.0.0.1:8765/api/v1/repos/Max/Labeldrop/releases/latest
                  --first-check 5 --out dist-test

Voraussetzungen: Build-Umgebung mit requirements.lock.txt + requirements-build.txt, Inno Setup 6 (ISCC.exe).
"""
import argparse
import ast
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import date
from importlib import metadata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(ROOT, "build")
PUBLISHER = "Max Berndt"
sys.path.insert(0, ROOT)


def log(msg):
    print(f"[build] {msg}", flush=True)


def read_version(src):
    with open(os.path.join(src, "labeldrop", "__init__.py"), encoding="utf-8-sig") as f:
        return re.search(r'^__version__\s*=\s*"([^"]+)"', f.read(), re.M).group(1)


def replace_once(path, pattern, repl):
    with open(path, encoding="utf-8-sig") as f:
        s = f.read()
    s2, n = re.subn(pattern, repl, s, count=1, flags=re.M)
    if n != 1:
        raise SystemExit(f"Muster nicht gefunden in {path}: {pattern}")
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(s2)


def prepare_source(args):
    """Testbuild: Quellen kopieren und Version/Update-Adresse anpassen. Sonst wird ROOT unverändert gebaut."""
    if not (args.version or args.update_url or args.first_check is not None):
        return ROOT
    src = os.path.join(BUILD, "src")
    shutil.rmtree(src, ignore_errors=True)
    os.makedirs(src)
    shutil.copytree(os.path.join(ROOT, "labeldrop"), os.path.join(src, "labeldrop"),
                    ignore=shutil.ignore_patterns("__pycache__"))
    for f in ("Labeldrop.pyw", "labeldrop.ico"):
        shutil.copy2(os.path.join(ROOT, f), src)
    pkg = os.path.join(src, "labeldrop")
    if args.version:
        replace_once(os.path.join(pkg, "__init__.py"), r'^__version__ = "[^"]+"', f'__version__ = "{args.version}"')
    if args.update_url:
        replace_once(os.path.join(pkg, "updater.py"), r'^API_URL = "[^"]+"', f'API_URL = "{args.update_url}"')
    if args.first_check is not None:
        replace_once(os.path.join(pkg, "updater.py"), r"^FIRST_CHECK = \d+", f"FIRST_CHECK = {args.first_check}")
    log(f"Testbuild aus {src}")
    return src


def version_file(version):
    nums = tuple(int(x) for x in version.split(".")) + (0,)
    year = date.today().year
    years = "2026" if year <= 2026 else f"2026-{year}"
    path = os.path.join(BUILD, "version_info.txt")
    os.makedirs(BUILD, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={nums}, prodvers={nums}, mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1,
                    subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('040704B0', [
      StringStruct('CompanyName', '{PUBLISHER}'),
      StringStruct('FileDescription', 'Labeldrop'),
      StringStruct('FileVersion', '{version}'),
      StringStruct('InternalName', 'Labeldrop'),
      StringStruct('LegalCopyright', 'Copyright (C) {years} {PUBLISHER} - GNU AGPL 3.0'),
      StringStruct('OriginalFilename', 'Labeldrop.exe'),
      StringStruct('ProductName', 'Labeldrop'),
      StringStruct('ProductVersion', '{version}')])]),
    VarFileInfo([VarStruct('Translation', [0x0407, 1200])])
  ]
)
""")
    return path


def pyinstaller(src, vfile):
    dist, work = os.path.join(BUILD, "pyi-dist"), os.path.join(BUILD, "pyi-work")
    env = dict(os.environ, ETK_SRC=src, ETK_VERSION_FILE=vfile)
    log("PyInstaller …")
    t = time.time()
    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--log-level", "WARN",
                    "--distpath", dist, "--workpath", work, os.path.join(ROOT, "packaging", "labeldrop.spec")],
                   check=True, env=env)
    app = os.path.join(dist, "Labeldrop")
    check_runtime(app)
    size = sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(app) for f in fs)
    log(f"EXE fertig ({time.time() - t:.0f} s, {size / 1e6:.0f} MB): {app}")
    return app, work


def check_runtime(app):
    """Die eingepackte C++-Laufzeit muss neu genug sein (ab 14.40; ältere: Absturz in zxing-cpp)."""
    import win32api
    for name in ("MSVCP140.dll", "VCRUNTIME140.dll"):
        p = os.path.join(app, "_internal", name)
        if not os.path.isfile(p):
            continue
        info = win32api.GetFileVersionInfo(p, "\\")
        ver = (info["FileVersionMS"] >> 16, info["FileVersionMS"] & 0xFFFF)
        if ver < (14, 40):
            raise SystemExit(f"{name} ist zu alt ({ver[0]}.{ver[1]}) – Visual C++ Redistributable aktualisieren")
        log(f"{name} {ver[0]}.{ver[1]}")


# ---------------------------------------------------------------------------------------- Lizenzhinweise
LICENSE_FILE = re.compile(r"(LICEN[CS]E|COPYING|NOTICE|AUTHORS)", re.I)


def bundled_distributions(work):
    """Welche installierten Pakete stecken in der EXE? Aus den Inhaltslisten von PyInstaller ermittelt."""
    tops = set()
    for name in os.listdir(os.path.join(work, "labeldrop")):
        if not name.endswith(".toc"):
            continue
        with open(os.path.join(work, "labeldrop", name), encoding="utf-8") as f:
            try:
                data = ast.literal_eval(f.read())
            except (ValueError, SyntaxError):
                continue
        stack = [data]
        while stack:
            x = stack.pop()
            if isinstance(x, (list, tuple)):
                if len(x) == 3 and all(isinstance(v, str) for v in x) and x[2] in (
                        "PYMODULE", "EXTENSION", "BINARY", "DATA", "PYSOURCE"):
                    tops.add(re.split(r"[./\\]", x[0])[0])
                else:
                    stack.extend(x)
    mapping = metadata.packages_distributions()
    dists = set()
    for t in tops:
        for d in mapping.get(t, []):
            dists.add(d)
    # Ordner von Bibliotheken ohne Python-Modul gleichen Namens (pywin32_system32 …)
    if "pywin32_system32" in tops or "win32" in tops:
        dists.add("pywin32")
    return sorted(dists, key=str.lower)


def license_texts(dist):
    d = metadata.distribution(dist)
    meta = d.metadata
    lic = meta.get("License-Expression") or ""
    if not lic:
        raw = (meta.get("License") or "").strip()
        lic = raw if raw and len(raw) < 120 and "\n" not in raw else ""
    if not lic:
        cls = [c.split("::")[-1].strip() for c in meta.get_all("Classifier") or [] if c.startswith("License ::")]
        lic = ", ".join(cls)
    texts = []
    for f in d.files or []:
        parts = str(f).replace("\\", "/").split("/")
        if ".dist-info" in parts[0] and LICENSE_FILE.search(parts[-1]):
            try:
                with open(f.locate(), encoding="utf-8", errors="replace") as fh:
                    texts.append((parts[-1], fh.read()))
            except OSError:
                pass
    return meta.get("Name"), d.version, lic or "siehe Lizenztext", meta.get("Home-page") or "", texts


def write_notices(app, work):
    dists = bundled_distributions(work)
    out = [
        "Labeldrop – Hinweise zu enthaltener Software Dritter",
        "=" * 60,
        "",
        "Labeldrop selbst steht unter der GNU Affero General Public License 3.0 (LICENSE.txt).",
        "Quellcode: https://git.fastm.de/Max/Labeldrop",
        "",
        "Das Programm enthält die folgenden Bibliotheken mit ihren Lizenzen:",
        "",
    ]
    details = []
    for name in dists:
        try:
            n, v, lic, url, texts = license_texts(name)
        except metadata.PackageNotFoundError:
            continue
        out.append(f"  - {n} {v}: {lic}" + (f"  <{url}>" if url else ""))
        for fname, txt in texts:
            details += ["", "-" * 78, f"{n} {v} – {fname}", "-" * 78, txt.strip()]
    base = sys.base_prefix
    out.append(f"  - Python {sys.version.split()[0]}: PSF License")
    for label, rel in (("Python", "LICENSE.txt"), ("Tcl", r"tcl\tcl8.6\license.terms"), ("Tk", r"tcl\tk8.6\license.terms")):
        p = os.path.join(base, rel)
        if os.path.isfile(p):
            with open(p, encoding="utf-8", errors="replace") as f:
                details += ["", "-" * 78, f"{label} – {os.path.basename(p)}", "-" * 78, f.read().strip()]
    out.append("  - Tcl/Tk 8.6: Tcl/Tk License (BSD-artig)")
    out.append("  - Microsoft WebView2 SDK (Microsoft.Web.WebView2.*.dll, über pywebview): "
               "Copyright (C) Microsoft Corporation, BSD-artige Lizenz – "
               "https://www.nuget.org/packages/Microsoft.Web.WebView2")
    out.append("")
    out.append("PyMuPDF/MuPDF (Artifex) steht unter der GNU AGPL 3.0; daher steht auch Labeldrop unter der AGPL.")
    with open(os.path.join(app, "THIRD-PARTY-NOTICES.txt"), "w", encoding="utf-8", newline="\r\n") as f:
        f.write("\n".join(out + details) + "\n")
    with open(os.path.join(ROOT, "LICENSE"), encoding="utf-8") as src, \
            open(os.path.join(app, "LICENSE.txt"), "w", encoding="utf-8", newline="\r\n") as dst:
        dst.write(src.read())
    log(f"Lizenzhinweise: {len(dists)} Pakete")


# ---------------------------------------------------------------------------------------- Prüfen, Setup, Manifest
def selftest(app):
    out = os.path.join(BUILD, "selbsttest.txt")
    if os.path.exists(out):
        os.remove(out)
    exe = os.path.join(app, "Labeldrop.exe")
    try:
        rc = subprocess.run([exe, "--selbsttest", out], timeout=300).returncode
    except subprocess.TimeoutExpired:
        raise SystemExit("Selbsttest der EXE hängt (Fehlerfenster?) – abgebrochen")
    text = open(out, encoding="utf-8").read() if os.path.exists(out) else "(keine Ausgabe)"
    print(text, end="")
    if rc != 0:
        raise SystemExit(f"Selbsttest der EXE fehlgeschlagen (Rückgabe {rc})")


def find_iscc():
    cands = [os.environ.get("ISCC", "")]
    for base in (os.environ.get("LOCALAPPDATA", ""), os.environ.get("ProgramFiles(x86)", ""),
                 os.environ.get("ProgramFiles", "")):
        if base:
            cands.append(os.path.join(base, "Programs", "Inno Setup 6", "ISCC.exe"))
            cands.append(os.path.join(base, "Inno Setup 6", "ISCC.exe"))
    cands.append(shutil.which("ISCC") or "")
    for c in cands:
        if c and os.path.isfile(c):
            return c
    raise SystemExit("Inno Setup 6 (ISCC.exe) nicht gefunden – winget install JRSoftware.InnoSetup")


# Bildflächen des Setups (Inno Setup 6.6, WizardStyle modern) bei 100/125/150/200/250 % Anzeigegröße
WIZARD_IMAGE_SIZES = ((202, 386), (269, 515), (336, 643), (430, 824), (534, 1022))
WIZARD_SMALL_SIZES = (58, 77, 97, 124, 159)


def wizard_images(work):
    """Bilder für Willkommens-/Abschlussseite (links) und die Seitenköpfe (rechts oben) aus dem Programmsymbol.
    -> (/D-Parameter für ISCC)"""
    from PIL import Image, ImageDraw, ImageFilter, ImageFont

    from labeldrop.common import logo_image
    os.makedirs(work, exist_ok=True)
    font_dir = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "Fonts")
    font_file = next((p for p in (os.path.join(font_dir, f) for f in ("seguisb.ttf", "segoeuib.ttf"))
                      if os.path.isfile(p)), None)              # Segoe UI Semibold, sonst Bold, sonst ohne Schrift
    big = []
    for w, h in WIZARD_IMAGE_SIZES:
        im = Image.new("RGB", (w, h))
        d = ImageDraw.Draw(im)
        top, bottom = (34, 38, 45), (17, 19, 23)        # Farben der dunklen Oberfläche (ui/app.css)
        for y in range(h):
            t = y / (h - 1)
            d.line([(0, y), (w, y)], fill=tuple(round(a + (b - a) * t) for a, b in zip(top, bottom)))
        n = round(w * 0.62)
        cx, cy = w // 2, round(h * 0.40)
        shadow = Image.new("L", (w, h), 0)              # weicher Schatten: das Etikett „landet“
        ImageDraw.Draw(shadow).ellipse([cx - n * 0.36, cy + n * 0.36, cx + n * 0.36, cy + n * 0.44], fill=140)
        im.paste((5, 6, 8), (0, 0), shadow.filter(ImageFilter.GaussianBlur(n * 0.04)))
        logo = logo_image(n)
        im.paste(logo, (cx - n // 2, cy - n // 2), logo)
        if font_file:
            font = ImageFont.truetype(font_file, round(w * 0.15))
            d = ImageDraw.Draw(im)
            d.text((cx, round(h * 0.66)), "Labeldrop", font=font, fill=(236, 238, 241), anchor="mm")
        path = os.path.join(work, f"setup-bild-{w}x{h}.png")
        im.save(path)
        big.append(path)
    small = []
    for n in WIZARD_SMALL_SIZES:
        path = os.path.join(work, f"setup-symbol-{n}.png")
        logo_image(n).save(path)
        small.append(path)
    return [f"/DWizardImages={','.join(big)}", f"/DWizardSmallImages={','.join(small)}"]


def inno(app, version, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    log("Inno Setup …")
    images = wizard_images(os.path.join(BUILD, "setup-bilder"))
    subprocess.run([find_iscc(), "/Q", f"/DAppVersion={version}", f"/DSourceDir={app}", f"/DOutputDir={out_dir}",
                    *images, os.path.join(ROOT, "packaging", "labeldrop.iss")], check=True)
    setup = os.path.join(out_dir, f"Labeldrop-Setup-{version}.exe")
    log(f"Setup: {setup} ({os.path.getsize(setup) / 1e6:.1f} MB)")
    return setup


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write_manifest(setup, version, out_dir):
    man = {"app": "Labeldrop", "version": version, "file": os.path.basename(setup),
           "size": os.path.getsize(setup), "sha256": sha256(setup), "released": date.today().isoformat()}
    path = os.path.join(out_dir, "update.json")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(man, f, indent=2)
        f.write("\n")
    log(f"update.json: {man['file']} {man['size']} Bytes sha256 {man['sha256'][:16]}…")
    return path


def git_config(key):
    r = subprocess.run(["git", "config", "--get", key], capture_output=True, text=True, cwd=ROOT)
    return r.stdout.strip()


# Namensraum der Setup-Signatur: "file" ist der übliche für Dateien (ssh-keygen -Y verify … -n file)
FILE_NAMESPACE = "file"


def sign(path, namespace):
    """Mit dem Git-Signaturschlüssel signieren (ssh-keygen -Y sign) und gleich wieder prüfen."""
    from labeldrop import sshsig, updater
    program = git_config("gpg.ssh.program") or "ssh-keygen"
    key = git_config("user.signingkey")
    if not key:
        raise SystemExit("Kein Signaturschlüssel (git config user.signingkey) – siehe docs/RELEASE.md")
    sig = path + ".sig"
    if os.path.exists(sig):
        os.remove(sig)
    subprocess.run([program, "-Y", "sign", "-f", key, "-n", namespace, path], check=True,
                   stdin=subprocess.DEVNULL)
    with open(path, "rb") as f, open(sig, encoding="ascii") as s:
        sshsig.verify(f.read(), s.read(), namespace, updater.TRUSTED_KEYS)
    log(f"signiert und geprüft: {sig}")
    return sig


def main():
    for stream in (sys.stdout, sys.stderr):           # Umleitung in Datei/Pipe: Sonderzeichen nicht abstuerzen lassen
        stream.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(description="Labeldrop bauen (EXE + Setup + update.json)")
    ap.add_argument("--sign", action="store_true", help="Setup und update.json signieren (Release)")
    ap.add_argument("--out", default=os.path.join(ROOT, "dist"), help="Zielordner (Standard: dist)")
    ap.add_argument("--version", help="Testbuild: abweichende Versionsnummer")
    ap.add_argument("--update-url", help="Testbuild: andere Update-Adresse")
    ap.add_argument("--first-check", type=int, help="Testbuild: erste Update-Suche nach N Sekunden")
    ap.add_argument("--ohne-selbsttest", action="store_true", help="Selbsttest der EXE überspringen")
    args = ap.parse_args()

    if not os.path.isfile(os.path.join(ROOT, "LICENSE")):
        raise SystemExit("LICENSE fehlt")
    src = prepare_source(args)
    version = read_version(src)
    log(f"Labeldrop {version}")
    app, work = pyinstaller(src, version_file(version))
    write_notices(app, work)
    if not args.ohne_selbsttest:
        selftest(app)
    out = os.path.abspath(args.out)
    for f in ("update.json", "update.json.sig"):
        if os.path.exists(os.path.join(out, f)):
            os.remove(os.path.join(out, f))
    setup = inno(app, version, out)
    if os.path.exists(setup + ".sig"):                 # Signatur eines früheren Builds gehört nicht zu diesem Setup
        os.remove(setup + ".sig")
    manifest = write_manifest(setup, version, out)
    if args.sign:
        from labeldrop import updater
        sign(setup, FILE_NAMESPACE)                    # zum Nachprüfen von Hand, siehe README „Echtheit prüfen“
        sign(manifest, updater.NAMESPACE)              # prüft Labeldrop vor jedem Update
    log("fertig")


if __name__ == "__main__":
    main()
