"""Release-Runner: Windows-Build eines Tags aus dem GitHub-Spiegel holen, prüfen, signieren, veröffentlichen.

  python tools/ci_release.py veroeffentlichen v0.4.1   .gitea/workflows/release.yml beim Tag-Push (Home-Lab)
  python tools/ci_release.py veroeffentlichen main     dieselbe Datei von Hand auf einem Zweig: Probe, nichts
                                                       veröffentlichen
  python tools/ci_release.py pruefe-build dist v0.4.1  .github/workflows/build.yml: Build passt zum Tag

Umgebung (release.yml): SPIEGEL_REPO (GitHub-Spiegel, z. B. name/labeldrop), SPIEGEL_TOKEN (GitHub-Token, liest
die Build-Ergebnisse), RELEASE_SIGNING_KEY (privater Ed25519-Schlüssel, OpenSSH-Text base64-kodiert in EINER Zeile –
nur im Speicher, nie als Datei), GITEA_TOKEN (automatisch, legt das Release an).

Schlüsselwechsel: Vertraut die Vorversion dem Release-Schlüssel noch nicht, bliebe sie mit einer Signatur, die sie
nicht kennt, für immer stehen. Dann bleibt das Release ein Entwurf, bis update.json auf dem Entwicklungs-PC mit
einem Schlüssel gegengezeichnet ist, dem sie vertraut (tools/release.py --gegenzeichnen) – siehe docs/RELEASE.md.
"""
import argparse
import ast
import base64
import datetime
import hashlib
import io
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
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from labeldrop import sshsig, updater  # noqa: E402

GITHUB_API = "https://api.github.com"
WORKFLOW = "build.yml"
ARTIFACT = "labeldrop-build"
IMAGES_ARTIFACT = "setup-bilder"                           # Job setupbilder in build.yml – die Probe bringt sie mit
IMAGES_DIR = "setup-bilder"                                # relativ zum Arbeitsordner; release.yml lädt ihn hoch
IMAGE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,80}\.png")
MAX_IMAGE_BYTES = 8 * 1024 * 1024
TAG = re.compile(r"v(\d+\.\d+\.\d+)")
WAIT_MINUTES = 75
POLL_SECONDS = 30
MAX_ZIP_BYTES = 600 * 1024 * 1024


def log(msg):
    print(f"[ci-release] {msg}", flush=True)


def fail(msg):
    raise SystemExit(f"[ci-release] FEHLER: {msg}")


# ---------------------------------------------------------------------------------------------- Build prüfen
def find_build(folder, version):
    """Setup und update.json im (ausgepackten) Build suchen und gegeneinander prüfen -> (setup, manifest, Daten)."""
    name = f"Labeldrop-Setup-{version}.exe"
    found = {}
    for d, _, files in os.walk(folder):
        for f in files:
            if f in (name, "update.json"):
                if f in found:
                    fail(f"{f} kommt im Build zweimal vor")
                found[f] = os.path.join(d, f)
    for f in (name, "update.json"):
        if f not in found:
            others = sorted(f for _, _, fs in os.walk(folder) for f in fs)
            fail(f"{f} fehlt im Build (gefunden: {', '.join(others) or 'nichts'})")
    setup, manifest = found[name], found["update.json"]
    with open(manifest, "rb") as m:
        raw = m.read()
    try:
        man = json.loads(raw)
    except ValueError:
        fail("update.json ist kein JSON")
    size, digest = os.path.getsize(setup), _sha256(setup)
    expect = {"app": "Labeldrop", "version": version, "file": name, "size": size, "sha256": digest}
    wrong = {k: (man.get(k), v) for k, v in expect.items() if man.get(k) != v}
    if wrong:
        fail("update.json passt nicht zum Setup: " + "; ".join(f"{k} {a!r} statt {b!r}" for k, (a, b) in wrong.items()))
    if not 0 < size <= updater.MAX_SETUP_BYTES:
        fail(f"Setup unplausibel groß: {size} Bytes")
    return setup, manifest, man


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def code_version(ref="HEAD"):
    src = git("show", f"{ref}:labeldrop/__init__.py")
    return re.search(r'^__version__\s*=\s*"([^"]+)"', src, re.M).group(1)


