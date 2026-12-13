"""Updates: Versionsvergleich, Signaturprüfung, Suchen/Laden gegen einen lokalen Test-Server, Installationsregeln.
Braucht keine Netzverbindung und keine echten Release-Dateien (Wegwerf-Schlüssel, Schein-Setup).
  .venv\\Scripts\\python.exe tests\\test_updater.py
"""
import base64
import hashlib
import http.server
import json
import os
import struct
import sys
import tempfile
import threading

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
tmp = tempfile.mkdtemp(prefix="etikettomat_update_")
os.environ["APPDATA"] = tmp
os.environ["LOCALAPPDATA"] = tmp

from cryptography.hazmat.primitives import serialization  # noqa: E402
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey  # noqa: E402

from etikettomat import sshsig, updater  # noqa: E402

RAW = serialization.Encoding.Raw, serialization.PublicFormat.Raw


def _s(b):
    return struct.pack(">I", len(b)) + b


def ssh_pub(key):
    return "ssh-ed25519 " + base64.b64encode(_s(b"ssh-ed25519") + _s(key.public_key().public_bytes(*RAW))).decode()


def sign(key, data, ns=updater.NAMESPACE):
    """SSHSIG-Signatur wie `ssh-keygen -Y sign` (dessen Ausgabe prüft sshsig ebenso, siehe docs/RELEASE.md)."""
    pub = _s(b"ssh-ed25519") + _s(key.public_key().public_bytes(*RAW))
    signed = b"SSHSIG" + _s(ns.encode()) + _s(b"") + _s(b"sha512") + _s(hashlib.sha512(data).digest())
    blob = (b"SSHSIG" + struct.pack(">I", 1) + _s(pub) + _s(ns.encode()) + _s(b"") + _s(b"sha512")
            + _s(_s(b"ssh-ed25519") + _s(key.sign(signed))))
    b64 = base64.b64encode(blob).decode()
    return ("-----BEGIN SSH SIGNATURE-----\n" + "\n".join(b64[i:i + 70] for i in range(0, len(b64), 70))
            + "\n-----END SSH SIGNATURE-----\n")


KEY, OTHER = Ed25519PrivateKey.generate(), Ed25519PrivateKey.generate()
PUB = ssh_pub(KEY)

# ------------------------------------------------------------------------------ Versionen
assert updater.is_newer("0.4.0", "0.3.99") and updater.is_newer("v1.0.0", "0.9.9")
assert not updater.is_newer("0.4.0", "0.4.0") and not updater.is_newer("0.3.9", "0.4.0")
for bad in ("0.4", "0.4.0-beta", "x"):
    try:
        updater.parse_version(bad)
        raise AssertionError(bad)
    except ValueError:
        pass
print("Versionsvergleich ok")

# ------------------------------------------------------------------------------ Signatur
msg = b'{"version": "1.0.0"}'
assert sshsig.verify(msg, sign(KEY, msg), updater.NAMESPACE, [PUB]) == PUB
for what, args in (("verändert", (msg + b" ", sign(KEY, msg), updater.NAMESPACE, [PUB])),
                   ("fremder Schlüssel", (msg, sign(OTHER, msg), updater.NAMESPACE, [PUB])),
                   ("Namensraum git", (msg, sign(KEY, msg, "git"), updater.NAMESPACE, [PUB])),
                   ("Müll", (msg, "-----BEGIN SSH SIGNATURE-----\nAAAA\n-----END SSH SIGNATURE-----", updater.NAMESPACE, [PUB]))):
    try:
        sshsig.verify(*args)
        raise AssertionError(f"{what} akzeptiert")
    except sshsig.SignatureError:
        pass
for k in updater.TRUSTED_KEYS:                       # eingebaute Herausgeber-Schlüssel sind lesbar
    sshsig.parse_public_key(k)
print("Signaturprüfung ok")


