"""Release-Runner (tools/ci_release.py) ohne Netz: Build prüfen, Archiv auspacken, auf den richtigen Windows-Build
warten, Download ohne GitHub-Token beim Speicherort, signieren, Schlüsselwechsel erkennen, Release-Text.
  .venv\\Scripts\\python.exe tests\\test_ci_release.py
"""
import base64
import contextlib
import datetime
import glob
import hashlib
import http.server
import io
import json
import os
import re
import sys
import tempfile
import threading
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
tmp = tempfile.mkdtemp(prefix="labeldrop_ci_")
os.environ["APPDATA"] = tmp
os.environ["LOCALAPPDATA"] = tmp

import yaml  # noqa: E402
from cryptography.hazmat.primitives import serialization  # noqa: E402
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey  # noqa: E402

import ci_release  # noqa: E402
import release  # noqa: E402
from labeldrop import sshsig, updater  # noqa: E402


def must_fail(fn, *a, text=""):
    try:
        fn(*a)
    except SystemExit as e:
        assert text in str(e), (text, str(e))
        return str(e)
    raise AssertionError(f"{fn.__name__} hätte abbrechen müssen")


def fake_build(folder, version="9.8.7", setup_bytes=b"MZ" + b"\0" * 5000, **override):
    os.makedirs(os.path.join(folder, "dist"), exist_ok=True)
    setup = os.path.join(folder, "dist", f"Labeldrop-Setup-{version}.exe")
    with open(setup, "wb") as f:
        f.write(setup_bytes)
    man = {"app": "Labeldrop", "version": version, "file": os.path.basename(setup), "size": len(setup_bytes),
           "sha256": hashlib.sha256(setup_bytes).hexdigest(), "released": "2026-12-12"}
    man.update(override)
    with open(os.path.join(folder, "dist", "update.json"), "w", encoding="utf-8") as f:
        json.dump(man, f)
    return setup


# ------------------------------------------------------------------------------ Build prüfen
d = tempfile.mkdtemp(dir=tmp)
setup = fake_build(d)
s, m, man = ci_release.find_build(d, "9.8.7")
assert s == setup and man["version"] == "9.8.7"
must_fail(ci_release.find_build, d, "9.8.8", text="fehlt im Build")
d2 = tempfile.mkdtemp(dir=tmp)
fake_build(d2, sha256="0" * 64)
must_fail(ci_release.find_build, d2, "9.8.7", text="sha256")
d3 = tempfile.mkdtemp(dir=tmp)
fake_build(d3, version="9.8.7", file="Labeldrop-Setup-9.8.6.exe")
must_fail(ci_release.find_build, d3, "9.8.7", text="file")
print("Build-Prüfung ok: Name, Version, Größe, SHA-256")

# ------------------------------------------------------------------------------ Archiv auspacken
buf = io.BytesIO()
with zipfile.ZipFile(buf, "w") as z:
    z.writestr("dist/update.json", "{}")
    z.writestr("build/selbsttest.txt", "ok")
ci_release.extract(buf.getvalue(), os.path.join(tmp, "aus"))
assert os.path.isfile(os.path.join(tmp, "aus", "dist", "update.json"))
for evil in ("../boese.txt", "/etc/boese", "C:/boese.txt", "a/../../boese.txt"):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr(evil, "x")
    must_fail(ci_release.extract, buf.getvalue(), os.path.join(tmp, "aus2"), text="verdächtig")
assert not os.path.exists(os.path.join(tmp, "boese.txt"))
print("Archiv: nur Dateien innerhalb des Zielordners")


# ------------------------------------------------------------------------------ GitHub: richtigen Lauf abwarten
SHA = "a" * 40
calls = []


def fake_github(states):
    seq = iter(states)

    def github(path, token, raw=False):
        calls.append(path)
        return {"workflow_runs": next(seq)}
    return github


