"""Gemeinsame Bausteine fuer beide Oberflaechen: Protokoll, Einzelinstanz-Uebergabe, Ordnerueberwachung, Symbol."""
import hashlib
import logging
import os
import shutil
import threading
import time
from datetime import datetime

from PIL import Image, ImageDraw

from . import config

log = logging.getLogger("labeldrop")
MUTEX_NAME = r"Local\Labeldrop-SingleInstance"
TEMP_SUFFIXES = (".crdownload", ".part", ".tmp", ".download", ".partial")
FILE_TYPES = (".pdf", ".png", ".jpg", ".jpeg", ".gif")
SHOW_MARKER = "__fenster_zeigen__"
QUIT_MARKER = "__beenden__"           # legt das Setup ab, bevor es Dateien ersetzt


def setup_logging():
    os.makedirs(config.LOCALDATA, exist_ok=True)
    logging.basicConfig(
        filename=os.path.join(config.LOCALDATA, "labeldrop.log"), level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s", encoding="utf-8")


def single_instance(name=MUTEX_NAME, wait=0.0):
    """Einzelinstanz-Sperre (benannter Mutex). wait > 0: so lange warten, bis eine andere Instanz sie freigibt.
    -> (Handle, frei?). Das Handle muss bis Programmende leben."""
    import win32api
    import win32event
    import winerror
    end = time.monotonic() + wait
    while True:
        h = win32event.CreateMutex(None, False, name)
        if win32api.GetLastError() != winerror.ERROR_ALREADY_EXISTS:
            return h, True
        if time.monotonic() >= end:
            return h, False
        win32api.CloseHandle(h)
        time.sleep(0.25)


def file_hash(path):
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def inbox_dir(cfg):
    d = os.path.join(cfg["spool_folder"], "eingang")
    os.makedirs(d, exist_ok=True)
    return d


def hand_over(files, cfg, show=True):
    """Dateien an die laufende Instanz uebergeben (Kopie in den Eingangsordner)."""
    d = inbox_dir(cfg)
    for f in files:
        if os.path.isfile(f):
            stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
            shutil.copy2(f, os.path.join(d, f"{stamp}__{os.path.basename(f)}"))
    if show and not files:
        open(os.path.join(d, SHOW_MARKER), "w").close()


def printer_output(cfg):
    """Ausgabedatei des virtuellen Druckers aus den Einstellungen (siehe Watcher.watch_printer)."""
    try:
        from . import printer
        port = printer.port_file(cfg.get("virtual_printer"))
    except Exception:                       # noqa: BLE001 - ohne Windows-Druckmodul: Standardpfad
        port = None
    return port or os.path.join(cfg["spool_folder"], "drucker.pdf")


def tray_icon_image():
    im = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([6, 10, 58, 54], 7, fill=(255, 204, 0), outline=(40, 40, 40), width=3)
    for i, x in enumerate(range(14, 50, 4)):
        d.rectangle([x, 22, x + (2 if i % 3 else 1), 44], fill=(20, 20, 20))
    return im


def logo_image(size):
    """Das Symbol aus tray_icon_image in beliebiger Größe, geglättet (Setup-Bilder, tools/build.py)."""
    k = 4 * size / 64                                   # 64er-Raster, vierfach überabgetastet
    im = Image.new("RGBA", (4 * size, 4 * size), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([6 * k, 10 * k, 59 * k - 1, 55 * k - 1], 7 * k, fill=(255, 204, 0), outline=(40, 40, 40),
                        width=round(3 * k))
    for i, x in enumerate(range(14, 50, 4)):
        d.rectangle([x * k, 22 * k, (x + (3 if i % 3 else 2)) * k - 1, 45 * k - 1], fill=(20, 20, 20))
    return im.resize((size, size), Image.LANCZOS)


# --------------------------------------------------------------------------- Ueberwachung

class Watcher(threading.Thread):
    """Einfaches Polling (1 s): robust, keine Zusatzbibliothek, findet auch Dateien von Browsern."""

    def __init__(self, cfg, q):
        super().__init__(daemon=True)
        self.cfg, self.q = cfg, q
        self.started = time.time()
        self.seen = {}
        self.seen_hash = {}                    # Download-Pfad -> Inhalt (SHA-1) der zuletzt gemeldeten Fassung
        self.stop = threading.Event()
        self.printer_file = None
        self._printer_due = False
        self.watch_printer()

    def refresh_printer(self):
        """Virtuellen Drucker gleich neu nachschlagen (aus einem anderen Thread: beim nächsten Durchlauf)."""
        self._printer_due = True

    def watch_printer(self):
        """Wohin schreibt der virtuelle Drucker? Normal in spool_folder\\drucker.pdf – der alte „Versandetikett
        (Etikettomat)“ aber in den Spool-Ordner von Etikettomat, bis er neu eingerichtet ist (migrate.py)."""
        path = printer_output(self.cfg)
        if path != self.printer_file:
            self.printer_file = path
            self.printer_mtime = self._mtime(path)
            try:
                os.makedirs(os.path.dirname(path), exist_ok=True)   # sonst kann der Drucker nicht schreiben
            except OSError:
                pass

    @staticmethod
    def _mtime(p):
        try:
            return os.stat(p).st_mtime
        except OSError:
            return 0

    @staticmethod
    def _stable(path):
        try:
            s1 = os.stat(path).st_size
            time.sleep(0.4)
            s2 = os.stat(path).st_size
            return s1 == s2 and s1 > 0
        except OSError:
            return False

    def run(self):
        inbox = inbox_dir(self.cfg)
        for e in os.scandir(inbox):            # Reste einer frueheren Sitzung
            # eine liegengebliebene Beenden-Marke (die vorige Instanz wurde hart beendet, bevor sie sie las)
            # gilt nicht dieser Instanz – sonst beendete sich ein frisch installiertes Labeldrop sofort wieder
            if e.name.endswith(".in_arbeit") or e.name == QUIT_MARKER:
                try:
                    os.remove(e.path)
                except OSError:
                    pass
        rounds = 0
        while not self.stop.is_set():
            try:
                rounds += 1
                if rounds % 30 == 0 or self._printer_due:   # Drucker neu eingerichtet? (alle 30 s nachsehen)
                    self._printer_due = False
                    self.watch_printer()
                # 1) Eingangsordner (Desktop-Symbol, Senden an, zweiter Programmstart)
                for e in sorted(os.scandir(inbox), key=lambda e: e.name):
                    if not e.is_file() or e.name.endswith(".in_arbeit"):
                        continue
                    if e.name == SHOW_MARKER:
                        os.remove(e.path)
                        self.q.put(("zeigen",))
                    elif e.name == QUIT_MARKER:
                        os.remove(e.path)
                        self.q.put(("beenden",))
                    elif not e.name.lower().endswith(TEMP_SUFFIXES) and self._stable(e.path):
                        target = e.path + ".in_arbeit"
                        os.replace(e.path, target)
                        self.q.put(("datei", target, "eingang"))
                # 2) virtueller Drucker
                m = self._mtime(self.printer_file)
                if not self.cfg.get("accept_virtual_printer", True):
                    self.printer_mtime = m
                elif m and m != self.printer_mtime and self._stable(self.printer_file):
                    self.printer_mtime = m
                    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
                    target = os.path.join(inbox, f"{stamp}__Druckauftrag.pdf.in_arbeit")
                    shutil.copy2(self.printer_file, target)
                    self.q.put(("datei", target, "drucker"))
                # 3) Downloads: nur neue PDFs
                for folder in (self.cfg["watch_folders"] if self.cfg.get("watch_downloads", True) else []):
                    if not os.path.isdir(folder):
                        continue
                    for e in os.scandir(folder):
                        if not e.is_file() or not e.name.lower().endswith(".pdf"):
                            continue
                        st = e.stat()
                        key = (e.path, st.st_mtime)
                        if st.st_mtime < self.started or key in self.seen:
                            continue
                        if self._stable(e.path):
                            self.seen[key] = True
                            # Browser schreiben nach dem Download die Herkunftsmarke (Zone.Identifier) an die
                            # Datei – das aendert das Aenderungsdatum, nicht den Inhalt: nicht noch einmal melden.
                            h = file_hash(e.path)
                            if self.seen_hash.get(e.path) == h:
                                continue
                            self.seen_hash[e.path] = h
                            self.q.put(("datei", e.path, "download"))
            except Exception:
                log.exception("Watcher")
            self.stop.wait(1.0)
