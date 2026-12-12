"""Veröffentlicht eine neue Version. Gebaut, getestet, signiert und hochgeladen wird auf den Runnern (docs/RELEASE.md):

  .venv\\Scripts\\python.exe tools\\release.py                  Prüfungen, Tests, signierter Tag, Push – dann auf das
                                                            Release der Runner warten und es öffentlich prüfen
  .venv\\Scripts\\python.exe tools\\release.py --gegenzeichnen  Entwurf nach einem Schlüsselwechsel mit dem eigenen
                                                            Schlüssel gegenzeichnen und veröffentlichen
  .venv\\Scripts\\python.exe tools\\release.py --lokal          Notweg ohne Runner: alles auf diesem PC (Inno Setup,
                                                            eigener Signaturschlüssel)
  .venv\\Scripts\\python.exe tools\\release.py --probe          nur prüfen, testen und lokal bauen

Vorher: Version in etikettomat/__init__.py erhöht, Abschnitt "## [X.Y.Z] – Datum" in CHANGELOG.md, alles committet
(Zweig main, Arbeitsbaum sauber). Gitea-Token (nur für Entwürfe, --gegenzeichnen und --lokal) einmalig hinterlegen:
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


def release_body(v, notes, setup_name, sha, signer, build_url=None, mirror=None):
    """Text der Release-Seite: Changelog-Abschnitt, Installation, Echtheit prüfen (ssh-keygen), Herkunft."""
    text = (f"{notes}\n\n### Installation\n\n**{setup_name}** herunterladen und ausführen – installiert für den "
            "angemeldeten Benutzer, ohne Administratorrechte. Fehlt die Microsoft Edge WebView2 Runtime (unter "
            "Windows 11 immer da), richtet das Setup sie mit ein. Danach aktualisiert sich Etikettomat selbst.\n\n"
            "Windows SmartScreen kann beim ersten Start des Setups warnen, weil es keine kostenpflichtige "
            "Code-Signatur trägt: „Weitere Informationen“ → „Trotzdem ausführen“. Updates laufen ohne diese "
            "Warnung.\n\n### Echtheit prüfen\n\nSetup und `update.json` sind mit einem der Schlüssel in "
            f"[allowed_signers]({updater.REPO_URL}/raw/branch/main/allowed_signers) signiert; Etikettomat prüft das "
            "vor jedem Update selbst. Von Hand, in PowerShell im Download-Ordner (mit `allowed_signers`):\n\n"
            f'    cmd /c "ssh-keygen -Y verify -f allowed_signers -I {signer} -n file -s {setup_name}.sig < '
            f'{setup_name}"\n\n'
            f"Erwartet: `Good \"file\" signature for {signer}`. SHA-256 des Setups: `{sha}`")
    if build_url:
        text += (f"\n\n### Herkunft\n\nGebaut und getestet auf GitHub Actions – Windows Server 2025, Installation "
                 f"geprüft auf Windows Server 2022 und 2025: [Build-Protokoll]({build_url}). Herkunftsnachweis "
                 f"(GitHub CLI): `gh attestation verify {setup_name} --repo {mirror}`")
    return text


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


CI_SIGNER = "etikettomat-release"                          # Kennung des Release-Schlüssels der Runner
WAIT_MINUTES = 100


def checks(v, tag):
    if git("rev-parse", "--abbrev-ref", "HEAD") != "main":
        raise SystemExit("Release nur vom Zweig main")
    if git("status", "--porcelain", "--untracked-files=no"):
        raise SystemExit("Arbeitsbaum nicht sauber – erst committen")
    if git("tag", "-l", tag) or git("ls-remote", "--tags", "origin", f"refs/tags/{tag}", check=False):
        raise SystemExit(f"Tag {tag} gibt es schon – Version erhöhen (oder --gegenzeichnen/--nur-hochladen)")


def tag_and_push(v, notes):
    notes_file = os.path.join(ROOT, "build", "tag-notes.txt")
    os.makedirs(os.path.dirname(notes_file), exist_ok=True)
    with open(notes_file, "w", encoding="utf-8") as f:
        f.write(f"Etikettomat {v}\n\n{notes}\n")
    git("tag", "-s", "--cleanup=whitespace", f"v{v}", "-F", notes_file)   # "### Neu" bleibt stehen
    log(f"Tag v{v} signiert")
    for attempt in (1, 2):
        r = subprocess.run(["git", "push", "origin", "main", "--follow-tags"], cwd=ROOT)
        if r.returncode == 0:
            return
        if attempt == 2:
            raise SystemExit("Push gescheitert")
        log("Push gescheitert – zweiter Versuch")
        time.sleep(3)


def ci_key():
    """Öffentlicher Release-Schlüssel der Runner aus allowed_signers (None: noch nicht eingerichtet)."""
    import ci_release
    return next((key for who, _, key in ci_release.signers() if who == CI_SIGNER), None)


def release_state(tag, tok):
    """-> None (gibt es nicht) oder das Release; ohne Token nur veröffentlichte."""
    if tok:
        return api("GET", f"/releases/tags/{tag}", tok, ok=(200, 404))
    req = urllib.request.Request(f"{API}/releases/tags/{tag}", headers={"User-Agent": "Etikettomat-Release"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise


def wait_for_runners(v, tag, tok, hold):
    """Wartet, bis die Runner das Release veröffentlicht haben – bei einem Schlüsselwechsel, bis der Entwurf mit
    allen vier Dateien steht."""
    want = {f"Etikettomat-Setup-{v}.exe", f"Etikettomat-Setup-{v}.exe.sig", "update.json", "update.json.sig"}
    log(f"Die Runner bauen jetzt (Fortschritt: {updater.REPO_URL}/actions) – das dauert etwa 15 Minuten …")
    deadline = time.monotonic() + WAIT_MINUTES * 60
    last = None
    while time.monotonic() < deadline:
        try:
            rel = release_state(tag, tok)
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            rel, state = None, f"Gitea nicht erreichbar ({e})"
        else:
            have = {a["name"] for a in (rel or {}).get("assets") or []}
            state = ("fehlt noch" if not rel else "veröffentlicht" if not rel.get("draft")
                     else f"Entwurf, {len(have & want)} von 4 Dateien")
        if state != last:
            log(f"  Release {tag}: {state}")
            last = state
        if rel and not rel.get("draft"):
            return rel
        if rel and hold and rel.get("draft") and want <= {a["name"] for a in rel.get("assets") or []}:
            return rel
        time.sleep(30)
    raise SystemExit(f"Nach {WAIT_MINUTES} min kein Release – Protokolle: {updater.REPO_URL}/actions")


def download_asset(asset, tok):
    req = urllib.request.Request(asset["browser_download_url"], headers={
        "Authorization": f"token {tok}", "User-Agent": "Etikettomat-Release"})
    with urllib.request.urlopen(req, timeout=600) as r:
        return r.read()


def gegenzeichnen(v, tag, tok):
    """Schlüsselwechsel: Die Vorversion kennt den Release-Schlüssel der Runner noch nicht. update.json des Entwurfs
    prüfen, mit dem eigenen Git-Signaturschlüssel (dem die Vorversion vertraut) neu signieren, veröffentlichen."""
    import build
    import ci_release
    rel = api("GET", f"/releases/tags/{tag}", tok, ok=(200, 404))
    if not rel:
        raise SystemExit(f"Kein Release {tag} – erst müssen die Runner den Entwurf anlegen")
    if not rel.get("draft"):
        raise SystemExit(f"Release {tag} ist schon veröffentlicht – nichts zu tun")
    assets = {a["name"]: a for a in rel.get("assets") or []}
    setup_name = f"Etikettomat-Setup-{v}.exe"
    missing = {setup_name, setup_name + ".sig", "update.json", "update.json.sig"} - set(assets)
    if missing:
        raise SystemExit(f"Im Entwurf fehlt noch: {', '.join(sorted(missing))}")
    log("lade den Entwurf und prüfe ihn …")
    manifest = download_asset(assets["update.json"], tok)
    setup = download_asset(assets[setup_name], tok)
    sshsig.verify(manifest, download_asset(assets["update.json.sig"], tok).decode("ascii"), updater.NAMESPACE,
                  updater.TRUSTED_KEYS)
    sshsig.verify(setup, download_asset(assets[setup_name + ".sig"], tok).decode("ascii"), "file",
                  updater.TRUSTED_KEYS)
    man = json.loads(manifest)
    import hashlib
    if (man.get("version") != v or man.get("file") != setup_name or man.get("size") != len(setup)
            or man.get("sha256") != hashlib.sha256(setup).hexdigest()):
        raise SystemExit("update.json passt nicht zum Setup im Entwurf – nichts geändert")
    prev = ci_release.previous_release(v)
    prev_keys = ci_release.trusted_keys_at(prev) if prev else None
    work = tempfile.mkdtemp(prefix="etikettomat-gegenzeichnen-")
    path = os.path.join(work, "update.json")
    with open(path, "wb") as f:
        f.write(manifest)
    build.sign(path, updater.NAMESPACE)                       # eigener Schlüssel, gegen TRUSTED_KEYS geprüft
    with open(path + ".sig", encoding="ascii") as f:
        sig = f.read()
    if prev_keys:
        sshsig.verify(manifest, sig, updater.NAMESPACE, prev_keys)
        log(f"{prev} wird das Update annehmen (Schlüssel aus ihrem TRUSTED_KEYS)")
    api("DELETE", f"/releases/{rel['id']}/assets/{assets['update.json.sig']['id']}", tok)
    upload(rel["id"], path + ".sig", tok)
    api("PATCH", f"/releases/{rel['id']}", tok, {"draft": False})
    log(f"gegengezeichnet und veröffentlicht: {updater.REPO_URL}/releases/tag/{tag}")


def lokal(v, tag, notes, args, tok):
    """Notweg ohne Runner: bauen und signieren auf diesem PC (Inno Setup, eigener Git-Signaturschlüssel)."""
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
    body = release_body(v, notes, setup_name, sha, SIGNER)
    if args.probe:
        log("Probe fertig – nichts veröffentlicht. Dateien in dist\\")
        return
    if not args.nur_hochladen:
        tag_and_push(v, notes)
    rel = api("GET", f"/releases/tags/{tag}", tok, ok=(200, 404))
    if rel and not rel.get("draft"):
        raise SystemExit(f"Release {tag} ist schon veröffentlicht (von den Runnern?) – nichts geändert")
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


def main():
    for stream in (sys.stdout, sys.stderr):           # Umleitung in Datei/Pipe: Sonderzeichen nicht abstuerzen lassen
        stream.reconfigure(errors="replace")
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--gegenzeichnen", action="store_true", help="Entwurf der Runner gegenzeichnen (Schlüsselwechsel)")
    ap.add_argument("--lokal", action="store_true", help="Notweg: auf diesem PC bauen, signieren, hochladen")
    ap.add_argument("--probe", action="store_true", help="nur prüfen, testen, lokal bauen – nichts veröffentlichen")
    ap.add_argument("--nur-hochladen", action="store_true", help="mit --lokal: Tag ist schon gepusht")
    ap.add_argument("--ohne-tests", action="store_true", help="Tests auf diesem PC überspringen")
    ap.add_argument("--nicht-warten", action="store_true", help="nach dem Push nicht auf das Release warten")
    args = ap.parse_args()

    v = version()
    tag = f"v{v}"
    notes = changelog_section(v)
    log(f"Etikettomat {v}")

    if args.gegenzeichnen:
        tok = token()
        gegenzeichnen(v, tag, tok)
        verify_public(v)
        return
    if args.lokal or args.probe:
        if not args.nur_hochladen:
            checks(v, tag)
        lokal(v, tag, notes, args, None if args.probe else token())
        if not args.probe:
            verify_public(v)
        return

    import ci_release
    checks(v, tag)
    key = ci_key()
    if not key or key not in updater.TRUSTED_KEYS:
        raise SystemExit(f"Release-Schlüssel der Runner ({CI_SIGNER}) fehlt in allowed_signers/TRUSTED_KEYS – "
                         "einrichten (docs/RELEASE.md) oder --lokal")
    hold, prev = ci_release.transition_needed(v, key)
    tok = None
    if hold:
        log(f"Schlüsselwechsel: {prev} kennt den Release-Schlüssel noch nicht – dieses Release wird gegengezeichnet")
        tok = token()
        build_cfg = subprocess.run(["git", "config", "user.signingkey"], cwd=ROOT, capture_output=True, text=True)
        if not build_cfg.stdout.strip():
            raise SystemExit("Zum Gegenzeichnen fehlt der eigene Signaturschlüssel (git config user.signingkey)")
    if not args.ohne_tests:
        run_tests()
    tag_and_push(v, notes)
    if args.nicht_warten:
        log(f"Tag gepusht – die Runner übernehmen ({updater.REPO_URL}/actions)"
            + (". Danach: tools\\release.py --gegenzeichnen" if hold else ""))
        return
    wait_for_runners(v, tag, tok, hold)
    if hold:
        gegenzeichnen(v, tag, tok)
    verify_public(v)


if __name__ == "__main__":
    main()