def run(**kw):
    r = {"id": 7, "head_sha": SHA, "head_branch": "v9.8.7", "event": "push", "status": "completed",
         "conclusion": "success", "path": ".github/workflows/build.yml", "html_url": "https://example/run/7"}
    r.update(kw)
    return r


ci_release.POLL_SECONDS = 0
ci_release.github = fake_github([
    [],                                                                      # Spiegel noch nicht da
    [run(head_branch="main", id=5)],                                         # Lauf des Zweigs: nicht dieser
    [run(status="in_progress", conclusion=None), run(event="workflow_dispatch", id=9)],
    [run()]])
assert ci_release.wait_for_build("x/labeldrop", "t", SHA, "v9.8.7")["id"] == 7 and len(calls) == 4
ci_release.github = fake_github([[run(conclusion="failure")]])
must_fail(ci_release.wait_for_build, "x/labeldrop", "t", SHA, "v9.8.7", text="nicht erfolgreich")
ci_release.github = fake_github([[run(path=".github/workflows/anders.yml")]] * 3)
ci_release.WAIT_MINUTES = 0
must_fail(ci_release.wait_for_build, "x/labeldrop", "t", SHA, "v9.8.7", text="kein fertiger Windows-Build")
print("Windows-Build: nur der Push-Lauf dieses Tags und Commits, Fehlschlag bricht ab")


# ------------------------------------------------------------------------------ Download: Token nicht beim Speicherort
class Handler(http.server.BaseHTTPRequestHandler):
    seen = []

    def log_message(self, *a):
        pass

    def do_GET(self):
        Handler.seen.append((self.path, self.headers.get("Authorization")))
        if self.path.startswith("/repos/"):
            self.send_response(302)
            self.send_header("Location", f"http://127.0.0.1:{srv.server_port}/blob?sig=abc")
            self.end_headers()
        else:
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"ZIPDATEN")


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
threading.Thread(target=srv.serve_forever, daemon=True).start()
import importlib  # noqa: E402
ci_release = importlib.reload(ci_release)
ci_release.GITHUB_API = f"http://127.0.0.1:{srv.server_port}"
assert ci_release.github("/repos/x/labeldrop/actions/artifacts/1/zip", "GEHEIM", raw=True) == b"ZIPDATEN"
assert Handler.seen == [("/repos/x/labeldrop/actions/artifacts/1/zip", "Bearer GEHEIM"), ("/blob?sig=abc", None)]
srv.shutdown()
print("Download: GitHub-Token nur an GitHub, nicht an den Speicherort")

# SPIEGEL_TOKEN-Prüfung: nur der Spiegel? Ablaufdatum? Namen anderer Repositories nie ins (öffentliche) Protokoll.
class TokenInfo(http.server.BaseHTTPRequestHandler):
    repos, expires, granted = [], None, set()      # granted: Repositories, die das Token selbst freigibt

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/user/repos":
            body, code = json.dumps(TokenInfo.repos).encode(), 200
        elif path.endswith("/collaborators"):
            name = path[len("/repos/"):-len("/collaborators")].lower()
            code = 200 if name in TokenInfo.granted else 403
            body = b"[]" if code == 200 else b'{"message": "Resource not accessible by personal access token"}'
        else:
            body, code = b"{}", 404
        self.send_response(code)
        if TokenInfo.expires:
            self.send_header("github-authentication-token-expiration", TokenInfo.expires)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


def repo_entry(name, private=False, push=True):
    return {"full_name": name, "private": private, "permissions": {"admin": push, "push": push, "pull": True}}