# ------------------------------------------------------------------------------ Test-Server
class Server:
    def __init__(self):
        self.files, self.log = {}, []
        files, log = self.files, self.log

        class H(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                log.append(self.path)
                body = files.get(self.path)
                if body is None:
                    self.send_response(404)
                    self.end_headers()
                    return
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *a):
                pass

        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.httpd.server_address[1]}"
        self.api = self.base + "/api/v1/repos/Max/Labeldrop/releases/latest"

    def publish(self, version, setup, manifest_version=None, signer=KEY, sha=None, with_update_data=True,
                foreign_urls=False, app="Etikettomat"):
        self.files.clear()
        name = f"{app}-Setup-{version}.exe"
        man = json.dumps({"app": app, "version": manifest_version or version, "file": name,
                          "size": len(setup), "sha256": sha or hashlib.sha256(setup).hexdigest()}).encode()
        assets = []
        content = {name: setup}
        if with_update_data:
            content.update({"update.json": man, "update.json.sig": sign(signer, man).encode()})
        for fname, data in content.items():
            path = f"/Max/Labeldrop/releases/download/v{version}/{fname}"
            self.files[path] = data
            url = ("https://anderer-server.example" + path) if foreign_urls else self.base + path
            assets.append({"name": fname, "size": len(data), "browser_download_url": url})
        rel = {"tag_name": f"v{version}", "name": f"Etikettomat {version}", "body": "Neu: alles",
               "html_url": f"{self.base}/Max/Labeldrop/releases/tag/v{version}", "assets": assets}
        self.files["/api/v1/repos/Max/Labeldrop/releases/latest"] = json.dumps(rel).encode()


srv = Server()
SETUP = b"MZ" + os.urandom(300_000)
folder = os.path.join(tmp, "updates")


def make(version="0.4.0", frozen=True, cfg=None, api=None):
    return updater.Updater(cfg if cfg is not None else {"updates": "auto"}, api_url=api or srv.api, folder=folder,
                           version=version, frozen=frozen, trusted_keys=[PUB], first_check=0)


# A) neuere Version: suchen -> laden -> bereit
srv.publish("0.5.0", SETUP)
u = make()
assert u.check() and u.status == "verfuegbar" and u.latest["version"] == "0.5.0", (u.status, u.error)
assert u.snapshot()["banner"]["can_install"] and "0.5.0" in u.snapshot()["banner"]["text"]
assert u.download() and u.status == "bereit"
assert open(u.setup_path, "rb").read() == SETUP
cmd = u.installer_command("--tray")
assert cmd[0] == u.setup_path and "/VERYSILENT" in cmd and "/SUPPRESSMSGBOXES" in cmd and "/AUTOUPDATE=1" in cmd \
    and "/STARTARGS=--tray" in cmd, cmd
u2 = make()                                           # nach einem Neustart: schon geladen -> gleich bereit
assert u2.check() and u2.status == "bereit" and u2.setup_path == u.setup_path
print("Update gefunden, geladen, geprüft:", u.snapshot()["text"])

# B) gleiche Version -> aktuell, alte Setups werden aufgeräumt
assert not make("0.5.0").check()
assert not os.path.exists(u.setup_path), "altes Setup nicht aufgeräumt"
# C) ältere Version (Herabstufung) wird nie angeboten – auch nicht mit gültiger Signatur
srv.publish("0.3.0", SETUP)
v = make()
assert not v.check() and v.status == "aktuell"
# D) Manifest von einem fremden Schlüssel -> nicht vertrauenswürdig, nichts geladen
srv.publish("0.6.0", SETUP, signer=OTHER)
v = make()
assert not v.check() and v.status == "fehler" and "nicht vertrauenswürdig" in v.error, v.error
assert not any(p.endswith(".exe") for p in srv.log[-3:]), "Setup trotz falscher Signatur geladen"
# E) Setup passt nicht zur Prüfsumme im Manifest -> verworfen, keine Reste
srv.publish("0.6.0", SETUP, sha="0" * 64)
v = make()
assert v.check() and not v.download() and v.status == "fehler" and "Prüfsumme" in v.error, v.error
assert not [f for f in os.listdir(folder) if f.startswith("Etikettomat-Setup-0.6.0")], os.listdir(folder)
# F) Release ohne Update-Daten / G) noch gar kein Release -> aktuell
srv.publish("0.7.0", SETUP, with_update_data=False)
assert not make().check()
srv.files.clear()
v = make()
assert not v.check() and v.status == "aktuell"
# H) Server nicht erreichbar -> Fehler, später neu versuchen
v = make(api="http://127.0.0.1:9/api/v1/repos/Max/Labeldrop/releases/latest")
assert not v.check() and v.status == "fehler" and "nicht erreichbar" in v.error
# I) Download-Adressen eines anderen Servers werden nicht benutzt (Standardpfad auf dem Update-Server)
srv.publish("0.8.0", SETUP, foreign_urls=True)
srv.log.clear()
v = make()
assert v.check() and v.download(), v.error
assert all(p.startswith(("/api/", "/Max/Labeldrop/releases/download/v0.8.0/")) for p in srv.log), srv.log
# J) Manifest-Version passt nicht zum Dateinamen-Muster / Schrott-Manifest -> Fehler
srv.publish("0.9.0", SETUP, manifest_version="0.9")
assert not make().check()
# K) neuer Name (Labeldrop, bis 0.4.x Etikettomat) wird angenommen, ein fremder App-Name nicht
srv.publish("0.9.1", SETUP, app="Labeldrop")
v = make()
assert v.check() and v.download() and os.path.basename(v.setup_path) == "Labeldrop-Setup-0.9.1.exe", v.error
srv.publish("0.9.2", SETUP, app="Anderes")
v = make()
assert not v.check() and v.status == "fehler", (v.status, v.error)
print("Ablehnungen ok: Herabstufung, fremder Schlüssel, falsche Prüfsumme, fremder Server, kaputte Daten, "
      "fremder App-Name; neuer Name Labeldrop angenommen")