# ---------------------------------------------------------------------------------------------- Git
def git(*args, check=True):
    r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    if check and r.returncode:
        fail(f"git {' '.join(args)}: {r.stderr.strip()}")
    return r.stdout if r.returncode == 0 else None


def trusted_keys_at(ref):
    """TRUSTED_KEYS im Programm von `ref` (None: diese Version hat noch kein Auto-Update).
    Bis 0.4.x hieß das Paket etikettomat."""
    for path in ("labeldrop/updater.py", "etikettomat/updater.py"):
        src = git("show", f"{ref}:{path}", check=False)
        if src is not None:
            break
    else:
        return None
    m = re.search(r"^TRUSTED_KEYS\s*=\s*(\[.*?\])", src, re.M | re.S)
    if not m:
        return None
    return [" ".join(k.split()[:2]) for k in ast.literal_eval(m.group(1))]


def signers():
    """allowed_signers: [(Kennung, Namensräume, 'ssh-ed25519 AAAA…')]"""
    out = []
    with open(os.path.join(ROOT, "allowed_signers"), encoding="ascii") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            m = re.fullmatch(r'(\S+)\s+namespaces="([^"]+)"\s+(ssh-ed25519\s+\S+).*', line)
            if not m:
                fail(f"allowed_signers: Zeile nicht lesbar: {line[:60]}")
            out.append((m.group(1), m.group(2).split(","), m.group(3)))
    return out


def principal_of(public_key):
    for who, spaces, key in signers():
        if key == public_key:
            return who, spaces
    fail("Der Release-Schlüssel steht nicht in allowed_signers – siehe docs/RELEASE.md „Schlüssel“")


