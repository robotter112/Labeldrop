"""Zustand und Ablauf des Labeldrop – ohne Oberflaeche (wird von der Web-Oberflaeche benutzt, ist testbar).

Liste der Etiketten, Rollen, Schneide-Modi, Drucken mit Rollenwechsel, Verlauf/Nachdruck, Einstellungen.
Alle oeffentlichen Methoden sind threadsicher (die Oberflaeche ruft aus eigenen Threads).
"""
import base64
import io
import json
import logging
import os
import queue
import re
import shutil
import sys
import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from PIL import Image, ImageDraw, ImageFont

from . import __version__, config, dedupe, i18n, migrate, pipeline, printer, render
from .i18n import date_time, percent, short_time, t, tn
from .common import file_hash

FROZEN = bool(getattr(sys, "frozen", False))          # installiertes Programm (EXE) statt Quellordner
PACKAGE_DIR = os.path.dirname(os.path.abspath(__file__))
PROGRAM_DIR = os.path.dirname(sys.executable) if FROZEN else os.path.dirname(PACKAGE_DIR)

log = logging.getLogger("labeldrop")
# Formatname mit zwei Maßen: "RD 102mm x 152mm", "4.00x6.00in", "100 x 50 mm" (nicht "RD 102mm", "A4")
SIZE_NAME = re.compile(r"\d\s*(?:mm|cm|in|\")?\s*[x×*]\s*\d", re.I)

FILE_TYPES = (".pdf", ".png", ".jpg", ".jpeg", ".gif")
CUT_ORDER = ["jedes", "bogen", "alle5", "alle10", "nie"]
CUT_SHORT = {"jedes": "Jedes", "bogen": "Bogen", "alle5": "Alle 5", "alle10": "Alle 10", "nie": "Nie",
             "treiber": "Treiber"}
CUT_TEXT = {"jedes": "jedes Etikett einzeln geschnitten", "bogen": "als Bogen am Stück, ein Schnitt am Ende",
            "alle5": "in Streifen à 5 geschnitten", "alle10": "in Streifen à 10 geschnitten",
            "nie": "gar nicht geschnitten", "treiber": "wie im Druckertreiber eingestellt"}


def cut_short(mode):
    return t(CUT_SHORT.get(mode, mode))


def cut_text(mode):
    return t(CUT_TEXT.get(mode, ""))
STARTUP_DIR = os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs\Startup")
STARTUP_LNK = os.path.join(STARTUP_DIR, "Labeldrop.lnk")
LEGACY_STARTUP_LNK = os.path.join(STARTUP_DIR, "Etikettomat.lnk")          # bis 0.4.x


def display_name(path):
    return os.path.basename(path).split("__", 1)[-1].replace(".in_arbeit", "")


def expand_paths(paths):
    out = []
    for p in paths:
        if os.path.isdir(p):
            out += sorted(os.path.join(p, f) for f in os.listdir(p) if f.lower().endswith(FILE_TYPES))
        elif os.path.isfile(p):
            out.append(p)
    return out


def disk_version():
    """Version, die gerade auf der Platte liegt (Start aus dem Quellordner) – None im installierten Programm."""
    import re
    if FROZEN:
        return None
    try:
        with open(os.path.join(PACKAGE_DIR, "__init__.py"), encoding="utf-8-sig") as f:
            m = re.search(r'^__version__\s*=\s*["\']([^"\']+)["\']', f.read(), re.M)
        return m.group(1) if m else None
    except OSError:
        return None


def png_data_url(img, max_h=None):
    im = img.convert("L")
    if max_h and im.height > max_h:
        im = im.resize((max(1, round(im.width * max_h / im.height)), max_h), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


class JsonStore:
    def __init__(self, path, default):
        self.path = path
        try:
            with open(path, encoding="utf-8") as f:
                self.data = json.load(f)
        except Exception:
            self.data = default

    def save(self):
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.data, f, ensure_ascii=False, indent=1)
            os.replace(tmp, self.path)
        except OSError:
            log.exception("speichern %s", self.path)


@dataclass
class Item:
    id: str
    path: str
    origin: str
    job: object
    checked: bool
    hash: str
    printed_before: object = None  # dedupe.Match: schon einmal gedruckt (an den Codes erkannt)
    suspicious: bool = False
    thumb: str = None
    label_index: int = 0          # Position des Etiketts innerhalb der Datei
    extra: list = field(default_factory=list)

    @property
    def roll(self):
        return self.job.plan.media.id

    @property
    def codes(self):
        return job_codes(self.job)


def job_codes(job):
    """Die im Original gelesenen Codes eines Etiketts [(Format, Text)] – sein Fingerabdruck."""
    return list(job.check.source) if job.check is not None else []


