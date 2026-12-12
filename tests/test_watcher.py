"""Ordnerueberwachung (common.Watcher): ein Download wird genau einmal gemeldet.
  .venv\\Scripts\\python.exe tests\\test_watcher.py

Browser schreiben nach dem Download die Herkunftsmarke (NTFS-Datenstrom Zone.Identifier) an die Datei. Das aendert
deren Aenderungsdatum – bis 0.2.0 kam die Datei dadurch ein zweites Mal an („Schon in der Liste: document.pdf“).
"""
import os
import queue
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
tmp = tempfile.mkdtemp(prefix="etikettomat_watch_")
os.environ["APPDATA"] = tmp
os.environ["LOCALAPPDATA"] = tmp

import pymupdf  # noqa: E402

from etikettomat import common  # noqa: E402

downloads = os.path.join(tmp, "Downloads")
os.makedirs(downloads)
cfg = {"spool_folder": os.path.join(tmp, "spool"), "watch_folders": [downloads], "watch_downloads": True,
       "accept_virtual_printer": False}
q = queue.Queue()
w = common.Watcher(cfg, q)
w.start()
time.sleep(0.2)


def make_pdf(path, text):
    doc = pymupdf.open()
    doc.new_page().insert_text((72, 72), text)
    doc.save(path)
    doc.close()


def no_event(sec=3.0):
    try:
        ev = q.get(timeout=sec)
    except queue.Empty:
        return True
    print("unerwartet gemeldet:", ev)
    return False


# Browser: erst als .crdownload, dann umbenannt
part = os.path.join(downloads, "Unbestätigt 123456.crdownload")
target = os.path.join(downloads, "Dokument.pdf")
make_pdf(part, "Etikett 1")
assert no_event(2.0), ".crdownload darf nicht gemeldet werden"
os.replace(part, target)
ev = q.get(timeout=10)
assert ev == ("datei", target, "download"), ev
print("Download gemeldet:", os.path.basename(ev[1]))

# Herkunftsmarke schreiben -> Aenderungsdatum neu, Inhalt gleich -> nicht noch einmal melden
before = os.stat(target).st_mtime
time.sleep(0.05)
with open(target + ":Zone.Identifier", "w") as f:
    f.write("[ZoneTransfer]\nZoneId=3\n")
assert os.stat(target).st_mtime != before, "NTFS sollte das Aenderungsdatum setzen"
assert no_event(), "Herkunftsmarke darf keine zweite Meldung ausloesen"
print("Herkunftsmarke: keine zweite Meldung")

# Gleicher Name, neuer Inhalt (Datei ersetzt) -> wieder melden
time.sleep(0.05)
make_pdf(target, "Etikett 2 – anderer Inhalt")
ev = q.get(timeout=10)
assert ev == ("datei", target, "download"), ev
print("Ersetzte Datei mit neuem Inhalt: gemeldet")
w.stop.set()
print("ALLE PRUEFUNGEN OK")