# ---------------------------------------------------------------------------------------------- GitHub-Spiegel
class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def github(path, token, raw=False):
    req = urllib.request.Request(GITHUB_API + path, headers={
        "Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "Labeldrop-Release"})
    opener = urllib.request.build_opener(_NoRedirect)
    try:
        with opener.open(req, timeout=120) as r:
            data = r.read()
    except urllib.error.HTTPError as e:
        if raw and e.code in (301, 302, 303, 307, 308) and e.headers.get("Location"):
            # Download liegt woanders (vorab signierte Adresse): ohne GitHub-Token dorthin
            loc = urllib.request.Request(e.headers["Location"], headers={"User-Agent": "Labeldrop-Release"})
            with urllib.request.urlopen(loc, timeout=600) as r:
                data = r.read(MAX_ZIP_BYTES + 1)
            if len(data) > MAX_ZIP_BYTES:
                fail("Build-Archiv zu groß")
            return data
        detail = e.read()[:300].decode("utf-8", "replace")
        if e.code in (401, 403):
            fail(f"GitHub {path}: HTTP {e.code} – SPIEGEL_TOKEN abgelaufen oder ohne Recht „Actions: Lesen“? {detail}")
        fail(f"GitHub {path}: HTTP {e.code} {detail}")
    return data if raw else json.loads(data)


def wait_for_build(repo, token, sha, ref_name):
    """Wartet auf den Lauf von build.yml für genau diesen Commit, ausgelöst vom Push dieses Tags/Zweigs."""
    log(f"warte auf den Windows-Build im Spiegel {repo} für {ref_name} ({sha[:10]}) …")
    deadline = time.monotonic() + WAIT_MINUTES * 60
    last = None
    while True:
        runs = github(f"/repos/{repo}/actions/workflows/{WORKFLOW}/runs?head_sha={sha}&per_page=30", token)
        cand = [r for r in runs.get("workflow_runs", [])
                if r.get("head_sha") == sha and r.get("head_branch") == ref_name and r.get("event") == "push"
                and r.get("path", "").endswith(f"/{WORKFLOW}")]
        cand.sort(key=lambda r: r.get("run_attempt", 1) * 10**12 + r.get("id", 0), reverse=True)
        run = cand[0] if cand else None
        state = (run.get("status"), run.get("conclusion")) if run else ("fehlt", None)
        if state != last:
            log(f"  Windows-Build: {state[0]}{' / ' + state[1] if state[1] else ''}"
                + (f" – {run['html_url']}" if run else " (Push-Spiegel noch nicht da?)"))
            last = state
        if run and run.get("status") == "completed":
            if run.get("conclusion") != "success":
                fail(f"Windows-Build nicht erfolgreich ({run.get('conclusion')}): {run['html_url']}")
            return run
        if time.monotonic() > deadline:
            fail(f"nach {WAIT_MINUTES} min kein fertiger Windows-Build für {sha[:10]} – Push-Spiegel in Gitea "
                 "prüfen (Einstellungen → Spiegel; Token abgelaufen?)")
        time.sleep(POLL_SECONDS)


def download_build(repo, token, run, dest):
    arts = github(f"/repos/{repo}/actions/runs/{run['id']}/artifacts?per_page=50", token).get("artifacts", [])
    art = next((a for a in arts if a.get("name") == ARTIFACT and not a.get("expired")), None)
    if not art:
        fail(f"Build-Ergebnis „{ARTIFACT}“ fehlt im Lauf {run['html_url']}")
    data = github(f"/repos/{repo}/actions/artifacts/{art['id']}/zip", token, raw=True)
    if art.get("digest"):                                  # GitHub nennt die Prüfsumme des Archivs
        algo, _, want = art["digest"].partition(":")
        if algo == "sha256" and hashlib.sha256(data).hexdigest() != want:
            fail("Build-Archiv beschädigt (Prüfsumme passt nicht)")
    extract(data, dest)
    log(f"Build geladen: {len(data) / 1e6:.1f} MB aus {run['html_url']}")


def extract(data, dest):
    """Nur gewöhnliche Dateien, keine Pfade außerhalb von dest."""
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for info in z.infolist():
            name = info.filename.replace("\\", "/")
            if info.is_dir():
                continue
            parts = [p for p in name.split("/") if p not in ("", ".")]
            if not parts or ".." in parts or ":" in name or name.startswith("/"):
                fail(f"verdächtiger Name im Build-Archiv: {name!r}")
            target = os.path.join(dest, *parts)
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with z.open(info) as src, open(target, "wb") as out:
                out.write(src.read())


def extract_images(data, dest):
    """Bildschirmfotos aus dem Archiv: nur PNG-Dateien mit schlichtem Namen, flach in dest, je höchstens 8 MB.
    -> Anzahl"""
    n = 0
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for info in z.infolist():
            name = info.filename.replace("\\", "/").rsplit("/", 1)[-1]
            if info.is_dir() or info.file_size > MAX_IMAGE_BYTES or not IMAGE_NAME.fullmatch(name):
                continue
            with z.open(info) as src:
                png = src.read(MAX_IMAGE_BYTES + 1)
            if len(png) > MAX_IMAGE_BYTES or not png.startswith(b"\x89PNG\r\n\x1a\n"):
                continue
            os.makedirs(dest, exist_ok=True)
            with open(os.path.join(dest, name), "wb") as out:
                out.write(png)
            n += 1
    return n


def download_images(repo, token, run, dest):
    """Probe: Bildschirmfotos des Setup-Assistenten aus dem Windows-Build mitnehmen – fehlen sie, ist das kein Fehler."""
    try:
        arts = github(f"/repos/{repo}/actions/runs/{run['id']}/artifacts?per_page=50", token).get("artifacts", [])
        art = next((a for a in arts if a.get("name") == IMAGES_ARTIFACT and not a.get("expired")), None)
        if not art:
            log("Bildschirmfotos des Setups: keine im Lauf")
            return 0
        n = extract_images(github(f"/repos/{repo}/actions/artifacts/{art['id']}/zip", token, raw=True), dest)
    except (SystemExit, OSError, ValueError, zipfile.BadZipFile) as e:
        log(f"Bildschirmfotos des Setups nicht geladen: {e}")
        return 0
    log(f"Bildschirmfotos des Setups: {n} nach {dest}/ (Artefakt „{IMAGES_ARTIFACT}“ dieses Laufs)")
    return n


def check_github_token(repo, token, warn_days=30):
    """SPIEGEL_TOKEN prüfen: Darf er mehr als den Spiegel? Wann läuft er ab? Nur Hinweise – ein Fehler hier hält
    nichts auf. Namen anderer Repositories kommen nie ins (öffentliche) Protokoll, nur ihre Zahl.
    -> (weitere Repositories mit Zugriff oder None, wenn nicht feststellbar; Tage bis zum Ablauf oder None) | None"""
    def call(path):
        req = urllib.request.Request(GITHUB_API + path, headers={
            "Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "Labeldrop-Release"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.status, json.loads(r.read() or b"null"), r.headers
        except urllib.error.HTTPError as e:
            return e.code, None, e.headers

    try:
        status, repos, headers = call("/user/repos?per_page=100")
        if status != 200 or not isinstance(repos, list):
            raise ValueError(f"HTTP {status}")
        others = [r for r in repos if str(r.get("full_name", "")).lower() != repo.lower()]
        private = sum(1 for r in others if r.get("private"))
        # Öffentliche Repositories zeigt GitHub jedem Token, lesen darf sie jedes. Ob er dort mehr darf, zeigt eine
        # Abfrage, die Zugriff auf das Repository selbst verlangt – nur lesend, mit dem Spiegel als Gegenprobe.
        public = [r for r in others if not r.get("private")]
        writable = [r for r in public if (r.get("permissions") or {}).get("push")]
        broad = False
        if writable:
            own = call(f"/repos/{repo}/collaborators?per_page=1")[0]
            other = call(f"/repos/{writable[0]['full_name']}/collaborators?per_page=1")[0]
            broad = (other == 200) if own == 200 else None
    except (OSError, ValueError, AttributeError, KeyError, TypeError) as e:
        log(f"SPIEGEL_TOKEN: Prüfung nicht möglich ({e if isinstance(e, ValueError) else type(e).__name__})")
        return None
    reach = None if broad is None else private + (len(public) if broad else 0)
    if reach:
        log(f"WARNUNG: SPIEGEL_TOKEN reicht über den Spiegel hinaus ({reach} weitere Repositories) – auf GitHub unter "
            "Settings → Developer settings → Fine-grained tokens nur den Spiegel freigeben („Only select repositories“)")
    elif reach is None:
        log(f"SPIEGEL_TOKEN: Umfang nicht feststellbar (Gegenprobe am Spiegel ohne Ergebnis) – {private} private, "
            f"{len(public)} öffentliche Repositories sichtbar")
    else:
        log(f"SPIEGEL_TOKEN: Zugriff nur auf den Spiegel {repo}"
            + (f" (dazu {len(public)} öffentliche Repositories nur lesend, wie für jedes Token)" if public else ""))
    days = None
    expires = (headers.get("github-authentication-token-expiration") or "").strip()
    if expires:
        try:
            when = datetime.datetime.strptime(re.sub(r" UTC$", " +0000", expires), "%Y-%m-%d %H:%M:%S %z")
            days = (when - datetime.datetime.now(datetime.timezone.utc)).days
        except ValueError:
            pass
        soon = days is not None and days < warn_days
        log(f"{'WARNUNG: ' if soon else ''}SPIEGEL_TOKEN läuft ab: {expires}"
            + (f" (in {days} Tagen) – rechtzeitig erneuern: docs/RELEASE.md" if soon else ""))
    else:
        log("SPIEGEL_TOKEN: ohne Ablaufdatum")
    return reach, days


# ---------------------------------------------------------------------------------------------- Signieren
def signing_key(value):
    """Secret RELEASE_SIGNING_KEY -> privater Schlüssel (OpenSSH-Text). Das Secret muss EINE Zeile sein: der
    OpenSSH-Text base64-kodiert. Mehrzeilige Secrets schwärzt der Gitea-Runner nicht – er zeigt die Umgebung des
    Schritts mit \\n im Protokoll, und das ist bei einem öffentlichen Repository öffentlich (so am 13.12.2026
    geschehen). Ein mehrzeiliges Secret ist deshalb schon offengelegt, wenn dieses Skript startet."""
    value = value.strip()
    if "\n" in value or "BEGIN" in value:
        fail("Secret RELEASE_SIGNING_KEY ist mehrzeilig – der Runner hat es ungeschwärzt ins Protokoll geschrieben. "
             "Den Schlüssel als offengelegt behandeln: Protokoll dieses Laufs löschen, neuen Schlüssel erzeugen und "
             "als EINE Zeile (base64) hinterlegen, alten aus TRUSTED_KEYS und allowed_signers entfernen – "
             "docs/RELEASE.md, „Schlüssel“")
    try:
        text = base64.b64decode(value, validate=True).decode("ascii")
    except ValueError:
        fail("Secret RELEASE_SIGNING_KEY ist kein base64 – docs/RELEASE.md, „Schlüssel“")
    if "-----BEGIN OPENSSH PRIVATE KEY-----" not in text:
        fail("Secret RELEASE_SIGNING_KEY enthält keinen OpenSSH-Schlüssel – docs/RELEASE.md, „Schlüssel“")
    return text


def sign_build(setup, manifest, key_text):
    """Signiert Setup (Namensraum file) und update.json (etikettomat-update), prüft beides gegen TRUSTED_KEYS dieses
    Stands -> öffentlicher Schlüssel."""
    public = sshsig.public_key_of(key_text)
    if public not in updater.TRUSTED_KEYS:
        fail("Der Release-Schlüssel steht nicht in labeldrop/updater.py TRUSTED_KEYS – siehe docs/RELEASE.md")
    _, spaces = principal_of(public)
    for path, ns in ((setup, "file"), (manifest, updater.NAMESPACE)):
        if ns not in spaces:
            fail(f"allowed_signers: Release-Schlüssel ohne Namensraum {ns}")
        with open(path, "rb") as f:
            data = f.read()
        sig = sshsig.sign(data, key_text, ns)
        sshsig.verify(data, sig, ns, updater.TRUSTED_KEYS)
        with open(path + ".sig", "w", encoding="ascii", newline="\n") as f:
            f.write(sig)
        log(f"signiert und geprüft: {os.path.basename(path)}.sig ({ns})")
    return public


def previous_release(version):
    """Neueste veröffentlichte Version vor `version` (Tag) oder None."""
    req = urllib.request.Request(updater.API_URL.rsplit("/", 1)[0] + "?limit=50&draft=false&pre-release=false",
                                 headers={"User-Agent": "Labeldrop-Release"})
    with urllib.request.urlopen(req, timeout=60) as r:
        rels = json.loads(r.read())
    older = []
    for rel in rels:
        m = TAG.fullmatch(rel.get("tag_name", ""))
        if m and not rel.get("draft") and not rel.get("prerelease") and \
                updater.parse_version(m.group(1)) < updater.parse_version(version):
            older.append((updater.parse_version(m.group(1)), rel["tag_name"]))
    return max(older)[1] if older else None


def transition_needed(version, public):
    """Vertraut die Vorversion dem Release-Schlüssel nicht? -> (True, Vorversion) – dann nur als Entwurf."""
    prev = previous_release(version)
    if not prev:
        return False, None
    keys = trusted_keys_at(prev)
    if keys is None:                                       # Vorversion ohne Auto-Update: niemand bleibt hängen
        return False, prev
    return public not in keys, prev


# ---------------------------------------------------------------------------------------------- Ablauf
def publish(tag, probe):
    import release                                         # tools/release.py: Gitea-API, Release-Text, Prüfung

    repo, gh_token = os.environ.get("SPIEGEL_REPO", "").strip(), os.environ.get("SPIEGEL_TOKEN", "").strip()
    key_secret = os.environ.get("RELEASE_SIGNING_KEY", "").strip()
    gitea_token = os.environ.get("GITEA_TOKEN", "").strip()
    missing = [n for n, v in (("Variable SPIEGEL_REPO", repo), ("Secret SPIEGEL_TOKEN", gh_token),
                              ("Secret RELEASE_SIGNING_KEY", key_secret)) if not v]
    if not probe and not gitea_token:
        missing.append("GITEA_TOKEN")
    if missing:
        fail(f"es fehlt: {', '.join(missing)} – Einrichtung siehe docs/RELEASE.md")
    key_text = signing_key(key_secret)                     # vor allem anderen: mehrzeilig = offengelegt, sofort melden
    check_github_token(repo, gh_token)
    if gitea_token:                                        # zur Diagnose: darf der Job-Token Releases anlegen?
        perms = (release.api("GET", "", gitea_token) or {}).get("permissions") or {}
        log(f"GITEA_TOKEN: Rechte im Repository {perms or 'unbekannt'}")

    sha = git("rev-parse", "HEAD").strip()
    version = code_version()
    if not probe:
        m = TAG.fullmatch(tag)
        if not m or m.group(1) != version:
            fail(f"Tag {tag} passt nicht zur Version {version} in labeldrop/__init__.py")
        if git("rev-parse", f"refs/tags/{tag}^{{commit}}").strip() != sha:
            fail(f"ausgecheckter Stand {sha[:10]} ist nicht der Commit von {tag}")
        release.changelog_section(version)                 # bricht ab, wenn der Abschnitt fehlt
    log(f"Labeldrop {version} ({'Probe auf ' + tag if probe else 'Release ' + tag}), Commit {sha[:10]}")

    run = wait_for_build(repo, gh_token, sha, tag)
    work = tempfile.mkdtemp(prefix="labeldrop-release-")
    download_build(repo, gh_token, run, os.path.join(work, "build"))
    setup, manifest, man = find_build(os.path.join(work, "build"), version)
    log(f"Build geprüft: {man['file']} {man['size']} Bytes, SHA-256 {man['sha256']}")
    public = sign_build(setup, manifest, key_text)
    principal, _ = principal_of(public)
    hold, prev = transition_needed(version, public)
    if hold:
        log(f"Schlüsselwechsel: {prev} kennt den Release-Schlüssel noch nicht – das Release bleibt ein Entwurf, bis "
            "update.json gegengezeichnet ist (tools/release.py --gegenzeichnen)")
    if probe:
        download_images(repo, gh_token, run, IMAGES_DIR)
        log("Probe fertig: Build geladen, geprüft und signiert – nichts veröffentlicht")
        return

    files = [setup, setup + ".sig", manifest, manifest + ".sig"]
    body = release.release_body(version, release.changelog_section(version), man["file"], man["sha256"], principal,
                                build_url=run["html_url"], mirror=repo)
    rel = release.api("GET", f"/releases/tags/{tag}", gitea_token, ok=(200, 404))
    if rel and not rel.get("draft"):                       # z. B. auf dem Notweg tools/release.py --lokal
        log(f"Release {tag} ist schon veröffentlicht – nichts geändert")
        return
    if not rel:
        rel = release.api("POST", "/releases", gitea_token, {"tag_name": tag, "name": f"Labeldrop {version}",
                                                             "body": body, "draft": True, "prerelease": False})
        log(f"Release-Entwurf angelegt (id {rel['id']})")
    names = {os.path.basename(f) for f in files}
    for a in rel.get("assets") or []:
        if a["name"] in names:
            release.api("DELETE", f"/releases/{rel['id']}/assets/{a['id']}", gitea_token)
    for f in files:
        release.upload(rel["id"], f, gitea_token)
    if hold:
        release.api("PATCH", f"/releases/{rel['id']}", gitea_token, {"body": body, "name": f"Labeldrop {version}"})
        log(f"Entwurf bereit: {updater.REPO_URL}/releases – jetzt auf dem Entwicklungs-PC: "
            "tools\\release.py --gegenzeichnen")
        return
    release.api("PATCH", f"/releases/{rel['id']}", gitea_token,
                {"draft": False, "body": body, "name": f"Labeldrop {version}"})
    log(f"veröffentlicht: {updater.REPO_URL}/releases/tag/{tag}")
    release.verify_public(version)


def main():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("veroeffentlichen", help="Release-Runner (Gitea)")
    p.add_argument("ref", help="Tag vX.Y.Z – oder ein Zweig: Probe")
    p = sub.add_parser("pruefe-build", help="im GitHub-Build: passt dist/ zum Tag?")
    p.add_argument("ordner")
    p.add_argument("tag")
    args = ap.parse_args()
    if args.cmd == "pruefe-build":
        m = TAG.fullmatch(args.tag)
        if not m:
            fail(f"kein Versions-Tag: {args.tag}")
        if code_version() != m.group(1):
            fail(f"Tag {args.tag} passt nicht zur Version {code_version()} in labeldrop/__init__.py")
        setup, _, man = find_build(args.ordner, m.group(1))
        log(f"Build passt zu {args.tag}: {man['file']} {man['size']} Bytes, SHA-256 {man['sha256']}")
        return
    probe = not (TAG.fullmatch(args.ref) and git("rev-parse", "-q", "--verify", f"refs/tags/{args.ref}", check=False))
    publish(args.ref, probe)


if __name__ == "__main__":
    main()