class Service:
    def __init__(self, cfg=None, on_event=None):
        self.cfg = cfg or config.load()
        self.on_event = on_event or (lambda kind, payload=None: None)
        self.lock = threading.RLock()
        self.items = []
        self.undo_items = None
        self.pending = 0
        self.message = None
        self._msg_id = 0
        self.updater = None                    # wird von der Oberflaeche gesetzt (updater.Updater)
        self.history = JsonStore(os.path.join(config.LOCALDATA, "verlauf.json"), [])
        self._hcache = {}                      # (Archivbild, Seitenlänge) -> (Data-URL, quer?) für „Zuletzt gedruckt“
        self.printed = dedupe.PrintedRegistry(os.path.join(config.LOCALDATA, "gedruckt.json"), self.history.data)
        self.todo = queue.Queue()
        self._media = None
        threading.Thread(target=self._work, daemon=True, name="analyse").start()
        threading.Thread(target=self._cleanup_archive, daemon=True, name="archiv").start()

    # ------------------------------------------------------------------ Grundlagen
    def media(self):
        if self._media is None:
            self._media = config.media_list(self.cfg)
        return self._media

    def roll(self, mid):
        return next((m for m in self.media() if m.id == mid), self.media()[0])

    def cut_mode(self, mid):
        m = self.roll(mid)
        return m.cut if m.cut in CUT_TEXT else "jedes"

    def _changed(self):
        self.on_event("changed")

    def _say(self, text, kind="ok", undo=False):
        self._msg_id += 1
        self.message = {"id": self._msg_id, "text": text, "kind": kind, "undo": bool(undo)}
        log.info("Meldung: %s", text)

    def _save_cfg(self):
        try:
            config.save(self.cfg)
        except OSError:
            log.exception("config speichern")

    # ------------------------------------------------------------------ Dateien aufnehmen
    def add_paths(self, paths, origin="manuell"):
        paths = expand_paths(paths)
        with self.lock:
            for p in paths:
                self.pending += 1
                self.todo.put((p, origin))
        if paths:
            self._changed()
            if origin not in ("download",):
                self.on_event("show")
        return len(paths)

    def _work(self):
        while True:
            path, origin = self.todo.get()
            jobs, h, err = [], None, None
            try:
                skip = False
                if origin == "download":
                    import pymupdf
                    skip = os.path.getsize(path) > 20e6 or pymupdf.open(path).page_count > 10
                if not skip:
                    h = file_hash(path)
                    jobs = pipeline.process(path, self.cfg, source_name=path)
            except Exception as e:
                log.exception("Analyse %s", path)
                err = e
            with self.lock:
                self.pending = max(0, self.pending - 1)
                shown = self._integrate(path, origin, jobs, h, err)
            self._changed()
            if shown and origin == "download":
                self.on_event("show")

    def _integrate(self, path, origin, jobs, h, err):
        name = display_name(path)
        if err is not None:
            self._say(t("Nicht lesbar: {name}", name=name), "error")
            self._drop_temp(path)
            return False
        if origin == "download":
            jobs = [j for j in jobs if j.label.kind != "unbekannt" and
                    (j.label.kind == "internetmarke" or (j.check is not None and j.check.source))]
            if not jobs:
                log.info("kein Versandetikett: %s", path)
                return False
        if not jobs:
            self._say(t("Kein Etikett gefunden in {name}", name=name), "warn")
            self._drop_temp(path)
            return False
        dedupe_on = self.cfg.get("dedupe", True)
        new, in_list = [], 0
        for n, j in enumerate(jobs):
            codes = job_codes(j)
            if self._in_list(codes, h, n):
                in_list += 1
                continue
            before = self.printed.find(codes, h, n) if dedupe_on else None
            suspicious = j.label.kind == "unbekannt" and not codes
            it = Item(uuid.uuid4().hex[:10], path, origin, j, before is None and not suspicious, h, before,
                      suspicious, label_index=n)
            new.append(it)
            if before:
                log.info("schon gedruckt: %s S.%d – %s", name, j.label.page + 1, before.text)
        if not new:
            log.info("schon in der Liste: %s (%s)", name, origin)
            self._say(t("Schon in der Liste: {name}", name=name), "warn")
            self._drop_temp(path)
            return False
        if in_list:
            self._say(t("{n} von {total} Etiketten aus {name} waren schon in der Liste", n=in_list, total=len(jobs),
                        name=name), "warn")
        self.items += new
        log.info("geladen: %s (%s), %d Etikett(en)", name, origin, len(new))
        if origin == "drucker" and self.cfg.get("autoprint_virtual_printer") and \
                all(it.checked and it.job.check is not None and it.job.check.ok for it in new):
            for roll in {it.roll for it in new}:
                if roll == self.cfg.get("loaded_media", "paket"):
                    self._print_items(roll, [it for it in new if it.roll == roll])
        return True

    def _in_list(self, codes, h, index):
        """Steht dieses Etikett schon in der Liste? An den Codes erkannt, ohne Codes an Datei + Position."""
        for it in self.items:
            if codes and dedupe.compare(codes, it.codes):
                return True
            if not codes and h and it.hash == h and it.label_index == index:
                return True
        return False

    # ------------------------------------------------------------------ Liste bearbeiten
    def _find(self, iid):
        return next((it for it in self.items if it.id == iid), None)

    def toggle(self, iid, value=None):
        with self.lock:
            it = self._find(iid)
            if it:
                it.checked = (not it.checked) if value is None else bool(value)
        self._changed()

    def set_group_checked(self, roll, value):
        with self.lock:
            for it in self.items:
                if it.roll == roll:
                    it.checked = bool(value)
        self._changed()

    def remove(self, iid):
        with self.lock:
            it = self._find(iid)
            if not it:
                return
            self.undo_items = list(self.items)
            self.items = [x for x in self.items if x.id != iid]
            self._say(t("„{title}“ entfernt", title=it.job.label.title), "ok", undo=True)
        self._changed()

    def clear(self):
        with self.lock:
            if not self.items:
                return
            self.undo_items = list(self.items)
            self.items = []
            self._say(t("Liste geleert"), "ok", undo=True)
        self._changed()

    def undo(self):
        with self.lock:
            if self.undo_items is not None:
                self.items = self.undo_items
                self.undo_items = None
                self.message = None
        self._changed()

    def move(self, iid, direction):
        with self.lock:
            idx = next((k for k, x in enumerate(self.items) if x.id == iid), -1)
            if idx < 0:
                return
            j = idx + (1 if direction > 0 else -1)
            while 0 <= j < len(self.items) and self.items[j].roll != self.items[idx].roll:
                j += 1 if direction > 0 else -1
            if 0 <= j < len(self.items):
                self.items[idx], self.items[j] = self.items[j], self.items[idx]
        self._changed()

    def reorder(self, roll, ids):
        """Neue Reihenfolge der Etiketten einer Rolle (Liste der IDs)."""
        with self.lock:
            group = [it for it in self.items if it.roll == roll]
            by_id = {it.id: it for it in group}
            ordered = [by_id[i] for i in ids if i in by_id] + [it for it in group if it.id not in ids]
            it_iter = iter(ordered)
            self.items = [next(it_iter) if it.roll == roll else it for it in self.items]
        self._changed()

    def set_item_roll(self, iid, roll):
        """Einzelnes Etikett auf eine andere Rolle legen (neu berechnet)."""
        with self.lock:
            it = self._find(iid)
            if not it or it.roll == roll:
                return
            path, index = it.path, it.label_index
        jobs = pipeline.process(path, self.cfg, forced_media=roll, source_name=path)
        with self.lock:
            it = self._find(iid)
            if it and index < len(jobs):
                it.job = jobs[index]
                it.thumb = None
                self._say(t("„{title}“ auf {roll}", title=it.job.label.title, roll=it.job.plan.media.name))
        self._changed()

    def set_loaded(self, roll):
        with self.lock:
            self.cfg["loaded_media"] = roll
            self._save_cfg()
        self._changed()

    def set_cut(self, roll, mode):
        if mode not in CUT_TEXT:
            return
        with self.lock:
            for m in self.cfg["media"]:
                if m["id"] == roll:
                    m["cut"] = mode
            self._media = None
            self._save_cfg()
        self._changed()

    def _drop_temp(self, path):
        if path.endswith(".in_arbeit") and not any(it.path == path for it in self.items):
            try:
                os.remove(path)
            except OSError:
                pass

    # ------------------------------------------------------------------ Bilder fuer die Oberflaeche
    def thumb(self, iid):
        with self.lock:
            it = self._find(iid)
            if not it:
                return None
            if it.thumb is None:
                it.thumb = png_data_url(it.job.image, max_h=420)
            return it.thumb

    def details(self, iid):
        with self.lock:
            it = self._find(iid)
            if not it:
                return None
            j = it.job
            codes = [{"format": fmt, "text": txt, "ok": (fmt, txt) not in set(j.check.missing)}
                     for fmt, txt in (j.check.source if j.check else [])]
            return {"id": it.id, "image": png_data_url(j.image), "title": j.label.title,
                    "file": display_name(it.path), "page": j.label.page + 1, "roll": it.roll,
                    "scale": percent(j.plan.scale), "codes": codes,
                    "notes": self._notes(it), "rebuild": j.info}

    # ------------------------------------------------------------------ Zuletzt gedruckt: Mosaik
    def _history_entry(self, hid):
        with self.lock:
            e = next((x for x in self.history.data if x["id"] == hid), None)
            return dict(e) if e else None

    def _archive_image(self, path, max_side):
        """Druckbild aus dem Archiv als (Data-URL, quer?) – längste Seite höchstens max_side, zwischengespeichert.
        (None, False), wenn es fehlt."""
        key = (path, max_side)
        if not os.path.isfile(path):          # inzwischen gelöscht (Aufbewahrungsfrist): nicht aus dem Zwischenspeicher
            self._hcache.pop(key, None)
            return None, False
        hit = self._hcache.get(key)
        if hit is None:
            try:
                with Image.open(path) as im:
                    wide = im.width > im.height
                    h = max_side if not wide else max(1, round(max_side * im.height / im.width))
                    hit = (png_data_url(im, max_h=h), wide)
            except (OSError, ValueError):     # gelöscht (Aufbewahrungsfrist), verschoben, beschädigt
                return None, False
            if len(self._hcache) > 400:
                self._hcache.clear()
            self._hcache[key] = hit
        return hit

    def history_preview(self, hid, count=3, max_side=200):
        """Die ersten Druckbilder eines Eintrags klein – für die Kachel im Mosaik „Zuletzt gedruckt“.
        Außerhalb der Sperre gerechnet: Ein laufender Druck hält sie, die Oberfläche soll trotzdem Bilder bekommen."""
        e = self._history_entry(hid)
        if not e:
            return None
        pngs = e.get("pngs") or []
        found = [x for x in (self._archive_image(p, max_side) for p in pngs[:count]) if x[0]]
        return {"id": hid, "images": [u for u, _ in found], "wide": bool(found) and found[0][1], "total": len(pngs)}

    def history_details(self, hid, max_side=640):
        """Alle Druckbilder eines Eintrags groß, mit Titel je Etikett – zum Ansehen und Nachdrucken."""
        e = self._history_entry(hid)
        if not e:
            return None
        pngs = e.get("pngs") or []
        titles = [t(x) for x in e.get("titles") or []]     # beim Drucken gespeichert: Standardtitel übersetzen
        if len(titles) != len(pngs):        # ein Bild ließ sich damals nicht sichern: Zuordnung unsicher
            titles = [""] * len(pngs)
        images = [{"src": self._archive_image(p, max_side)[0], "title": title} for p, title in zip(pngs, titles)]
        return {"id": hid, "when": date_time(datetime.fromisoformat(e["ts"])),
                "text": f"{e['count']} × {self.roll(e['roll']).name}",
                "roll": self.roll(e["roll"]).name, "cut": cut_text(e["cut"]), "count": e["count"],
                "images": images, "missing": sum(1 for x in images if not x["src"])}

    # ------------------------------------------------------------------ Drucken
    def _selected(self, roll):
        return [it for it in self.items if it.roll == roll and it.checked]

    def print_selected(self):
        """Druckt alles fuer die eingelegte Rolle. Liefert {'printed': n, 'swap': {...}|None}."""
        with self.lock:
            loaded = self.cfg.get("loaded_media", "paket")
            printed = 0
            if self._selected(loaded):
                printed = self._print_items(loaded, self._selected(loaded))
                if printed is None:
                    self._changed()
                    return {"printed": 0, "swap": None, "error": True}
            other = next((m.id for m in self.media() if m.id != loaded and self._selected(m.id)), None)
            swap = None
            if other:
                swap = {"roll": other, "name": self.roll(other).name, "count": len(self._selected(other)),
                        "cut": cut_text(self.cut_mode(other)), "printed": printed}
            elif printed:
                self._say(tn(printed, "{n} Etikett gedruckt", "{n} Etiketten gedruckt"))
        self._changed()
        return {"printed": printed, "swap": swap}

    def print_roll(self, roll):
        """Nach dem Rollenwechsel: Rolle als eingelegt merken und deren Auswahl drucken."""
        with self.lock:
            self.cfg["loaded_media"] = roll
            self._save_cfg()
            n = self._print_items(roll, self._selected(roll)) or 0
            rest = next((m.id for m in self.media() if m.id != roll and self._selected(m.id)), None)
            swap = None
            if rest:
                swap = {"roll": rest, "name": self.roll(rest).name, "count": len(self._selected(rest)),
                        "cut": cut_text(self.cut_mode(rest)), "printed": n}
        self._changed()
        return {"printed": n, "swap": swap}

    def _print_items(self, roll, its, cut_mode=None):
        if not its:
            return 0
        media = self.roll(roll)
        mode = cut_mode or self.cut_mode(roll)
        cut = config.CUT_MODES.get(mode, config.CUT_MODES["jedes"])[1]
        try:
            res = printer.print_images(self.cfg["printer"], media.form, [it.job.image for it in its],
                                       docname=tn(len(its), "Labeldrop ({n} Etikett)", "Labeldrop ({n} Etiketten)"), cut=cut)
        except Exception as e:
            log.exception("Druck")
            self._say(t("Druckfehler: {error}", error=e), "error")
            return None
        pngs = self._archive(its)
        entry = {"id": uuid.uuid4().hex[:10], "ts": datetime.now().isoformat(timespec="seconds"), "roll": roll,
                 "count": len(its), "cut": mode, "titles": [it.job.label.title for it in its], "pngs": pngs}
        self.history.data = [entry] + self.history.data[:99]
        self.history.save()
        for it in its:
            self.printed.add(it.codes, it.job.label.title, display_name(it.path), it.hash, it.label_index)
        self.printed.save()
        done = {it.id for it in its}
        self.items = [x for x in self.items if x.id not in done]
        for p in {it.path for it in its}:
            self._drop_temp(p)
        self.undo_items = None
        log.info("gedruckt: %d x %s, Schneiden %s, Ergebnis %s", len(its), media.name, mode, res)
        if cut is not None and res.get("cut_applied") is False:
            self._say(t("Gedruckt – aber die Schneide-Einstellung ließ sich nicht setzen (Treiber-Standard)"), "warn")
        self.on_event("printed", {"count": len(its), "roll": media.name})
        return len(its)

    def _archive(self, its):
        stamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
        d = self.cfg["archive_folder"]
        os.makedirs(d, exist_ok=True)
        copied, pngs = set(), []
        for n, it in enumerate(its, 1):
            base = os.path.join(d, f"{stamp}_{os.path.splitext(display_name(it.path))[0]}")
            if it.path not in copied:
                copied.add(it.path)
                try:      # Quelldatei kann inzwischen weg sein (z. B. im Download-Ordner geloescht)
                    shutil.copy2(it.path, base + (os.path.splitext(display_name(it.path))[1] or ".pdf"))
                except OSError as e:
                    log.warning("Archiv: Quelldatei nicht kopiert (%s): %s", e.__class__.__name__, it.path)
            try:          # das Druckbild ist im Speicher – fuer Nachdruck und Doppeldruck-Schutz immer sichern
                png = f"{base}_{it.job.label.page + 1}_{n}.png"
                it.job.image.save(png)
                pngs.append(png)
            except OSError:
                log.exception("Archiv")
        return pngs

    def reprint(self, hid, confirmed=False):
        with self.lock:
            e = next((x for x in self.history.data if x["id"] == hid), None)
            if not e:
                return {"printed": 0}
            if e["roll"] != self.cfg.get("loaded_media", "paket") and not confirmed:
                return {"printed": 0, "needs_roll": {"roll": e["roll"], "name": self.roll(e["roll"]).name,
                                                     "count": e["count"]}}
            imgs = []
            for p in e["pngs"]:
                try:
                    imgs.append(Image.open(p).convert("1"))
                except OSError:
                    pass
            if not imgs:
                self._say(t("Archivbilder fehlen – Nachdruck nicht möglich"), "error")
                self._changed()
                return {"printed": 0}
            self.cfg["loaded_media"] = e["roll"]
            self._save_cfg()
            media = self.roll(e["roll"])
            cut = config.CUT_MODES.get(e["cut"], config.CUT_MODES["jedes"])[1]
            try:
                printer.print_images(self.cfg["printer"], media.form, imgs, docname=t("Labeldrop (Nachdruck)"),
                                     cut=cut)
                self._say(tn(len(imgs), "{n} Etikett nachgedruckt", "{n} Etiketten nachgedruckt"))
            except Exception as ex:
                log.exception("Nachdruck")
                self._say(t("Druckfehler: {error}", error=ex), "error")
        self._changed()
        return {"printed": len(imgs)}

    def test_print(self, roll, count=2):
        """Testetiketten: zeigt Rolle und Schneide-Modus, z.B. 2 Stueck als Bogen = Messer-Test."""
        media = self.roll(roll)
        mode = self.cut_mode(roll)
        dpi = self.cfg["dpi"]
        W, H = round(media.w_mm / 25.4 * dpi), round(media.h_mm / 25.4 * dpi)
        try:
            big = ImageFont.truetype("segoeuib.ttf", max(18, H // 9))
            small = ImageFont.truetype("segoeui.ttf", max(14, H // 16))
        except OSError:
            big = small = ImageFont.load_default()
        imgs = []
        for n in range(1, count + 1):
            im = Image.new("1", (W, H), 1)
            d = ImageDraw.Draw(im)
            mx, my = round(media.margin_x_mm / 25.4 * dpi) + 6, round(media.margin_y_mm / 25.4 * dpi) + 6
            d.rectangle([mx, my, W - mx, H - my], outline=0, width=3)
            y = my + 14
            for text, font in ((t("Labeldrop-Test {n}/{count}", n=n, count=count), big), (media.name, small),
                               (t("Schneiden: {mode}", mode=cut_short(mode)), small),
                               (date_time(datetime.now()), small)):
                d.text((mx + 16, y), text, font=font, fill=0)
                y += (font.size if hasattr(font, "size") else 12) + 10
            imgs.append(im)
        with self.lock:
            try:
                res = printer.print_images(self.cfg["printer"], media.form, imgs, docname=t("Labeldrop (Test)"),
                                           cut=config.CUT_MODES[mode][1])
                ok = res.get("cut_applied") is not False
                self._say(t("{n} Testetiketten auf {roll} gedruckt – Schneiden: {cut}", n=count, roll=media.name,
                            cut=cut_text(mode))
                          if ok else t("Testdruck: Schneide-Einstellung ließ sich nicht setzen"), "ok" if ok else "warn")
            except Exception as e:
                log.exception("Testdruck")
                self._say(t("Druckfehler: {error}", error=e), "error")
        self._changed()

    # ------------------------------------------------------------------ Version / Neustart
    def restart_info(self):
        """Liegt eine andere Version auf der Platte als die laufende? -> {'running', 'on_disk'} oder None."""
        import time
        now = time.monotonic()
        cached = getattr(self, "_disk", None)
        if not cached or now - cached[0] > 10:
            cached = self._disk = (now, disk_version())
        v = cached[1]
        return {"running": __version__, "on_disk": v} if v and v != __version__ else None

    def is_idle(self):
        """Nichts in der Liste und nichts in Arbeit – ein Neustart verliert nichts."""
        with self.lock:
            return not self.items and not self.pending

    # ------------------------------------------------------------------ Zustand fuer die Oberflaeche
    def _notes(self, it):
        j = it.job
        out = []
        if it.printed_before:
            out.append({"kind": "warn", "text": t("{text} – zum Nachdruck anhaken.", text=it.printed_before.text)})
        if it.suspicious:
            out.append({"kind": "bad", "text": t("Sieht nicht wie ein Versandetikett aus – kein Versanddienst, keine "
                                                 "Barcodes. Mit der Lupe prüfen.")})
        for w in j.warnings:
            out.append({"kind": getattr(w, "kind", "warn"), "text": str(w)})     # i18n.Note: Art steht dabei
        return out

    def state(self):
        with self.lock:
            loaded = self.cfg.get("loaded_media", "paket")
            ok, st_text = self._printer_status()
            groups, parts, total = [], [], 0
            for m in self.media():
                its = [it for it in self.items if it.roll == m.id]
                sel = [it for it in its if it.checked]
                mode = self.cut_mode(m.id)
                total += len(sel)
                if sel:
                    parts.append(f"{len(sel)} × {m.name.split()[0]} ({cut_short(mode)})")
                cards = []
                for k, it in enumerate(its):
                    j = it.job
                    c = j.check
                    cards.append({
                        "id": it.id, "n": k + 1, "title": j.label.title, "file": display_name(it.path),
                        "page": j.label.page + 1, "pages": None, "checked": it.checked, "kind": j.label.kind,
                        "scale": percent(j.plan.scale),
                        "codes_total": len(c.source) if c else 0, "codes_ok": c.ok if c else None,
                        "codes_missing": len(c.missing) if c else 0,
                        "notes": self._notes(it), "w_mm": m.w_mm, "h_mm": m.h_mm,
                    })
                groups.append({
                    "id": m.id, "name": m.name, "loaded": m.id == loaded, "cut": mode,
                    "cut_text": cut_text(mode), "count": len(its), "selected": len(sel), "items": cards,
                    "w_mm": m.w_mm, "h_mm": m.h_mm,
                })
            hist = []
            today = datetime.now().date()
            for e in self.history.data[:12]:
                hist.append({"id": e["id"], "time": short_time(datetime.fromisoformat(e["ts"]), today),
                             "text": f"{e['count']} × {self.roll(e['roll']).name}", "cut": cut_text(e["cut"]),
                             "titles": ", ".join(dict.fromkeys(t(x) for x in e["titles"]))[:90], "count": e["count"],
                             "images": len(e.get("pngs") or [])})
            return {
                "version": __version__,
                "virtual_printer": self.cfg.get("virtual_printer") or config.DEFAULTS["virtual_printer"],
                "restart": self.restart_info(),
                "update": self.updater.snapshot() if self.updater else None,
                "printer": {"name": self.cfg["printer"], "ok": ok, "status": st_text},
                "loaded": loaded,
                "rolls": [{"id": m.id, "name": m.name} for m in self.media()],
                "groups": groups,
                "total_items": len(self.items),
                "selected": total,
                "selection_text": t("Wird gedruckt: {parts}", parts=" · ".join(parts)) if parts else
                                  (t("Nichts angehakt") if self.items else ""),
                "pending": self.pending,
                "history": hist,
                "message": self.message,
                "can_undo": self.undo_items is not None,
                "theme": self.cfg.get("theme", "dark"),
                "keep_open": bool(self.cfg.get("keep_open", True)),
                "cut_modes": [{"id": c, "label": cut_short(c)} for c in CUT_ORDER],
                "lang": i18n.current(),
            }

    def _printer_status(self):
        """Druckerstatus, hoechstens alle 3 s neu abgefragt."""
        import time
        now = time.monotonic()
        cached = getattr(self, "_pstat", None)
        if cached and cached[0] == self.cfg["printer"] and now - cached[1] < 3:
            return cached[2]
        res = printer.status_text(self.cfg["printer"])
        self._pstat = (self.cfg["printer"], now, res)
        return res

    # ------------------------------------------------------------------ Einstellungen
    def settings(self):
        with self.lock:
            prn = self.cfg["printer"]
            try:
                fm = printer.forms(prn)
                forms = [{"name": n, "w_mm": round(s[0] / 10, 1), "h_mm": round(s[1] / 10, 1)}
                         for n, (k, s) in fm.items() if s[1] > 0]
            except Exception:
                forms = []
            try:
                printers = printer.printer_names()
            except Exception:
                printers = [prn]
            vp = self.cfg.get("virtual_printer") or config.DEFAULTS["virtual_printer"]
            return {
                "version": __version__, "program_dir": PROGRAM_DIR, "data_dir": config.LOCALDATA,
                "settings_dir": config.APPDATA, "installed": FROZEN,
                "update": self.updater.snapshot() if self.updater else None,
                "printer": prn, "printers": printers, "forms": forms,
                "rolls": [{"id": m.id, "name": m.name, "form": m.form, "w_mm": m.w_mm, "h_mm": m.h_mm, "cut": m.cut,
                           "form_ok": any(f["name"] == m.form for f in forms)} for m in self.media()],
                "dpi": int(self.cfg["dpi"]),          # nach media(): Aufloesung aus dem Treiber
                "watch_downloads": bool(self.cfg.get("watch_downloads", True)),
                "accept_virtual_printer": bool(self.cfg.get("accept_virtual_printer", True)),
                "virtual_printer": vp,
                "virtual_printer_exists": vp in printers,
                "virtual_printer_legacy": vp == migrate.LEGACY_PRINTER,     # heißt noch wie bei Etikettomat
                "autostart": os.path.exists(STARTUP_LNK),
                "keep_open": bool(self.cfg.get("keep_open", True)),
                "dedupe": bool(self.cfg.get("dedupe", True)),
                "autoprint_virtual_printer": bool(self.cfg.get("autoprint_virtual_printer", False)),
                "trim_dhl_footer": bool(self.cfg.get("trim_dhl_footer", True)),
                "max_upscale": round(float(self.cfg.get("max_upscale", 1.5)) * 100),
                "stamp_scale": round(float(self.cfg.get("stamp_scale", 1.0)) * 100),
                "theme": self.cfg.get("theme", "dark"),
                "archive_days": int(self.cfg.get("archive_days", 90)),
                "archive_folder": self.cfg["archive_folder"],
                "cut_modes": [{"id": c, "label": cut_short(c)} for c in CUT_ORDER],
                "language": self.cfg.get("language", "auto") if self.cfg.get("language") in i18n.SETTINGS else "auto",
                "language_auto": i18n.detect(),          # was „Automatisch“ gerade bedeutet
            }

    def update_settings(self, patch):
        with self.lock:
            for key in ("watch_downloads", "accept_virtual_printer", "keep_open", "dedupe",
                        "autoprint_virtual_printer", "trim_dhl_footer"):
                if key in patch:
                    self.cfg[key] = bool(patch[key])
            if "theme" in patch and patch["theme"] in ("dark", "light", "system"):
                self.cfg["theme"] = patch["theme"]
            if patch.get("language") in i18n.SETTINGS:
                self.cfg["language"] = patch["language"]
                i18n.set_language(patch["language"])
                self._media = None                 # Standardnamen der Rollen („Paket 102x152“) neu übersetzen
                self._pstat = None                 # Druckerstatus ist übersetzter Text
            if patch.get("updates") in ("auto", "melden", "aus"):
                self.cfg["updates"] = patch["updates"]
                if self.updater:
                    self.updater.wake.set()
            if "max_upscale" in patch:
                self.cfg["max_upscale"] = max(1.0, min(2.0, int(patch["max_upscale"]) / 100))
            if "stamp_scale" in patch:
                self.cfg["stamp_scale"] = max(1.0, min(1.2, int(patch["stamp_scale"]) / 100))
            if "archive_days" in patch:
                self.cfg["archive_days"] = int(patch["archive_days"])
            if "printer" in patch and patch["printer"]:
                old, self.cfg["printer"] = self.cfg["printer"], patch["printer"]
                if old != self.cfg["printer"]:
                    self._match_forms(old)
                config.clear_cache()
                self._media = None
            if "autostart" in patch:
                self._set_autostart(bool(patch["autostart"]))
            self._save_cfg()
        self._changed()
        return self.settings()

    def _match_forms(self, old_printer, tolerance_mm=2.0):
        """Druckerwechsel: Die Formate der Rollen für den alten Drucker merken. Kennt der neue Treiber ein Format
        nicht, nimmt die Rolle das gemerkte Format dieses Druckers (falls er schon einmal gewählt war) oder sein
        gleich großes Format (z. B. "RD 102mm x 152mm" -> "4.00x6.00in"). Bei gleicher Größe gewinnt ein Name mit
        zwei Maßen ("RD 102mm x 152mm" vor "RD 102mm" = Endlosrolle und "Benutzerdefinierte Größe"), dann die
        Reihenfolge im Treiber. Ohne Passendes bleibt die Rolle, wie sie ist; die Einstellungen zeigen das an."""
        mem = self.cfg.setdefault("roll_forms", {})
        mem[old_printer] = {m["id"]: [m["form"], m["w_mm"], m["h_mm"]] for m in self.cfg["media"]}
        try:
            fm = printer.forms(self.cfg["printer"])
        except Exception:
            return
        known = mem.get(self.cfg["printer"], {})
        for m in self.cfg["media"]:
            back = known.get(m["id"])
            if back and back[0] in fm:
                m["form"], m["w_mm"], m["h_mm"] = back
                continue
            if m["form"] in fm:
                continue
            cands = []
            for i, (name, (k, (w, h))) in enumerate(fm.items()):
                d = max(abs(w / 10 - m["w_mm"]), abs(h / 10 - m["h_mm"]))
                if h > 0 and d <= tolerance_mm:
                    cands.append((d + (0 if SIZE_NAME.search(name) else 1.0), i, name, w / 10, h / 10))
            if cands:
                _, _, name, w, h = min(cands)
                log.info("Rolle %s: Format %s -> %s (%.1f x %.1f mm)", m["id"], m["form"], name, w, h)
                m["form"], m["w_mm"], m["h_mm"] = name, w, h

    def update_roll(self, rid, patch):
        with self.lock:
            for m in self.cfg["media"]:
                if m["id"] != rid:
                    continue
                if patch.get("name"):
                    m["name"] = str(patch["name"])[:40]
                if patch.get("cut") in CUT_TEXT:
                    m["cut"] = patch["cut"]
                if patch.get("form"):
                    fm = printer.forms(self.cfg["printer"])
                    if patch["form"] in fm:
                        k, (w, h) = fm[patch["form"]]
                        m["form"], m["w_mm"], m["h_mm"] = patch["form"], w / 10, h / 10
            config.clear_cache()
            self._media = None
            self._save_cfg()
        self._changed()
        return self.settings()

    def add_roll(self, form):
        with self.lock:
            fm = printer.forms(self.cfg["printer"])
            if form not in fm:
                return self.settings()
            k, (w, h) = fm[form]
            rid = "rolle-" + uuid.uuid4().hex[:6]
            self.cfg["media"].append({"id": rid, "name": form, "form": form, "w_mm": w / 10, "h_mm": h / 10,
                                      "cut": "jedes"})
            config.clear_cache()
            self._media = None
            self._save_cfg()
        self._changed()
        return self.settings()

    def remove_roll(self, rid):
        with self.lock:
            if len(self.cfg["media"]) > 1 and not any(it.roll == rid for it in self.items):
                self.cfg["media"] = [m for m in self.cfg["media"] if m["id"] != rid]
                if self.cfg.get("loaded_media") == rid:
                    self.cfg["loaded_media"] = self.cfg["media"][0]["id"]
                config.clear_cache()
                self._media = None
                self._save_cfg()
        self._changed()
        return self.settings()

    def _set_autostart(self, on):
        try:
            if on and not os.path.exists(STARTUP_LNK):
                import win32com.client
                lnk = win32com.client.Dispatch("WScript.Shell").CreateShortcut(STARTUP_LNK)
                if FROZEN:                     # installiertes Programm: Labeldrop.exe --tray
                    lnk.TargetPath = sys.executable
                    lnk.Arguments = "--tray"
                    lnk.IconLocation = sys.executable
                else:                          # Quellordner: pythonw Labeldrop.pyw --tray
                    lnk.TargetPath = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
                    lnk.Arguments = f'"{os.path.join(PROGRAM_DIR, "Labeldrop.pyw")}" --tray'
                    ico = os.path.join(PROGRAM_DIR, "labeldrop.ico")
                    if os.path.exists(ico):
                        lnk.IconLocation = ico
                lnk.WorkingDirectory = PROGRAM_DIR
                lnk.Description = t("Labeldrop im Hintergrund starten")
                lnk.Save()
            elif not on:
                for lnk in (STARTUP_LNK, LEGACY_STARTUP_LNK):
                    if os.path.exists(lnk):
                        os.remove(lnk)
        except Exception:
            log.exception("Autostart")

    def _cleanup_archive(self):
        days = int(self.cfg.get("archive_days", 90))
        if days <= 0:
            return
        limit = datetime.now() - timedelta(days=days)
        d = self.cfg["archive_folder"]
        try:
            for e in os.scandir(d):
                if e.is_file() and datetime.fromtimestamp(e.stat().st_mtime) < limit:
                    os.remove(e.path)
        except OSError:
            pass
        with self.lock:
            self.history.data = [e for e in self.history.data if datetime.fromisoformat(e["ts"]) >= limit]
            self.history.save()