# ------------------------------------------------------------------------------ Regeln im Hintergrund
def run_step(u, may=False):
    calls = []
    u.next_check = 0
    u._step(lambda: may, lambda args: calls.append(args))
    return calls


srv.publish("1.0.0", SETUP)
u = make()
assert run_step(u, may=False) == [] and u.status == "bereit"      # automatisch geladen, Fenster offen: warten
assert run_step(u, may=True) == ["--tray"]                       # Fenster zu, Liste leer: still installieren
for f in os.listdir(folder):                                     # geladenes Setup weg: neu anfangen
    os.remove(os.path.join(folder, f))
u = make(cfg={"updates": "melden"})
assert run_step(u, may=True) == [] and u.status == "verfuegbar"  # nur melden: nichts laden
u.request_install("")
assert run_step(u) == [""] and u.status == "bereit"              # "Jetzt installieren": laden + installieren
u = make(frozen=False)
assert run_step(u, may=True) == [] and u.status == "verfuegbar"  # Quellordner: nur melden
assert "git pull" in u.snapshot()["banner"]["text"] and not u.snapshot()["banner"]["can_install"]
srv.log.clear()
u = make(cfg={"updates": "aus"})
assert run_step(u, may=True) == [] and not srv.log               # aus: keine Anfrage an den Server
assert "ausgeschaltet" in u.snapshot()["text"]
u.check_now()                                                    # ausdrücklich: einmal suchen
assert u.status == "bereit" and srv.log
print("Regeln ok: automatisch nur bei geschlossenem Fenster, melden, Quellordner, aus")

# allowed_signers (zum Prüfen von Hand) muss genau die Schlüssel enthalten, denen der Updater vertraut. Jeder darf
# Setups (file) und Updates signieren; Commits und Tags (git) nur der persönliche Schlüssel, nicht der der Runner.
with open(os.path.join(ROOT, "allowed_signers"), encoding="ascii") as f:
    rows = [line.split() for line in f if line.strip() and not line.startswith("#")]
assert sorted(" ".join(r[-2:]) for r in rows) == sorted(updater.TRUSTED_KEYS), rows
spaces = {r[0]: r[1].removeprefix('namespaces="').removesuffix('"').split(",") for r in rows}
assert all({"file", updater.NAMESPACE} <= set(v) for v in spaces.values()), spaces
assert spaces.get("max@noreply.fastm.de") == ["git", "file", updater.NAMESPACE], spaces
assert spaces.get("labeldrop-release") == ["file", updater.NAMESPACE], spaces
print("allowed_signers passt zu TRUSTED_KEYS:", ", ".join(f"{k} ({','.join(v)})" for k, v in spaces.items()))

# Signieren wie auf dem Release-Runner (sshsig.sign, Schlüssel nur im Speicher): Ed25519 ist deterministisch – die
# Signatur muss Byte für Byte der von ssh-keygen entsprechen (hier: sign() oben, nach PROTOCOL.sshsig gebaut).
priv = KEY.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.OpenSSH,
                         serialization.NoEncryption()).decode()
data = b"Setup-Inhalt " * 1000
assert sshsig.public_key_of(priv) == PUB
assert sshsig.sign(data, priv, "file") == sign(KEY, data, "file")
assert sshsig.verify(data, sshsig.sign(data, priv, updater.NAMESPACE), updater.NAMESPACE, [PUB]) == PUB
for wrong_ns, wrong_data in (("file", data + b"!"), (updater.NAMESPACE, data)):
    try:
        sshsig.verify(wrong_data, sshsig.sign(data, priv, "file"), wrong_ns, [PUB])
        raise AssertionError("manipuliert/falscher Namensraum nicht erkannt")
    except sshsig.SignatureError:
        pass
other_priv = OTHER.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.OpenSSH,
                               serialization.NoEncryption()).decode()
assert sshsig.public_key_of(other_priv) == ssh_pub(OTHER) != PUB
print("Signieren ohne ssh-keygen: identisch zu ssh-keygen, Manipulation und falscher Namensraum erkannt")
print("ALLE PRUEFUNGEN OK")