def token_check(repos, granted, expires):
    TokenInfo.repos, TokenInfo.granted, TokenInfo.expires = repos, {g.lower() for g in granted}, expires
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        result = ci_release.check_github_token("robotter112/Labeldrop", "T")
    assert "geheim" not in out.getvalue() and "fremd" not in out.getvalue(), out.getvalue()
    return result, out.getvalue()


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), TokenInfo)
threading.Thread(target=srv.serve_forever, daemon=True).start()
ci_release.GITHUB_API = f"http://127.0.0.1:{srv.server_port}"
now = datetime.datetime.now(datetime.timezone.utc)
in90 = (now + datetime.timedelta(days=90)).strftime("%Y-%m-%d %H:%M:%S %z")
mirror = repo_entry("Robotter112/Labeldrop")
# 1) nur der Spiegel, Ablauf in 90 Tagen (GitHub schreibt auch „UTC“ statt +0000)
(reach, days), text = token_check([mirror], {"robotter112/Labeldrop"}, in90)
assert reach == 0 and days in (89, 90) and "nur auf den Spiegel" in text and "WARNUNG" not in text, text
(reach, days), text = token_check([mirror], {"robotter112/Labeldrop"},
                                  (now + datetime.timedelta(days=90)).strftime("%Y-%m-%d %H:%M:%S UTC"))
assert days in (89, 90), text
# 2) „Only select repositories“: eigene öffentliche Repositories sichtbar, aber ohne Zugriff – kein Alarm
public = [repo_entry(f"robotter112/geheim-{i}") for i in range(11)] + [repo_entry("fremd/projekt", push=False)]
(reach, days), text = token_check([mirror] + public, {"robotter112/Labeldrop"}, None)
assert reach == 0 and days is None and "12 öffentliche" in text and "WARNUNG" not in text, text
assert "ohne Ablaufdatum" in text, text
# 3) „All repositories“: auch die anderen öffentlichen sind freigegeben – Warnung, nur mit Zahl
(reach, _), text = token_check([mirror] + public, {"robotter112/Labeldrop", "robotter112/geheim-0"}, None)
assert reach == 12 and text.count("WARNUNG") == 1 and "12 weitere" in text, text
# 4) ein privates Repository außer dem Spiegel ist immer zu viel; Ablauf in 5 Tagen warnt
in5 = (now + datetime.timedelta(days=5, hours=1)).strftime("%Y-%m-%d %H:%M:%S %z")
(reach, days), text = token_check([mirror, repo_entry("robotter112/geheim-privat", private=True)],
                                  {"robotter112/Labeldrop"}, in5)
assert reach == 1 and days == 5 and text.count("WARNUNG") == 2 and "1 weitere" in text, text
# 5) Gegenprobe am Spiegel scheitert: nicht feststellbar statt falscher Entwarnung
(reach, _), text = token_check([mirror] + public, set(), None)
assert reach is None and "nicht feststellbar" in text and "WARNUNG" not in text, text
srv.shutdown()
ci_release.GITHUB_API = "http://127.0.0.1:9"                       # nicht erreichbar: nur ein Hinweis, kein Abbruch
with contextlib.redirect_stdout(io.StringIO()):
    assert ci_release.check_github_token("robotter112/Labeldrop", "T") is None
print("SPIEGEL_TOKEN-Prüfung: nur Spiegel / alle Repositories / privat / Ablauf – ohne fremde Namen im Protokoll")

# ------------------------------------------------------------------------------ Signieren mit dem Release-Schlüssel
key = Ed25519PrivateKey.generate()
priv = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.OpenSSH,
                         serialization.NoEncryption()).decode()
pub = sshsig.public_key_of(priv)
d = tempfile.mkdtemp(dir=tmp)
setup = fake_build(d)
_, manifest, _ = ci_release.find_build(d, "9.8.7")
must_fail(ci_release.sign_build, setup, manifest, priv, text="TRUSTED_KEYS")    # fremder Schlüssel: nie signieren
updater.TRUSTED_KEYS.append(pub)
ci_release.signers = lambda: [("labeldrop-release", ["file", updater.NAMESPACE], pub)]
assert ci_release.sign_build(setup, manifest, priv) == pub
for path, ns in ((setup, "file"), (manifest, updater.NAMESPACE)):
    with open(path, "rb") as f, open(path + ".sig", encoding="ascii") as s:
        assert sshsig.verify(f.read(), s.read(), ns, [pub]) == pub
