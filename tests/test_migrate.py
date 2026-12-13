"""Umzug von Etikettomat (bis 0.4.x) zu Labeldrop (labeldrop/migrate.py) – ohne echte Drucker.
  .venv\\Scripts\\python.exe tests\\test_migrate.py

Prüft: Einstellungen, Archiv, Verlauf, Doppeldruck-Schutz, Protokoll und Eingangsordner ziehen um; gespeicherte Pfade
werden umgeschrieben; Belegtes (das laufende Setup im alten Update-Ordner) bleibt liegen und zieht beim nächsten Start
nach; nichts wird überschrieben; der alte virtuelle Drucker schreibt weiter in seinen Ordner; die Wahl im Setup
(installer.json) landet in den Einstellungen.
"""
import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
tmp = tempfile.mkdtemp(prefix="labeldrop_umzug_")
ROAMING, LOCAL = os.path.join(tmp, "Roaming"), os.path.join(tmp, "Local")
os.environ["APPDATA"], os.environ["LOCALAPPDATA"] = ROAMING, LOCAL

from labeldrop import common, config, migrate, printer  # noqa: E402

OLD_R, OLD_L = os.path.join(ROAMING, "Etikettomat"), os.path.join(LOCAL, "Etikettomat")
NEW_R, NEW_L = os.path.join(ROAMING, "Labeldrop"), os.path.join(LOCAL, "Labeldrop")
assert (config.APPDATA, config.LOCALDATA) == (NEW_R, NEW_L), (config.APPDATA, config.LOCALDATA)
assert migrate.old_dirs() == (OLD_R, OLD_L)


def put(path, data="x"):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(data if isinstance(data, str) else json.dumps(data))


