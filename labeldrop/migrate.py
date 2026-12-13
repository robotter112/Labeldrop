"""Umzug von Etikettomat (so hieß Labeldrop bis 0.4.x) – beim Start, bis nichts Altes mehr übrig ist.

Etikettomat legte seine Daten in %APPDATA%\\Etikettomat (Einstellungen) und %LOCALAPPDATA%\\Etikettomat (Archiv,
Verlauf, Doppeldruck-Schutz, Protokoll, Eingangsordner, Updates, WebView2-Profil) ab. Labeldrop verschiebt alles in
seine eigenen Ordner und schreibt gespeicherte Pfade um. Was gerade belegt ist – das Setup des Updates läuft noch
aus dem alten Update-Ordner, wenn Labeldrop zum ersten Mal startet –, bleibt liegen und zieht beim nächsten Start
um; leere alte Ordner verschwinden. Schon Vorhandenes wird nie überschrieben.

Der virtuelle Drucker „Versandetikett (Etikettomat)“ bleibt, bis er neu eingerichtet wird: Dafür verlangt Windows
Administratorrechte, und ein stilles Update darf nicht danach fragen. Bis dahin nimmt Labeldrop seine Aufträge an
(er schreibt weiter in den alten Spool-Ordner, siehe sync_printer und printer.port_file).
"""
import errno
import json
import logging
import os
import shutil

from . import config

FORMER_NAME = "Etikettomat"
LEGACY_PRINTER = "Versandetikett (Etikettomat)"
PRINTER = config.DEFAULTS["virtual_printer"]
JSON_FILES = ("verlauf.json", "gedruckt.json")         # in LOCALDATA, mit Pfaden ins Archiv
DROP = "webview"                                       # WebView2-Profil: nur Zwischenspeicher, wird neu angelegt
DISPOSABLE = {"spool/drucker.pdf"}                     # letzter Druckauftrag: gibt es ihn schon neu, alten löschen
log = logging.getLogger("labeldrop")


def old_dirs():
    """(Einstellungen, Daten) von Etikettomat – zur Laufzeit, damit Tests die Umgebung umbiegen können."""
    return (os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), FORMER_NAME),
            os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), FORMER_NAME))


def _move(src, dst):
    """Verschieben ohne halbe Kopien: Auf demselben Laufwerk benennt Windows nur um – ist etwas darin belegt,
    scheitert das als Ganzes. Kopiert wird nur zwischen Laufwerken (umgeleitete Profilordner)."""
    try:
        os.rename(src, dst)
    except OSError as e:
        if getattr(e, "winerror", None) != 17 and e.errno != errno.EXDEV:   # 17: ERROR_NOT_SAME_DEVICE
            raise
        shutil.move(src, dst)


def _move_tree(src, dst, keep=frozenset(), rel=""):
    """Inhalt von src nach dst; Ordner, die es dort schon gibt, werden zusammengeführt, vorhandene Dateien bleiben.
    keep: relative Pfade (Kleinbuchstaben, „/“), die liegen bleiben sollen. -> (verschoben, übrig)"""
    moved = left = 0
    os.makedirs(dst, exist_ok=True)
    for e in list(os.scandir(src)):
        r = f"{rel}{e.name}".lower()
        target = os.path.join(dst, e.name)
        try:
            if r in keep:
                continue
            if e.is_dir(follow_symlinks=False):
                if os.path.lexists(target) or any(k.startswith(r + "/") for k in keep):
                    m, n = _move_tree(e.path, target, keep, r + "/")
                    moved, left = moved + m, left + n
                else:
                    _move(e.path, target)
                    moved += 1
            elif os.path.lexists(target):
                if r in DISPOSABLE:
                    os.remove(e.path)
                    moved += 1
                else:
                    left += 1                          # gibt es schon: nicht überschreiben
            else:
                _move(e.path, target)
                moved += 1
        except OSError as err:
            log.info("Umzug: %s bleibt vorerst liegen (%s)", e.path, err.strerror or err)
            left += 1
    return moved, left


def _remove_empty(path, protect=frozenset()):
    """Leere Ordner von unten her entfernen – nie etwas mit Inhalt, nie einen aus protect (normcase-Pfade)."""
    try:
        for e in list(os.scandir(path)):
            if e.is_dir(follow_symlinks=False):
                _remove_empty(e.path, protect)
        if os.path.normcase(os.path.abspath(path)) not in protect:
            os.rmdir(path)
    except OSError:
        pass


def rewrite_paths(obj, pairs):
    """Zeichenketten, die mit einem alten Ordner beginnen, auf den neuen umschreiben (Groß-/Kleinschreibung egal)."""
    if isinstance(obj, str):
        low = obj.lower()
        for old, new in pairs:
            o = old.rstrip("\\/").lower()
            if low == o or (low.startswith(o) and low[len(o)] in "\\/"):
                return new.rstrip("\\/") + obj[len(o):]
        return obj
    if isinstance(obj, list):
        return [rewrite_paths(x, pairs) for x in obj]
    if isinstance(obj, dict):
        return {k: rewrite_paths(v, pairs) for k, v in obj.items()}
    return obj


