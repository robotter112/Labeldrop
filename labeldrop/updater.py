"""Updates aus dem Git (Gitea-Releases): neue Version finden, laden, Signatur prüfen, Setup still ausführen.

Ablauf im installierten Programm:
  1. GET API_URL -> neuestes Release (keine Entwürfe, keine Vorabversionen)
  2. update.json + update.json.sig laden; die Signatur muss von einem der TRUSTED_KEYS stammen (sshsig)
  3. Version im signierten Manifest neuer als die laufende? -> "verfuegbar" (ältere werden nie installiert)
  4. Setup laden, Größe und SHA-256 aus dem Manifest prüfen -> "bereit"
  5. Sobald nichts in Arbeit ist und das Fenster zu ist (oder auf Knopfdruck): Setup still starten
     (/VERYSILENT … /AUTOUPDATE=1); es wartet, bis Labeldrop beendet ist, installiert und startet es neu.
Aus dem Quellordner gestartet (Entwicklung) wird nur gemeldet – nie geladen oder installiert.
"""
import hashlib
import json
import logging
import os
import re
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime

from . import __version__, config, sshsig
from .i18n import date_time, percent, t

log = logging.getLogger("labeldrop")

REPO_URL = "https://git.fastm.de/Max/Labeldrop"
API_URL = "https://git.fastm.de/api/v1/repos/Max/Labeldrop/releases/latest"
NAMESPACE = "etikettomat-update"
# Öffentliche Schlüssel, von denen ein Update signiert sein muss (einer genügt), wie in allowed_signers:
#   max@noreply.fastm.de – Max Berndt, signiert auch Commits und Release-Tags; Vertrauensanker, Gegenzeichnen
#   labeldrop-release    – Release-Schlüssel des Runners im Home-Lab (liegt nur dort, als Secret)
# Zurückgezogen, nie in einer veröffentlichten Version: etikettomat-release SHA256:HwTJS3MWeFfk90mX4eOOivWwtyUfHoTX5+6J3dxns+s
# (13.12.2026 im öffentlichen Protokoll eines Probelaufs offengelegt). Schlüsselwechsel: docs/RELEASE.md, „Schlüssel“.
TRUSTED_KEYS = [
    "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIMTOJtwZVc9IUMKCDW3x83EqPawWRYhgVZFGy94oG+hl",
    "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIGsEbHHvy6DVE70OjUzAh9ntFHXdGnhvSzQwAn9p+3+4",
]
MANIFEST, SIGNATURE = "update.json", "update.json.sig"
APP_NAMES = ("Labeldrop", "Etikettomat")    # Labeldrop hieß bis 0.4.x Etikettomat – beide Namen sind gültig
SETUP_NAME = re.compile(r"(?:Labeldrop|Etikettomat)-Setup-\d+\.\d+\.\d+\.exe")
FIRST_CHECK = 90            # Sekunden nach dem Start
CHECK_EVERY = 6 * 3600
RETRY_AFTER_ERROR = 3600
POLL = 20                   # wie oft "bereit" auf eine Gelegenheit zum Installieren prüft
TIMEOUT = 30
MAX_SETUP_BYTES = 400 * 1024 * 1024
MODES = ("auto", "melden", "aus")
FROZEN = bool(getattr(sys, "frozen", False))


class UpdateError(Exception):
    pass


def parse_version(v):
    m = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", str(v).strip())
    if not m:
        raise ValueError(f"keine Versionsnummer: {v!r}")
    return tuple(int(x) for x in m.groups())


def is_newer(candidate, current):
    return parse_version(candidate) > parse_version(current)


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _when(ts):
    if not ts:
        return None
    when = datetime.fromtimestamp(ts)
    return t("heute {time}", time=f"{when:%H:%M}") if when.date() == datetime.now().date() else date_time(when)