def read(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


# -------------------------------------------------------------------------------- Pfade umschreiben
pairs = [(OLD_L, NEW_L)]
assert migrate.rewrite_paths(OLD_L.upper() + "\\archiv\\a.png", pairs) == NEW_L + "\\archiv\\a.png"
assert migrate.rewrite_paths(OLD_L + "X\\a.png", pairs) == OLD_L + "X\\a.png"           # nur ganze Ordnernamen
assert migrate.rewrite_paths(OLD_L, pairs) == NEW_L
assert migrate.rewrite_paths({"a": [OLD_L + "/b", 3, None]}, pairs) == {"a": [NEW_L + "/b", 3, None]}
print("Pfade: ganze Ordner, Groß-/Kleinschreibung egal, in Listen und Objekten")

# -------------------------------------------------------------------------------- 1. Start: Setup läuft noch
old_cfg = dict(config.DEFAULTS, theme="light", updates="melden", virtual_printer=migrate.LEGACY_PRINTER,
               spool_folder=os.path.join(OLD_L, "spool"), archive_folder=os.path.join(OLD_L, "archiv"),
               watch_folders=[os.path.join(tmp, "Downloads")])
put(os.path.join(OLD_R, "config.json"), old_cfg)
put(os.path.join(OLD_L, "archiv", "2026-12-01_101010_dhl_1_1.png"), "bild")
put(os.path.join(OLD_L, "verlauf.json"), [{"id": 1, "pngs": [os.path.join(OLD_L.lower(), "archiv", "a.png")]}])
put(os.path.join(OLD_L, "gedruckt.json"), {"version": 2, "etiketten": [], "dateien": []})
put(os.path.join(OLD_L, "etikettomat.log"), "alt\n")
put(os.path.join(OLD_L, "spool", "eingang", "20261201__x.pdf"), "pdf")
put(os.path.join(OLD_L, "spool", "drucker.pdf"), "pdf")
put(os.path.join(OLD_L, "webview", "EBWebView", "Local State"), "{}")
setup = os.path.join(OLD_L, "updates", "Labeldrop-Setup-0.5.0.exe")
put(setup, "MZ")
put(os.path.join(NEW_L, "labeldrop.log"), "neu\n")         # setup_logging() war schon da

held = open(setup, "rb") if sys.platform == "win32" else None   # wie das laufende Setup: Ordner belegt
notes = migrate.run()
print(" |", "\n | ".join(notes))
assert not os.path.exists(OLD_R), "alter Einstellungsordner muss weg sein"
cfg = read(os.path.join(NEW_R, "config.json"))
assert cfg["theme"] == "light" and cfg["updates"] == "melden", cfg
assert cfg["spool_folder"] == os.path.join(NEW_L, "spool") and cfg["archive_folder"] == os.path.join(NEW_L, "archiv")
assert cfg["watch_folders"] == [os.path.join(tmp, "Downloads")], cfg["watch_folders"]
assert read(os.path.join(NEW_L, "verlauf.json"))[0]["pngs"] == [os.path.join(NEW_L, "archiv", "a.png")]
for rel in ("archiv/2026-12-01_101010_dhl_1_1.png", "gedruckt.json", "etikettomat.log", "labeldrop.log",
            "spool/eingang/20261201__x.pdf", "spool/drucker.pdf"):
    assert os.path.isfile(os.path.join(NEW_L, *rel.split("/"))), rel
assert not os.path.exists(os.path.join(NEW_L, "webview")), "WebView2-Profil wird neu angelegt, nicht umgezogen"
assert not os.path.exists(os.path.join(OLD_L, "webview")), "altes WebView2-Profil gelöscht"
if held:
    assert os.path.isfile(setup), "das laufende Setup bleibt liegen"
    assert sorted(os.listdir(OLD_L)) == ["updates"], os.listdir(OLD_L)
    assert any("bleiben vorerst" in n for n in notes), notes
    held.close()
    print("1. Start: alles umgezogen, Pfade umgeschrieben – nur der belegte Update-Ordner bleibt")

    # ---------------------------------------------------------------------------- 2. Start: Setup ist fertig
    notes = migrate.run()
    assert not os.path.exists(OLD_L), os.listdir(OLD_L)
    assert os.path.isfile(os.path.join(NEW_L, "updates", "Labeldrop-Setup-0.5.0.exe"))
    print("2. Start: Rest umgezogen, alte Ordner weg")
assert not os.path.exists(OLD_L)
assert migrate.run() == [], "danach ist nichts mehr zu tun"

# -------------------------------------------------------------------------------- nichts überschreiben
put(os.path.join(OLD_R, "config.json"), dict(config.DEFAULTS, theme="dark"))
put(os.path.join(OLD_L, "archiv", "neu.png"), "bild2")
notes = migrate.run()
assert read(os.path.join(NEW_R, "config.json"))["theme"] == "light", "vorhandene Einstellungen bleiben"
assert os.path.isfile(os.path.join(NEW_L, "archiv", "neu.png")), "neue Dateien kommen dazu"
assert os.path.isfile(os.path.join(OLD_R, "config.json")) and any("bleiben" in n for n in notes), notes
os.remove(os.path.join(OLD_R, "config.json"))
migrate.run()
assert not os.path.exists(OLD_R)
print("Vorhandenes wird nie überschrieben, neue Dateien kommen dazu")

# -------------------------------------------------------------------------------- der alte Drucker druckt weiter
port = os.path.join(OLD_L, "spool", "drucker.pdf")
put(port, "pdf")
put(os.path.join(OLD_L, "spool", "eingang", "y.pdf"), "pdf")
migrate.run(legacy_port=port)
assert os.path.isfile(port), "Ausgabedatei des alten Druckers bleibt"
assert os.path.isfile(os.path.join(NEW_L, "spool", "eingang", "y.pdf"))
os.remove(port)
assert migrate.run(legacy_port=port) == [], "kein Hin und Her bei jedem Start"
assert os.path.isdir(os.path.dirname(port)), "der Ordner bleibt, damit der alte Drucker schreiben kann"
put(port, "letzter Auftrag des alten Druckers")
put(os.path.join(NEW_L, "spool", "drucker.pdf"), "Auftrag des neuen Druckers")
migrate.run()                                              # Drucker neu eingerichtet: jetzt darf alles weg
assert not os.path.exists(OLD_L), os.listdir(OLD_L)
with open(os.path.join(NEW_L, "spool", "drucker.pdf"), encoding="utf-8") as f:
    assert f.read() == "Auftrag des neuen Druckers"
print("Alter Drucker: seine Ausgabedatei und ihr Ordner bleiben, bis er ersetzt ist")

# -------------------------------------------------------------------------------- welcher virtuelle Drucker?
NEW_P, OLD_P = migrate.PRINTER, migrate.LEGACY_PRINTER
for vp, have, want in ((NEW_P, [OLD_P], OLD_P),           # nach dem Update: der alte arbeitet weiter
                       (OLD_P, [OLD_P], OLD_P),
                       (OLD_P, [NEW_P], NEW_P),           # neu eingerichtet
                       (OLD_P, [NEW_P, OLD_P], NEW_P),
                       (OLD_P, [], NEW_P),                # keiner mehr: den neuen anbieten
                       (NEW_P, [], NEW_P),
                       ("Mein PDF-Drucker", [OLD_P], "Mein PDF-Drucker")):
    c = {"virtual_printer": vp}
    assert migrate.sync_printer(c, have) == (want != vp) and c["virtual_printer"] == want, (vp, have, c)
print("Virtueller Drucker: der alte gilt, bis der neue eingerichtet ist")

# -------------------------------------------------------------------------------- Programmstart
calls = []
printer.printer_names = lambda: [OLD_P]
printer.port_file = lambda name: calls.append(name) or port
put(os.path.join(NEW_R, "config.json"), dict(config.DEFAULTS))     # Standard: „Versandetikett (Labeldrop)“
migrate.on_start()
assert read(os.path.join(NEW_R, "config.json"))["virtual_printer"] == OLD_P and calls == [OLD_P]
assert os.path.isdir(os.path.dirname(port))
w = common.Watcher(config.load(), None)
assert w.printer_file == port, w.printer_file                     # nimmt die Aufträge des alten Druckers an
printer.printer_names = lambda: (_ for _ in ()).throw(OSError("kein Spooler"))
migrate.on_start()                                                  # ohne Druckerliste: nichts am Drucker ändern
assert read(os.path.join(NEW_R, "config.json"))["virtual_printer"] == OLD_P
printer.port_file = lambda name: None
w = common.Watcher(dict(config.load(), spool_folder=os.path.join(tmp, "s")), None)
assert w.printer_file == os.path.join(tmp, "s", "drucker.pdf"), w.printer_file
print("Programmstart: Umzug, Drucker abgleichen; der Watcher liest, wohin der Drucker schreibt")

# -------------------------------------------------------------------------------- Wahl im Setup
# Neuinstallation, Etikettomat war schon da (Daten beim Deinstallieren behalten): Der Programmstart liest die
# Einstellungen vor dem Umzug (config.load) – die Wahl darf erst danach gespeichert werden, sonst bliebe die alte
# config.json im alten Ordner liegen.
os.remove(os.path.join(NEW_R, "config.json"))
put(os.path.join(OLD_R, "config.json"), dict(config.DEFAULTS, theme="light", updates="melden"))
put(config.INSTALLER_PATH, chr(0xFEFF) + '{"updates": "aus", "theme": "hell", "printer": "x"}')   # mit BOM
assert config.load()["updates"] == "auto" and os.path.exists(config.INSTALLER_PATH), "load() ändert nichts"
migrate.on_start()
c = read(os.path.join(NEW_R, "config.json"))
assert c["updates"] == "aus" and c["theme"] == "light" and c["printer"] == config.DEFAULTS["printer"], c
assert not os.path.exists(config.INSTALLER_PATH) and not os.path.exists(OLD_R)
put(config.INSTALLER_PATH, '{"updates": "irgendwas"}')
migrate.on_start()
assert config.load()["updates"] == "aus" and not os.path.exists(config.INSTALLER_PATH)
print("Setup-Wahl „Updates“: nach dem Umzug übernommen, alte Einstellungen bleiben, Unbekanntes ignoriert")

print("ALLE PRUEFUNGEN OK")