ci_release.signers = lambda: [("labeldrop-release", ["file"], pub)]
must_fail(ci_release.sign_build, setup, manifest, priv, text="Namensraum")
print("Signieren: nur mit einem Schlüssel aus TRUSTED_KEYS und den Namensräumen aus allowed_signers")

# Secret RELEASE_SIGNING_KEY: nur EINE Zeile (base64). Mehrzeilig schwärzt der Gitea-Runner es nicht (13.12.2026).
one_line = base64.b64encode(priv.encode()).decode()
assert "\n" not in one_line and ci_release.signing_key(one_line) == priv
assert ci_release.signing_key("  " + one_line + "\n") == priv                      # Rand-Leerraum egal
must_fail(ci_release.signing_key, priv, text="mehrzeilig")                         # OpenSSH-Text wie früher
must_fail(ci_release.signing_key, priv.replace("\n", "\\n"), text="mehrzeilig")    # so stand er im Protokoll
must_fail(ci_release.signing_key, "kein-base64!", text="kein base64")
must_fail(ci_release.signing_key, base64.b64encode(b"irgendwas").decode(), text="keinen OpenSSH")
print("Secret RELEASE_SIGNING_KEY: nur als eine base64-Zeile, mehrzeilig wird abgelehnt (Runner schwärzt es nicht)")

# ------------------------------------------------------------------------------ Schlüsselwechsel
OLD = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIMTOJtwZVc9IUMKCDW3x83EqPawWRYhgVZFGy94oG+hl"
sources = {                                                                # bis 0.4.x hieß das Paket etikettomat
    "v0.3.1:etikettomat/updater.py": 'API_URL = "x"\n',                    # vor dem Auto-Update
    "v0.4.0:etikettomat/updater.py": f'NAMESPACE = "x"\nTRUSTED_KEYS = [\n    "{OLD}",\n]\nMANIFEST = 1\n',
    "v0.4.1:etikettomat/updater.py": f'TRUSTED_KEYS = [\n    "{OLD}",\n    "{pub} labeldrop-release",\n]\n',
    "v0.5.0:labeldrop/updater.py": f'TRUSTED_KEYS = [\n    "{pub} labeldrop-release",\n]\n',
}
ci_release.git = lambda *a, check=True: sources.get(a[1]) if a[0] == "show" else None
assert ci_release.trusted_keys_at("v0.3.1") is None
assert ci_release.trusted_keys_at("v0.4.0") == [OLD]
assert ci_release.trusted_keys_at("v0.4.1") == [OLD, pub]
assert ci_release.trusted_keys_at("v0.5.0") == [pub]
assert ci_release.trusted_keys_at("v9.9.9") is None
for prev, expect in (("v0.4.0", True), ("v0.4.1", False), ("v0.5.0", False), ("v0.3.1", False), (None, False)):
    ci_release.previous_release = lambda v, p=prev: p
    assert ci_release.transition_needed("0.4.2", pub) == (expect, prev), prev
print("Schlüsselwechsel: Entwurf, solange die Vorversion den Release-Schlüssel nicht kennt")

# ------------------------------------------------------------------------------ Release-Text
body = release.release_body("9.8.7", "### Neu\n- x", "Labeldrop-Setup-9.8.7.exe", "f" * 64, "labeldrop-release",
                            build_url="https://github.com/x/labeldrop/actions/runs/7", mirror="x/labeldrop")
for part in ("### Neu", "-I labeldrop-release -n file", 'Good "file" signature for labeldrop-release', "f" * 64,
             "/actions/runs/7", "gh attestation verify Labeldrop-Setup-9.8.7.exe --repo x/labeldrop"):
    assert part in body, part
assert "### Herkunft" not in release.release_body("1.0.0", "", "E.exe", "0" * 64, "max@noreply.fastm.de")
print("Release-Text: Prüfbefehl mit der richtigen Kennung, Herkunft mit Build-Protokoll")