class Updater:
    def __init__(self, cfg, on_change=None, api_url=API_URL, folder=None, version=__version__,
                 frozen=FROZEN, trusted_keys=None, first_check=FIRST_CHECK):
        self.cfg = cfg
        self.on_change = on_change or (lambda: None)
        self.api_url = api_url
        self.folder = folder or os.path.join(config.LOCALDATA, "updates")
        self.version = version
        self.frozen = frozen
        self.trusted_keys = list(trusted_keys or TRUSTED_KEYS)
        self.first_check = first_check
        self.lock = threading.RLock()
        self.work = threading.Lock()          # immer nur eine Suche/ein Download gleichzeitig
        self.wake = threading.Event()
        self.stop = threading.Event()
        self.status = "unbekannt"
        self.latest = None                    # Manifest + Release-Daten der gefundenen neueren Version
        self.setup_path = None
        self.progress = None
        self.error = None
        self.checked_at = None
        self.next_check = time.time() + first_check
        self.install_requested = None         # start_args, wenn "Jetzt installieren" vor dem Download kam
        u = urllib.parse.urlsplit(api_url)
        self._origin = (u.scheme, u.netloc)
        self._ua = f"Labeldrop/{version} (Windows; Update-Pruefung)"

    # ------------------------------------------------------------------ Zustand
    @property
    def mode(self):
        m = self.cfg.get("updates", "auto")
        return m if m in MODES else "auto"

    def _set(self, status, **kw):
        with self.lock:
            self.status = status
            for k, v in kw.items():
                setattr(self, k, v)
        self.on_change()

    def snapshot(self):
        with self.lock:
            lat = self.latest
            v = lat["version"] if lat else None
            mb = f"{lat['size'] / 1e6:.0f} MB" if lat else ""
            pct = percent(self.progress) if self.progress is not None else ""
            st = self.status
            if self.mode == "aus" and st not in ("verfuegbar", "laedt", "bereit", "installiere"):
                text = t("Die Suche nach Updates ist ausgeschaltet.")
            elif st == "suche":
                text = t("Suche nach Updates …")
            elif st == "aktuell":
                text = t("Labeldrop ist aktuell – zuletzt gesucht {when}.", when=_when(self.checked_at))
            elif st == "verfuegbar":
                text = (t("Version {v} ist verfügbar ({size}).", v=v, size=mb) if self.frozen else
                        t("Version {v} ist veröffentlicht – im Quellordner mit „git pull“ holen.", v=v))
            elif st == "laedt":
                text = t("Lade Version {v} … {pct}", v=v, pct=pct)
            elif st == "bereit":
                text = (t("Version {v} ist geladen und geprüft – wird installiert, sobald das Fenster geschlossen "
                          "und die Liste leer ist.", v=v) if self.mode == "auto" else
                        t("Version {v} ist geladen und geprüft.", v=v))
            elif st == "installiere":
                text = t("Installiere Version {v} – Labeldrop startet gleich neu.", v=v)
            elif st == "fehler":
                text = t("{error} (zuletzt versucht {when})", error=self.error, when=_when(self.checked_at))
            else:
                text = t("Noch nicht gesucht – das passiert kurz nach dem Start.")
            banner = None
            if st in ("verfuegbar", "laedt", "bereit", "installiere") and v:
                can = self.frozen and st in ("verfuegbar", "bereit")
                if st == "verfuegbar" and not self.frozen:
                    b = t("Version {v} ist veröffentlicht – im Quellordner mit „git pull“ holen.", v=v)
                elif st == "verfuegbar":
                    b = t("Version {v} ist verfügbar.", v=v)
                elif st == "laedt":
                    b = t("Version {v} wird geladen … {pct}", v=v, pct=pct)
                elif st == "bereit" and self.mode == "auto":
                    b = t("Version {v} ist bereit und wird installiert, sobald du das Fenster schließt.", v=v)
                elif st == "bereit":
                    b = t("Version {v} ist bereit.", v=v)
                else:
                    b = t("Installiere Version {v} – Labeldrop startet gleich neu.", v=v)
                banner = {"text": b, "can_install": can, "page": lat.get("page")}
            return {
                "mode": self.mode, "installed": self.frozen, "status": st, "text": text,
                "latest": v, "progress": self.progress, "banner": banner,
                "checked": _when(self.checked_at), "page": lat.get("page") if lat else None,
            }

    # ------------------------------------------------------------------ Netz
    def _url_ok(self, url):
        u = urllib.parse.urlsplit(url)
        local = u.hostname in ("127.0.0.1", "localhost") and u.scheme == "http"
        return (u.scheme, u.netloc) == self._origin and (u.scheme == "https" or local)

    def _get(self, url, limit):
        if not self._url_ok(url):
            raise UpdateError(t("unerwartete Adresse im Release: {url}", url=url))
        req = urllib.request.Request(url, headers={"User-Agent": self._ua, "Accept": "*/*"})
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
                data = r.read(limit + 1)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                raise FileNotFoundError(url) from e
            raise UpdateError(t("Update-Server antwortet mit Fehler {code}", code=e.code)) from e
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            raise UpdateError(t("Update-Server nicht erreichbar")) from e
        if len(data) > limit:
            raise UpdateError(t("Antwort des Update-Servers zu groß"))
        return data

    def _asset_url(self, rel, asset):
        url = asset.get("browser_download_url") or ""
        if self._url_ok(url):
            return url
        # Gitea-Standardpfad, falls der Server eine andere Adresse meldet
        path = urllib.parse.urlsplit(self.api_url).path
        m = re.match(r"(.*)/api/v1/repos/([^/]+)/([^/]+)/releases", path)
        if not m:
            raise UpdateError(t("Download-Adresse nicht bestimmbar"))
        base = f"{self._origin[0]}://{self._origin[1]}{m.group(1)}"
        return (f"{base}/{m.group(2)}/{m.group(3)}/releases/download/"
                f"{urllib.parse.quote(rel.get('tag_name', ''))}/{urllib.parse.quote(asset['name'])}")

    # ------------------------------------------------------------------ Suchen
    def check(self):
        """Neueste Version suchen und prüfen. True, wenn eine neuere bereitsteht (verfügbar oder schon geladen)."""
        with self.work:
            self._set("suche")
            try:
                found = self._check()
            except UpdateError as e:
                log.warning("Update-Suche: %s", e)
                self._set("fehler", error=str(e), checked_at=time.time(), progress=None)
                self.next_check = time.time() + RETRY_AFTER_ERROR
                return False
            self.next_check = time.time() + CHECK_EVERY
            return found

    def _check(self):
        try:
            rel = json.loads(self._get(self.api_url, 1 << 20))
        except FileNotFoundError:
            log.info("Update-Suche: noch kein Release veröffentlicht")
            self._set("aktuell", latest=None, checked_at=time.time(), error=None)
            return False
        except ValueError as e:
            raise UpdateError(t("Antwort des Update-Servers nicht lesbar")) from e
        assets = {a.get("name"): a for a in rel.get("assets") or [] if isinstance(a, dict)}
        if MANIFEST not in assets or SIGNATURE not in assets:
            log.info("Update-Suche: Release %s ohne Update-Daten", rel.get("tag_name"))
            self._set("aktuell", latest=None, checked_at=time.time(), error=None)
            return False
        try:
            manifest = self._get(self._asset_url(rel, assets[MANIFEST]), 64 * 1024)
            sig = self._get(self._asset_url(rel, assets[SIGNATURE]), 16 * 1024).decode("ascii", "replace")
        except FileNotFoundError as e:
            raise UpdateError(t("Update-Daten im Release fehlen")) from e
        try:
            sshsig.verify(manifest, sig, NAMESPACE, self.trusted_keys)
        except sshsig.SignatureError as e:
            raise UpdateError(t("Update {tag} nicht vertrauenswürdig: {reason}", tag=rel.get("tag_name"), reason=e)) from e
        try:
            man = json.loads(manifest)
            version, name = str(man["version"]), str(man["file"])
            size, digest = int(man["size"]), str(man["sha256"]).lower()
            parse_version(version)
        except (ValueError, KeyError, TypeError) as e:
            raise UpdateError(t("Update-Daten unvollständig")) from e
        if (man.get("app") not in APP_NAMES or not SETUP_NAME.fullmatch(name) or not 0 < size <= MAX_SETUP_BYTES
                or not re.fullmatch(r"[0-9a-f]{64}", digest)):
            raise UpdateError(t("Update-Daten ungültig"))
        if rel.get("tag_name") != f"v{version}":
            log.warning("Update-Suche: Tag %s passt nicht zur Version %s im Manifest", rel.get("tag_name"), version)
        if not is_newer(version, self.version):
            log.info("Update-Suche: aktuell (%s, neuestes Release %s)", self.version, version)
            self._set("aktuell", latest=None, checked_at=time.time(), error=None)
            self._cleanup()
            return False
        if name not in assets:
            raise UpdateError(t("Setup für {v} fehlt im Release", v=version))
        latest = {"version": version, "file": name, "size": size, "sha256": digest,
                  "url": self._asset_url(rel, assets[name]), "page": rel.get("html_url"),
                  "notes": str(rel.get("body") or "")[:4000]}
        target = os.path.join(self.folder, name)
        # schon geladen? (nur im installierten Programm – der Quellordner teilt sich den Ordner, installiert aber nie)
        ready = (self.frozen and os.path.isfile(target) and os.path.getsize(target) == size
                 and _sha256(target) == digest)
        log.info("Update-Suche: Version %s gefunden%s", version, " (schon geladen)" if ready else "")
        self._set("bereit" if ready else "verfuegbar", latest=latest, setup_path=target if ready else None,
                  checked_at=time.time(), error=None, progress=None)
        return True

    # ------------------------------------------------------------------ Laden
    def download(self):
        """Gefundenes Setup laden und prüfen. True = bereit zum Installieren."""
        with self.work:
            lat = self.latest
            if not lat or not self.frozen:
                return False
            if self.status == "bereit" and self.setup_path:
                return True
            os.makedirs(self.folder, exist_ok=True)
            target = os.path.join(self.folder, lat["file"])
            part = target + ".part"
            self._set("laedt", progress=0.0)
            try:
                if not self._url_ok(lat["url"]):
                    raise UpdateError(t("unerwartete Download-Adresse"))
                req = urllib.request.Request(lat["url"], headers={"User-Agent": self._ua})
                h, done, last = hashlib.sha256(), 0, 0.0
                with urllib.request.urlopen(req, timeout=TIMEOUT) as r, open(part, "wb") as f:
                    while True:
                        chunk = r.read(1 << 18)
                        if not chunk:
                            break
                        done += len(chunk)
                        if done > lat["size"]:
                            raise UpdateError(t("Download größer als angekündigt"))
                        h.update(chunk)
                        f.write(chunk)
                        if time.monotonic() - last > 0.5:
                            last = time.monotonic()
                            self._set("laedt", progress=done / lat["size"])
                if done != lat["size"] or h.hexdigest() != lat["sha256"]:
                    raise UpdateError(t("Download beschädigt (Prüfsumme falsch) – wird später neu geladen"))
                os.replace(part, target)
            except (UpdateError, urllib.error.URLError, TimeoutError, OSError) as e:
                try:
                    os.remove(part)
                except OSError:
                    pass
                msg = str(e) if isinstance(e, UpdateError) else t("Download abgebrochen – wird später wiederholt")
                log.warning("Update %s laden: %s", lat["version"], e)
                self._set("fehler", error=msg, progress=None, checked_at=time.time())
                self.next_check = time.time() + RETRY_AFTER_ERROR
                return False
            log.info("Update %s geladen und geprüft: %s", lat["version"], target)
            self._set("bereit", setup_path=target, progress=None)
            self._cleanup(keep=target)
            return True

    def _cleanup(self, keep=None):
        """Alte Setups im Update-Ordner löschen."""
        try:
            for e in os.scandir(self.folder):
                if e.is_file() and e.path != keep and e.name.startswith(tuple(f"{a}-Setup-" for a in APP_NAMES)):
                    os.remove(e.path)
        except OSError:
            pass

    # ------------------------------------------------------------------ Installieren
    def installer_command(self, start_args="--tray"):
        return [self.setup_path, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/SP-", "/AUTOUPDATE=1",
                f"/STARTARGS={start_args}", f"/LOG={os.path.join(self.folder, 'setup.log')}"]

    def launch(self, start_args="--tray"):
        """Setup still starten. Danach muss sich Labeldrop sofort beenden – das Setup wartet darauf."""
        with self.work:
            lat, path = self.latest, self.setup_path
            if not (self.frozen and lat and path and os.path.isfile(path)):
                return False
            if os.path.getsize(path) != lat["size"] or _sha256(path) != lat["sha256"]:
                log.warning("Update %s: Setup-Datei verändert – lade neu", lat["version"])
                self._set("verfuegbar", setup_path=None)
                return False
            try:
                subprocess.Popen(self.installer_command(start_args), cwd=self.folder, close_fds=True,
                                 creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP)
            except OSError as e:
                log.exception("Setup starten")
                self._set("fehler", error=t("Setup ließ sich nicht starten ({reason})", reason=e.strerror or e))
                return False
            log.info("Update %s: Setup gestartet (%s), beende mich", lat["version"], start_args or "Fenster")
            self._set("installiere")
            return True

    def request_install(self, start_args):
        """'Jetzt installieren': sofort, wenn geladen – sonst erst laden (der Hintergrund-Thread übernimmt)."""
        with self.lock:
            self.install_requested = start_args
        self.wake.set()

    def check_now(self):
        self.next_check = 0
        if self.mode == "aus":
            # ausdrücklich angestoßen: einmal suchen, auch wenn die automatische Suche aus ist
            self.check()
        else:
            self.wake.set()

    # ------------------------------------------------------------------ Hintergrund
    def run(self, may_install, install):
        """Hintergrund-Thread. may_install(): darf jetzt still installiert werden (Fenster zu, nichts in Arbeit)?
        install(start_args): Setup starten und Programm beenden."""
        while not self.stop.is_set():
            try:
                self._step(may_install, install)
            except Exception:
                log.exception("Updates")
            self.wake.wait(POLL)
            self.wake.clear()

    def _step(self, may_install, install):
        mode = self.mode
        if mode != "aus" and time.time() >= self.next_check and self.status not in ("laedt", "installiere"):
            self.check()
        if not self.frozen:
            return
        wanted = self.install_requested
        if self.status == "verfuegbar" and (mode == "auto" or wanted is not None):
            self.download()
        if self.status == "bereit":
            if wanted is not None:
                with self.lock:
                    self.install_requested = None
                install(wanted)
            elif mode == "auto" and may_install():
                install("--tray")