def _rewrite_file(path, pairs):
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return False
    new = rewrite_paths(data, pairs)
    if new == data:
        return False
    tmp = path + ".umzug"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(new, f, indent=2 if path.endswith("config.json") else 1, ensure_ascii=False)
    os.replace(tmp, path)
    return True


def legacy_port_keep(local_old, port_file):
    """Die Ausgabedatei des alten Druckers bleibt, wo er hinschreibt, solange es ihn gibt."""
    if not port_file:
        return frozenset()
    try:
        rel = os.path.relpath(port_file, local_old)
    except ValueError:                                  # anderes Laufwerk
        return frozenset()
    if rel.startswith(".."):
        return frozenset()
    return frozenset({rel.replace("\\", "/").lower()})


def run(legacy_port=None):
    """Umziehen, was noch in den Ordnern von Etikettomat liegt. legacy_port: Ausgabedatei des alten Druckers,
    falls es ihn noch gibt (printer.port_file). -> Meldungen fürs Protokoll (leer: nichts zu tun)"""
    roaming_old, local_old = old_dirs()
    pairs = [(local_old, config.LOCALDATA), (roaming_old, config.APPDATA)]
    keep = legacy_port_keep(local_old, legacy_port)
    # der Ordner, in den der alte Drucker schreibt, bleibt stehen (auch leer)
    protect = frozenset(os.path.normcase(os.path.abspath(os.path.join(local_old, *k.split("/")[:i])))
                        for k in keep for i in range(len(k.split("/"))))
    notes, seen = [], False
    for old, new in ((roaming_old, config.APPDATA), (local_old, config.LOCALDATA)):
        if not os.path.isdir(old) or os.path.normcase(os.path.abspath(old)) == os.path.normcase(os.path.abspath(new)):
            continue
        seen = True
        if old == local_old:
            # das WebView2-Profil nicht umziehen: Hängt noch ein WebView2-Prozess daran, käme nur ein Teil an
            moved, left = _move_tree(old, new, keep | {DROP})
            shutil.rmtree(os.path.join(old, DROP), ignore_errors=True)
        else:
            moved, left = _move_tree(old, new)
        _remove_empty(old, protect)
        if moved or left:
            notes.append(f"Umzug von {FORMER_NAME}: {moved} Einträge aus {old} übernommen"
                         + (f", {left} bleiben vorerst dort" if left else ""))
    if keep:
        os.makedirs(os.path.dirname(legacy_port), exist_ok=True)       # damit der alte Drucker sofort druckt
    if seen:
        changed = [os.path.basename(p) for p in [config.CONFIG_PATH] + [os.path.join(config.LOCALDATA, j)
                                                                         for j in JSON_FILES]
                   if os.path.isfile(p) and _rewrite_file(p, pairs)]
        if changed:
            notes.append(f"Pfade umgeschrieben in: {', '.join(changed)}")
    for n in notes:
        log.info(n)
    return notes


def on_start():
    """Beim Programmstart der einzigen Instanz: umziehen, virtuellen Drucker abgleichen, Einstellungen speichern."""
    try:
        from . import printer
        names = printer.printer_names()
    except Exception:                       # noqa: BLE001 - ohne Druckerliste nichts am Drucker ändern
        names = None
    legacy_port = printer.port_file(LEGACY_PRINTER) if names and LEGACY_PRINTER in names else None
    try:                                    # nichts davon darf den Programmstart verhindern
        run(legacy_port)
    except Exception:                       # noqa: BLE001
        log.exception("Umzug von %s", FORMER_NAME)
    try:
        cfg = config.load()
        if config.apply_installer_choice(cfg):  # erst jetzt: die umgezogene config.json ist schon da
            log.info("Wahl aus dem Setup übernommen: Updates %s", cfg.get("updates"))
        if names is not None and sync_printer(cfg, names):
            log.info("Virtueller Drucker: %s", cfg["virtual_printer"])
            config.save(cfg)
    except Exception:                       # noqa: BLE001
        log.exception("Einstellungen nach dem Umzug")


def sync_printer(cfg, printers):
    """Welchen virtuellen Drucker nimmt Labeldrop an? Der alte zählt, bis der neue eingerichtet ist.
    printers: Namen der vorhandenen Drucker. -> True, wenn cfg geändert wurde (speichern!)"""
    vp = cfg.get("virtual_printer") or PRINTER
    if vp == LEGACY_PRINTER and (PRINTER in printers or LEGACY_PRINTER not in printers):
        want = PRINTER                  # neu eingerichtet – oder gar keiner mehr: dann den neuen anbieten
    elif vp == PRINTER and PRINTER not in printers and LEGACY_PRINTER in printers:
        want = LEGACY_PRINTER           # nach dem Update: der alte arbeitet weiter
    else:
        want = vp
    if want != cfg.get("virtual_printer"):
        cfg["virtual_printer"] = want
        log.info("Virtueller Drucker: %s", want)
        return True
    return False