# ------------------------------------------------------------------------------ Probe: Bildschirmfotos des Setups
PNG = b"\x89PNG\r\n\x1a\n" + b"x" * 20
buf = io.BytesIO()
with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
    z.writestr("de-hell-1-willkommen.png", PNG)
    z.writestr("unter/en-dunkel-7-programm.png", PNG)        # Ordner im Archiv: flach ablegen
    z.writestr("../ausserhalb.png", PNG)                     # nur der Name zählt – landet im Zielordner
    z.writestr("kein-bild.png", b"MZ kein PNG")
    z.writestr("skript.ps1", PNG)
    z.writestr("mit leerzeichen.png", PNG)
    z.writestr("riesig.png", PNG + b"x" * ci_release.MAX_IMAGE_BYTES)
bilder = os.path.join(tmp, "bilder")
assert ci_release.extract_images(buf.getvalue(), bilder) == 3
assert sorted(os.listdir(bilder)) == ["ausserhalb.png", "de-hell-1-willkommen.png", "en-dunkel-7-programm.png"], \
    os.listdir(bilder)
assert not os.path.exists(os.path.join(tmp, "ausserhalb.png"))


def fake_artifacts(arts, data=None, broken=False):
    def github(path, token, raw=False):
        if broken:
            ci_release.fail("GitHub /repos/…: HTTP 401")
        return data if raw else {"artifacts": arts}
    return github


before = ci_release.github
ci_release.github = fake_artifacts([{"id": 1, "name": "labeldrop-build", "expired": False}])
assert ci_release.download_images("x/l", "t", {"id": 7}, os.path.join(tmp, "b2")) == 0
ci_release.github = fake_artifacts([{"id": 2, "name": "setup-bilder", "expired": False}], buf.getvalue())
assert ci_release.download_images("x/l", "t", {"id": 7}, os.path.join(tmp, "b3")) == 3
ci_release.github = fake_artifacts([{"id": 2, "name": "setup-bilder", "expired": False}], b"kein zip")
assert ci_release.download_images("x/l", "t", {"id": 7}, os.path.join(tmp, "b4")) == 0
ci_release.github = fake_artifacts([], broken=True)
assert ci_release.download_images("x/l", "t", {"id": 7}, os.path.join(tmp, "b5")) == 0     # Probe läuft weiter
ci_release.github = before
print("Probe: Bildschirmfotos des Setups – nur PNG mit schlichtem Namen, flach; Fehler halten die Probe nicht auf")

# ------------------------------------------------------------------------------ Workflow-Dateien
# Ungültiges YAML lehnen Gitea und GitHub ab, ohne einen einzigen Job zu starten (z. B. ": " in einer einzeiligen
# run:-Zeile wie bei pip --only-binary=:all: -r …) – das soll schon hier auffallen.
flows = sorted(glob.glob(os.path.join(ROOT, ".github", "workflows", "*.yml"))
               + glob.glob(os.path.join(ROOT, ".gitea", "workflows", "*.yml")))
assert len(flows) >= 3, flows
for path in flows:
    with open(path, encoding="utf-8") as f:
        flow = yaml.safe_load(f)
    assert flow.get("on", flow.get(True)) and flow.get("jobs"), path        # YAML 1.1 liest "on" als True
    for job, spec in flow["jobs"].items():
        for step in spec["steps"]:
            assert ("uses" in step) != ("run" in step), (path, job, step)
            if "uses" in step:
                assert re.fullmatch(r"[\w.-]+/[\w./-]+@[0-9a-f]{40}", step["uses"]), (path, step["uses"])
            else:
                assert isinstance(step["run"], str) and step["run"].strip(), (path, job, step)
print(f"Workflows: {len(flows)} Dateien gültiges YAML, alle Actions per Commit-SHA gepinnt")
print("ALLE PRUEFUNGEN OK")
