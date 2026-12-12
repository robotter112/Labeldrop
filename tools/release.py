"""Veröffentlicht eine neue Version: Prüfungen → Tests → Build + Signatur → signierter Tag → Push → Gitea-Release.

  .venv\\Scripts\\python.exe tools\\release.py                 alles
  .venv\\Scripts\\python.exe tools\\release.py --probe         nur prüfen, testen und bauen – nichts veröffentlichen
  .venv\\Scripts\\python.exe tools\\release.py --nur-hochladen  Tag ist schon gepusht: Release anlegen/ergänzen

Vorher: Version in etikettomat/__init__.py erhöht, Abschnitt "## [X.Y.Z] – Datum" in CHANGELOG.md, alles committet
(Zweig main, Arbeitsbaum sauber). Zugangstoken einmalig hinterlegen – siehe docs/RELEASE.md:
  cmdkey /generic:etikettomat-release /user:Max /pass
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from etikettomat import sshsig, updater  # noqa: E402

API = updater.API_URL.rsplit("/releases/", 1)[0]          # https://git.fastm.de/api/v1/repos/Max/etikettomat
with open(os.path.join(ROOT, "allowed_signers"), encoding="ascii") as _f:   # Kennung für ssh-keygen -Y verify -I
    SIGNER = next(line.split()[0] for line in _f if line.strip() and not line.startswith("#"))
CREDENTIAL = "etikettomat-release"


def log(msg):
    print(f"[release] {msg}", flush=True)


def git(*args, check=True):
    r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    if check and r.returncode:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.strip()}")
    return r.stdout.strip()


def version():
    with open(os.path.join(ROOT, "etikettomat", "__init__.py"), encoding="utf-8-sig") as f:
        return re.search(r'^__version__\s*=\s*"([^"]+)"', f.read(), re.M).group(1)


def changelog_section(v):
    with open(os.path.join(ROOT, "CHANGELOG.md"), encoding="utf-8") as f:
        text = f.read()
    m = re.search(rf"^## \[{re.escape(v)}\][^\n]*\n(.*?)(?=^## \[|\Z)", text, re.M | re.S)
    if not m:
        raise SystemExit(f"CHANGELOG.md: kein Abschnitt für {v}")
    return m.group(1).strip()


def token():
    t = os.environ.get("ETIKETTOMAT_RELEASE_TOKEN", "").strip()
    if t:
        return t
    import pywintypes
    import win32cred
    try:
        cred = win32cred.CredRead(CREDENTIAL, win32cred.CRED_TYPE_GENERIC)
    except pywintypes.error:
        raise SystemExit(f"Kein Zugangstoken hinterlegt. Einmalig in Gitea ein Token mit Recht „repository: "
                         f"Lesen und Schreiben“ anlegen und speichern:\n  cmdkey /generic:{CREDENTIAL} /user:Max /pass")
    blob = cred["CredentialBlob"]
    return (blob.decode("utf-16-le") if isinstance(blob, bytes) else str(blob)).strip()


def api(method, path, tok, data=None, ctype="application/json", ok=(200, 201, 204)):
    body = json.dumps(data).encode() if isinstance(data, (dict, list)) else data
    req = urllib.request.Request(API + path, data=body, method=method, headers={
        "Authorization": f"token {tok}", "Accept": "application/json", "Content-Type": ctype,
        "User-Agent": "Etikettomat-Release"})
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            raw = r.read()
            status = r.status
    except urllib.error.HTTPError as e:
        if e.code in ok:
            return None
        detail = e.read()[:300].decode("utf-8", "replace")
        raise SystemExit(f"Gitea {method} {path}: HTTP {e.code} {detail}")
    if status not in ok:
        raise SystemExit(f"Gitea {method} {path}: HTTP {status}")
    return json.loads(raw) if raw else None


def upload(rel_id, path, tok):
    name = os.path.basename(path)
    boundary = "----etikettomat" + uuid.uuid4().hex
    with open(path, "rb") as f:
        data = f.read()
    body = (f'--{boundary}\r\nContent-Disposition: form-data; name="attachment"; filename="{name}"\r\n'
            f"Content-Type: application/octet-stream\r\n\r\n").encode() + data + f"\r\n--{boundary}--\r\n".encode()
    log(f"lade hoch: {name} ({len(data) / 1e6:.1f} MB)")
    api("POST", f"/releases/{rel_id}/assets?name={urllib.parse.quote(name)}", tok, body,
        f"multipart/form-data; boundary={boundary}")


def run_tests():
    """Alle Tests (tests/run_all.py), streng: Übersprungenes zählt als Fehler – vor einem Release müssen auch die
    Tests mit echten Etiketten (testlabels/) und die Windows-Tests gelaufen sein."""
    log("Tests (tests\\run_all.py --streng) …")
    r = subprocess.run([sys.executable, os.path.join(ROOT, "tests", "run_all.py"), "--streng"], cwd=ROOT,
                       env=dict(os.environ, PYTHONIOENCODING="utf-8"))
    if r.returncode:
        raise SystemExit("Tests fehlgeschlagen – kein Release")


def verify_public(v):
    """Wie ein Etikettomat beim Nutzer: anonym das neueste Release holen und die Signatur prüfen."""
    req = urllib.request.Request(updater.API_URL, headers={"User-Agent": "Etikettomat-Release-Pruefung"})
    with urllib.request.urlopen(req, timeout=60) as r:
        rel = json.loads(r.read())
    if rel.get("tag_name") != f"v{v}":
        raise SystemExit(f"Neuestes Release ist {rel.get('tag_name')}, nicht v{v} (Entwurf? Vorabversion?)")
    u = updater.Updater({"updates": "melden"}, version="0.0.0", frozen=False, folder=tempfile.mkdtemp())
    if not u.check() or u.latest["version"] != v:
        raise SystemExit(f"Update-Prüfung wie beim Nutzer gescheitert: {u.status} {u.error}")
    log(f"öffentlich geprüft: {updater.API_URL} -> {v}, Signatur gültig")


def main():
    for stream in (sys.stdout, sys.stderr):           # Umleitung in Datei/Pipe: Sonderzeichen nicht abstuerzen lassen
        stream.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--probe", action="store_true", help="nichts veröffentlichen")
    ap.add_argument("--nur-hochladen", action="store_true", help="Tag existiert schon: nur Gitea-Release")
    ap.add_argument("--ohne-tests", action="store_true")
    args = ap.parse_args()

    v = version()
    tag = f"v{v}"
    notes = changelog_section(v)
    log(f"Etikettomat {v}")
    if git("rev-parse", "--abbrev-ref", "HEAD") != "main":
        raise SystemExit("Release nur vom Zweig main")
    if git("status", "--porcelain", "--untracked-files=no"):
        raise SystemExit("Arbeitsbaum nicht sauber – erst committen")
    local_tag = bool(git("tag", "-l", tag))
    remote_tag = bool(git("ls-remote", "--tags", "origin", f"refs/tags/{tag}", check=False))
    if not args.nur_hochladen and (local_tag or remote_tag):
        raise SystemExit(f"Tag {tag} gibt es schon – Version erhöhen oder --nur-hochladen")
    if args.nur_hochladen and not remote_tag:
        raise SystemExit(f"Tag {tag} ist noch nicht gepusht")
    tok = None if args.probe else token()

    if not args.ohne_tests:
        run_tests()
    log("Build …")
    subprocess.run([sys.executable, os.path.join(ROOT, "tools", "build.py"), "--sign"], cwd=ROOT, check=True)
    dist = os.path.join(ROOT, "dist")
    setup_name = f"Etikettomat-Setup-{v}.exe"
    files = [os.path.join(dist, f) for f in (setup_name, setup_name + ".sig", "update.json", "update.json.sig")]
    for f, ns in ((files[0], "file"), (files[2], updater.NAMESPACE)):
        with open(f, "rb") as m, open(f + ".sig", encoding="ascii") as s:
            sshsig.verify(m.read(), s.read(), ns, updater.TRUSTED_KEYS)
    with open(files[2], encoding="utf-8") as m:
        sha = json.load(m)["sha256"]
    body = (f"{notes}\n\n### Installation\n\n**{setup_name}** herunterladen und ausführen – installiert für den "
            "angemeldeten Benutzer, ohne Administratorrechte. Fehlt die Microsoft Edge WebView2 Runtime (unter "
            "Windows 11 immer da), richtet das Setup sie mit ein. Danach aktualisiert sich Etikettomat selbst.\n\n"
            "Windows SmartScreen kann beim ersten Start des Setups warnen, weil es keine kostenpflichtige "
            "Code-Signatur trägt: „Weitere Informationen“ → „Trotzdem ausführen“. Updates laufen ohne diese "
            "Warnung.\n\n### Echtheit prüfen\n\nSetup und `update.json` sind mit demselben SSH-Schlüssel "
            "signiert wie alle Commits und Tags ([allowed_signers]"
            f"({updater.REPO_URL}/raw/branch/main/allowed_signers)); Etikettomat prüft das vor jedem Update "
            "selbst. Von Hand, in PowerShell im Download-Ordner:\n\n"
            f'    cmd /c "ssh-keygen -Y verify -f allowed_signers -I {SIGNER} -n file -s {setup_name}.sig < '
            f'{setup_name}"\n\n'
            f"Erwartet: `Good \"file\" signature for {SIGNER}`. SHA-256 des Setups: `{sha}`")
    if args.probe:
        log("Probe fertig – nichts veröffentlicht. Dateien in dist\\")
        return

    if not args.nur_hochladen:
        notes_file = os.path.join(ROOT, "build", "tag-notes.txt")
        with open(notes_file, "w", encoding="utf-8") as f:
            f.write(f"Etikettomat {v}\n\n{notes}\n")
        git("tag", "-s", "--cleanup=whitespace", tag, "-F", notes_file)   # "### Neu" bleibt stehen
        log(f"Tag {tag} signiert")
        for attempt in (1, 2):
            r = subprocess.run(["git", "push", "origin", "main", "--follow-tags"], cwd=ROOT)
            if r.returncode == 0:
                break
            if attempt == 2:
                raise SystemExit("Push gescheitert")
            log("Push gescheitert – zweiter Versuch")
            time.sleep(3)

    rel = api("GET", f"/releases/tags/{tag}", tok, ok=(200, 404))
    if not rel:
        rel = api("POST", "/releases", tok, {"tag_name": tag, "name": f"Etikettomat {v}", "body": body,
                                             "draft": True, "prerelease": False})
        log(f"Release-Entwurf angelegt (id {rel['id']})")
    for a in rel.get("assets") or []:
        if a["name"] in {os.path.basename(f) for f in files}:
            api("DELETE", f"/releases/{rel['id']}/assets/{a['id']}", tok)
    for f in files:
        upload(rel["id"], f, tok)
    api("PATCH", f"/releases/{rel['id']}", tok, {"draft": False, "body": body, "name": f"Etikettomat {v}"})
    log(f"veröffentlicht: {updater.REPO_URL}/releases/tag/{tag}")
    try:
        verify_public(v)
    except Exception as e:                          # z. B. Repository (noch) privat
        log(f"Öffentliche Prüfung nicht möglich: {e}")


if __name__ == "__main__":
    main()
