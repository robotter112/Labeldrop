"""Labeldrop als Programm: ein Sammelfenster + Symbol im Infobereich.

Eingaenge (alle landen in derselben Liste im Fenster):
  * PDFs/Bilder ins Fenster ziehen oder auf das Desktop-Symbol ziehen
  * Rechtsklick -> Senden an -> Labeldrop
  * neue Versand-PDFs im Download-Ordner (nur erkannte Versanddienste)
  * Druck auf den virtuellen Drucker "Versandetikett (Labeldrop)"
Ein Klick auf "Drucken" druckt alle angehakten Etiketten, sortiert nach Rolle (mit Rollenwechsel-Abfrage).
"""
import logging
import os
import queue
import shutil
import sys
import threading
import time
import tkinter as tk
from dataclasses import dataclass
from datetime import datetime
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageDraw, ImageTk

from . import __version__, config, dedupe, i18n, pipeline, printer, render
from .common import (FILE_TYPES, MUTEX_NAME, SHOW_MARKER, TEMP_SUFFIXES, Watcher, file_hash,  # noqa: F401
                     hand_over, inbox_dir, setup_logging, tray_icon_image)
from .i18n import t, tn
from .service import job_codes

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
except Exception:          # ohne Drag&Drop weiter lauffaehig
    TkinterDnD = None

log = logging.getLogger("labeldrop")
MUTEX_NAME = "Local\\Labeldrop-SingleInstance"
ICON_FONT = ("Segoe Fluent Icons", 11) if sys.getwindowsversion().build >= 22000 else ("Segoe MDL2 Assets", 11)
ICON_ZOOM, ICON_DELETE = "", ""      # Lupe (ZoomIn), Mülleimer (Delete)
PRINTED_LOG = os.path.join(config.LOCALDATA, "gedruckt.json")


# --------------------------------------------------------------------------- Hilfen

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


# --------------------------------------------------------------------------- Liste

@dataclass
class Item:
    path: str
    origin: str
    job: object
    var: object             # tk.BooleanVar
    hash: str
    printed_before: object = None      # dedupe.Match
    photo: object = None
    label_index: int = 0


class Worker(threading.Thread):
    """Analysiert Dateien im Hintergrund, damit das Fenster fluessig bleibt."""

    def __init__(self, app):
        super().__init__(daemon=True)
        self.app = app
        self.todo = queue.Queue()

    def run(self):
        while True:
            path, origin, forced = self.todo.get()
            try:
                if origin == "download":
                    import pymupdf
                    if os.path.getsize(path) > 20e6 or pymupdf.open(path).page_count > 10:
                        self.app.q.put(("ergebnis", path, origin, [], None, None))
                        continue
                h = file_hash(path)
                jobs = pipeline.process(path, self.app.cfg, forced, source_name=path)
                self.app.q.put(("ergebnis", path, origin, jobs, h, None))
            except Exception as e:
                log.exception("Analyse %s", path)
                self.app.q.put(("ergebnis", path, origin, [], None, e))


# --------------------------------------------------------------------------- Anwendung

class App:
    def __init__(self, files=(), show=True):
        self.cfg = config.load()
        i18n.set_language(self.cfg.get("language"))
        self.q = queue.Queue()
        self.media = config.media_list(self.cfg)
        self.items = []
        self.pending = 0
        self.forced = None
        self.printed = dedupe.PrintedRegistry(PRINTED_LOG)
        self.root = TkinterDnD.Tk() if TkinterDnD else tk.Tk()
        self.root.title(f"Labeldrop {__version__}")
        try:
            ttk.Style().theme_use("vista")
        except tk.TclError:
            pass
        self.icon_photo = ImageTk.PhotoImage(tray_icon_image())
        self.root.iconphoto(True, self.icon_photo)
        self.root.protocol("WM_DELETE_WINDOW", self.hide)
        self.build_window()
        self.watcher = Watcher(self.cfg, self.q)
        self.worker = Worker(self)
        self.tray = None
        if not show:
            self.root.withdraw()
        else:
            self.show()
        for f in files:
            self.q.put(("datei", f, "start"))

    # ------------------------------------------------------------ Fenster
    def build_window(self):
        r = self.root
        r.configure(bg="white")
        top = ttk.Frame(r, padding=(12, 10, 12, 4))
        top.pack(fill="x")
        ttk.Label(top, text="Labeldrop", font=("Segoe UI", 13, "bold")).pack(side="left")
        ttk.Label(top, text="     " + t("Eingelegte Rolle") + ":").pack(side="left")
        self.loaded_var = tk.StringVar(value=self.media_by_id(self.cfg.get("loaded_media", "paket")).name)
        cb = ttk.Combobox(top, textvariable=self.loaded_var, state="readonly", width=16,
                          values=[m.name for m in self.media])
        cb.pack(side="left")
        cb.bind("<<ComboboxSelected>>", lambda e: self.set_loaded(self.media_by_name(self.loaded_var.get()).id))
        ttk.Label(top, text="     Format:").pack(side="left")
        self.forced_var = tk.StringVar(value=t("automatisch"))
        cb2 = ttk.Combobox(top, textvariable=self.forced_var, state="readonly", width=16,
                           values=[t("automatisch")] + [m.name for m in self.media])
        cb2.pack(side="left")
        cb2.bind("<<ComboboxSelected>>", lambda e: self.change_forced())

        area = ttk.Frame(r)
        area.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(area, highlightthickness=0, bg="white", width=760, height=420)
        self.scroll = ttk.Scrollbar(area, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.scroll.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.scroll.pack(side="right", fill="y")
        self.cards = tk.Frame(self.canvas, bg="white", padx=10, pady=8)
        self.canvas.create_window((0, 0), window=self.cards, anchor="nw")
        self.cards.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", self._on_resize)
        self.canvas.bind_all("<MouseWheel>", lambda e: self.canvas.yview_scroll(-e.delta // 120, "units"))

        bottom = ttk.Frame(r, padding=(12, 6, 12, 12))
        bottom.pack(fill="x")
        self.status = ttk.Label(bottom, text="", foreground="#555")
        self.status.pack(side="left")
        self.print_btn = ttk.Button(bottom, text=t("Drucken"), command=self.do_print)
        self.print_btn.pack(side="right")
        self.cut_var = tk.StringVar(value=t("automatisch (je Rolle)"))
        cutbox = ttk.Combobox(bottom, textvariable=self.cut_var, state="readonly", width=34,
                              values=[t("automatisch (je Rolle)")] + [t(v[0]) for v in config.CUT_MODES.values()])
        cutbox.pack(side="right", padx=(4, 12))
        ttk.Label(bottom, text=t("Schneiden") + ":").pack(side="right")
        ttk.Button(bottom, text=t("Liste leeren"), command=self.clear).pack(side="right", padx=8)
        ttk.Button(bottom, text=t("Dateien hinzufügen") + " …", command=self.ask_files).pack(side="right")

        r.bind("<Return>", lambda e: self.do_print())
        r.bind("<Escape>", lambda e: self.hide())
        r.bind("<Control-o>", lambda e: self.ask_files())
        for w in (r, self.canvas, self.cards):
            self._dnd(w)
        self.refresh()

    def _dnd(self, widget):
        """Widget (und alle Kinder) als Ablageziel fuer Dateien anmelden."""
        if not TkinterDnD:
            return
        try:
            widget.drop_target_register(DND_FILES)
            widget.dnd_bind("<<Drop>>", self.on_drop)
        except (tk.TclError, AttributeError):
            pass
        for c in widget.winfo_children():
            self._dnd(c)

    def _on_resize(self, event):
        """Spaltenzahl an die Fensterbreite anpassen (verzoegert, damit Ziehen fluessig bleibt)."""
        if getattr(self, "_resize_job", None):
            self.root.after_cancel(self._resize_job)

        def relayout():
            self._resize_job = None
            n = len(self.items)
            if not n:
                return
            maxw = 330 if n <= 2 else 250 if n <= 6 else 180
            cols = max(1, min(n, (event.width - 30) // (maxw + 26)))
            if cols != getattr(self, "_cols", None):
                self.refresh()
        self._resize_job = self.root.after(250, relayout)

    def media_by_id(self, mid):
        return next((m for m in self.media if m.id == mid), self.media[0])

    def media_by_name(self, name):
        return next(m for m in self.media if m.name == name)

    def show(self):
        self.root.deiconify()
        self.root.update_idletasks()
        w, h = max(self.root.winfo_width(), 1060), max(self.root.winfo_height(), 720)
        if not getattr(self, "_placed", False):
            x = (self.root.winfo_screenwidth() - w) // 2
            self.root.geometry(f"{w}x{h}+{max(0, x)}+60")
            self._placed = True
        self.root.attributes("-topmost", True)
        self.root.lift()
        self.root.focus_force()
        self.root.after(800, lambda: self.root.attributes("-topmost", False))

    def hide(self):
        self.root.withdraw()

    def set_status(self, text, color="#555"):
        self.status.config(text=text, foreground=color)

    def on_drop(self, event):
        paths = expand_paths(self.root.tk.splitlist(event.data))
        for p in paths:
            self.add_file(p, "manuell")
        return event.action

    def ask_files(self):
        fs = filedialog.askopenfilenames(parent=self.root, title=t("Versandetiketten wählen"),
                                         filetypes=[(t("PDF / Bild"), "*.pdf *.png *.jpg *.jpeg *.gif"),
                                                    (t("Alle Dateien"), "*.*")])
        for f in fs:
            self.add_file(f, "manuell")

    # ------------------------------------------------------------ Liste
    def add_file(self, path, origin, forced=None):
        self.pending += 1
        self.worker.todo.put((path, origin, forced if forced is not None else self.forced))
        self.set_status(tn(self.pending, "lese {n} Datei …", "lese {n} Dateien …"))
        if origin != "download":
            self.show()

    def on_result(self, path, origin, jobs, h, err):
        self.pending = max(0, self.pending - 1)
        name = display_name(path)
        if err is not None:
            self.set_status(t("Nicht lesbar: {name}", name=name) + f" ({err})", "#c00000")
            self.drop_temp(path)
            return
        if origin == "download":
            jobs = [j for j in jobs if j.label.kind != "unbekannt" and
                    (j.label.kind == "internetmarke" or (j.check is not None and j.check.source))]
            if not jobs:
                log.info("kein Versandetikett: %s", path)
                self.after_load()
                return
        if not jobs:
            self.set_status(t("Kein Etikett gefunden in {name}", name=name), "#c00000")
            self.drop_temp(path)
            return
        added = []
        for n, j in enumerate(jobs):
            codes = job_codes(j)
            if any((codes and dedupe.compare(codes, job_codes(it.job))) or
                   (not codes and h and it.hash == h and it.label_index == n) for it in self.items):
                continue
            before = self.printed.find(codes, h, n) if self.cfg.get("dedupe", True) else None
            suspicious = j.label.kind == "unbekannt" and not codes
            if suspicious:
                j.warnings.insert(0, t("Sieht nicht wie ein Versandetikett aus (kein Versanddienst, keine Barcodes) "
                                       "– bitte mit der Lupe prüfen, ggf. anhaken"))
            added.append(Item(path, origin, j, tk.BooleanVar(value=before is None and not suspicious),
                              h, before, label_index=n))
        if not added:
            self.set_status(t("Schon in der Liste: {name}", name=name), "#b35c00")
            self.drop_temp(path)
            return
        self.items += added
        log.info("geladen: %s (%s), %d Etikett(en)", name, origin, len(added))
        if origin == "drucker" and self.cfg.get("autoprint_virtual_printer") and \
                all(it.printed_before is None for it in added) and \
                all(it.job.check is None or it.job.check.ok for it in added):
            self.refresh()
            self.do_print(only=[it for it in self.items if it.path == path], quiet=True)
            return
        self.show()
        self.after_load()

    def after_load(self):
        self.refresh()
        if self.pending:
            self.set_status(tn(self.pending, "lese {n} Datei …", "lese {n} Dateien …"))

    def change_forced(self):
        sel = self.forced_var.get()
        self.forced = None if sel == t("automatisch") else self.media_by_name(sel).id
        paths = []
        for it in self.items:
            if (it.path, it.origin) not in paths:
                paths.append((it.path, it.origin))
        self.items = []
        self.refresh()
        for p, o in paths:
            self.add_file(p, o, self.forced)

    def clear(self):
        for it in self.items:
            self.drop_temp(it.path, force=True)
        self.items = []
        self.refresh()
        self.set_status("")

    def drop_temp(self, path, force=False):
        """Eingangskopien loeschen, sobald sie nicht mehr in der Liste stehen."""
        if path.endswith(".in_arbeit") and (force or not any(it.path == path for it in self.items)):
            try:
                os.remove(path)
            except OSError:
                pass

    # ------------------------------------------------------------ Karten
    def refresh(self):
        for w in self.cards.winfo_children():
            w.destroy()
        n = len(self.items)
        if not n:
            box = tk.Frame(self.cards, bg="white", padx=40, pady=60)
            box.grid(row=0, column=0)
            tk.Label(box, text=t("Versand-PDFs hierher ziehen"), font=("Segoe UI", 16, "bold"), bg="white",
                     fg="#333").pack()
            vp = self.cfg.get("virtual_printer") or config.DEFAULTS["virtual_printer"]
            tk.Label(box, text=t("(oder auf das Desktop-Symbol ziehen, per Rechtsklick „Senden an → Labeldrop“,\n"
                                 "auf den Drucker „{printer}“ drucken, oder einfach herunterladen)", printer=vp),
                     bg="white", fg="#666", justify="center").pack(pady=8)
            ttk.Button(box, text=t("Dateien wählen …"), command=self.ask_files).pack(pady=6)
            self._dnd(box)
            self.update_footer()
            return
        maxh = 430 if n <= 2 else 300 if n <= 6 else 210
        maxw = 330 if n <= 2 else 250 if n <= 6 else 180
        avail = self.canvas.winfo_width()
        if avail < 200:
            avail = 1000
        cols = max(1, min(n, (avail - 30) // (maxw + 26)))
        self._cols = cols
        for i, it in enumerate(self.items):
            j = it.job
            card = tk.Frame(self.cards, bg="white", padx=6, pady=6, highlightthickness=1,
                            highlightbackground="#ddd")
            card.grid(row=i // cols, column=i % cols, sticky="n", padx=5, pady=5)
            if it.photo is None or getattr(it, "_maxh", None) != maxh:
                prev = render.preview(j.image, j.plan.media)
                f = min(1.0, maxh / prev.height, maxw / prev.width)
                prev = prev.resize((round(prev.width * f), round(prev.height * f)), Image.LANCZOS)
                it.photo, it._maxh = ImageTk.PhotoImage(prev), maxh
            img_lbl = tk.Label(card, image=it.photo, bg="white", cursor="hand2")
            img_lbl.pack()
            img_lbl.bind("<Button-1>", lambda e, it=it: self.zoom(it))
            head = tk.Frame(card, bg="white")
            head.pack(fill="x")
            cb = tk.Checkbutton(head, text=f"{i + 1}. {j.label.title}", variable=it.var, bg="white", anchor="w",
                                command=self.update_footer, font=("Segoe UI", 9, "bold"))
            cb.pack(side="left")
            tk.Button(head, text=ICON_DELETE, font=ICON_FONT, relief="flat", bg="white", cursor="hand2",
                      command=lambda it=it: self.remove(it)).pack(side="right")
            tk.Button(head, text=ICON_ZOOM, font=ICON_FONT, relief="flat", bg="white", cursor="hand2",
                      command=lambda it=it: self.zoom(it)).pack(side="right")
            info = f"{display_name(it.path)[:40]}" + (t(", S. {page}", page=j.label.page + 1) if j.label.page else "")
            tk.Label(card, text=info, bg="white", fg="#555", anchor="w", wraplength=maxw,
                     justify="left").pack(anchor="w")
            tk.Label(card, text=f"{j.plan.media.name}, {i18n.percent(j.plan.scale)}", bg="white", anchor="w").pack(anchor="w")
            if j.check is not None:
                if not j.check.source:
                    txt, col = t("keine maschinenlesbaren Codes im Original"), "#666666"
                elif j.check.ok:
                    txt, col = t("Barcodes OK: {summary}", summary=j.check.summary()), "#0a7d22"
                else:
                    txt, col = t("ACHTUNG: {summary}", summary=j.check.summary()), "#c00000"
                tk.Label(card, text=txt, fg=col, bg="white", wraplength=maxw, justify="left").pack(anchor="w")
            if it.printed_before:
                tk.Label(card, text=t("{text} – zum Nachdruck anhaken.", text=it.printed_before.text),
                         fg="#b35c00", bg="white", wraplength=maxw, justify="left").pack(anchor="w")
            for w in j.warnings:
                if not w.startswith("Barcode-"):
                    tk.Label(card, text=w, fg="#b35c00", bg="white", wraplength=maxw,
                             justify="left").pack(anchor="w")
            self._dnd(card)
        self.update_footer()

    def remove(self, it):
        self.items = [x for x in self.items if x is not it]
        self.drop_temp(it.path)
        self.refresh()

    def zoom(self, it):
        """Etikett gross anzeigen (so wie es gedruckt wird). Klick oder Esc schliesst."""
        top = tk.Toplevel(self.root)
        top.title(f"Labeldrop – {it.job.label.title} – {display_name(it.path)}")
        top.configure(bg="#3a3a3a")
        prev = render.preview(it.job.image, it.job.plan.media)
        f = min(1.6, (self.root.winfo_screenheight() * 0.85) / prev.height,
                (self.root.winfo_screenwidth() * 0.9) / prev.width)
        prev = prev.resize((round(prev.width * f), round(prev.height * f)), Image.LANCZOS)
        ph = ImageTk.PhotoImage(prev)
        lbl = tk.Label(top, image=ph, bg="#3a3a3a")
        lbl.image = ph
        lbl.pack(padx=10, pady=10)
        for w in (top, lbl):
            w.bind("<Button-1>", lambda e: top.destroy())
        top.bind("<Escape>", lambda e: top.destroy())
        top.update_idletasks()
        top.geometry(f"+{(self.root.winfo_screenwidth() - top.winfo_width()) // 2}+10")
        top.focus_force()

    def cut_for(self, media):
        sel = self.cut_var.get()
        for key, (label, val) in config.CUT_MODES.items():
            if t(label) == sel:
                return val, label
        key = media.cut if media.cut in config.CUT_MODES else "jedes"
        return config.CUT_MODES[key][1], config.CUT_MODES[key][0]

    def selection(self):
        groups = {}
        for it in self.items:
            if it.var.get():
                groups.setdefault(it.job.plan.media.id, []).append(it)
        return groups

    def update_footer(self):
        groups = self.selection()
        total = sum(len(v) for v in groups.values())
        parts = [f"{len(v)} × {self.media_by_id(k).name}" for k, v in groups.items()]
        self.print_btn.config(text=t("Drucken ({n})", n=total) if total else t("Drucken"))
        self.print_btn.state(["!disabled"] if total else ["disabled"])
        if not self.pending:
            self.set_status(t("Auswahl: {parts}", parts=", ".join(parts)) if parts else
                            (t("Nichts angehakt") if self.items else ""))

    def set_loaded(self, mid):
        self.cfg["loaded_media"] = mid
        self.loaded_var.set(self.media_by_id(mid).name)
        try:
            config.save({k: v for k, v in self.cfg.items()})
        except OSError:
            log.exception("config speichern")

    # ------------------------------------------------------------ Drucken
    def do_print(self, only=None, quiet=False):
        if self.pending and not quiet:
            self.set_status(t("Moment, es werden noch Dateien gelesen …"), "#b35c00")
            return
        groups = {}
        for it in (only if only is not None else [i for i in self.items if i.var.get()]):
            groups.setdefault(it.job.plan.media.id, []).append(it)
        if not groups:
            return
        loaded = self.cfg.get("loaded_media", "paket")
        order = sorted(groups, key=lambda mid: mid != loaded)       # eingelegte Rolle zuerst
        done = []
        for mid in order:
            media = self.media_by_id(mid)
            its = groups[mid]
            if mid != self.cfg.get("loaded_media", "paket"):
                if quiet:
                    continue
                ok = messagebox.askokcancel(
                    t("Labeldrop – Rolle wechseln"),
                    tn(len(its), "Als Nächstes: {n} Etikett auf der Rolle „{roll}“.", "Als Nächstes: {n} Etiketten auf "
                       "der Rolle „{roll}“.", roll=media.name) + "\n\n" +
                    t("Bitte jetzt diese Rolle einlegen und dann OK klicken.\n(Abbrechen = diese Etiketten bleiben in "
                      "der Liste.)"), parent=self.root)
                if not ok:
                    continue
                self.set_loaded(mid)
            self.set_status(tn(len(its), "drucke {n} Etikett auf {roll} …", "drucke {n} Etiketten auf {roll} …",
                               roll=media.name))
            self.root.update_idletasks()
            try:
                cut, cut_label = self.cut_for(media)
                log.info("Druck %d x %s, Schneiden: %s", len(its), media.name, cut_label)
                printer.print_images(self.cfg["printer"], media.form, [it.job.image for it in its],
                                     docname=tn(len(its), "Labeldrop ({n} Etikett)", "Labeldrop ({n} Etiketten)"), cut=cut)
            except Exception as e:
                log.exception("Druck")
                messagebox.showerror(t("Labeldrop – Druckfehler"), f"{e}", parent=self.root)
                break
            self.archive(its)
            done += its
        if not done:
            self.update_footer()
            return
        for it in done:
            self.printed.add(job_codes(it.job), it.job.label.title, display_name(it.path), it.hash, it.label_index)
        self.printed.save()
        self.items = [it for it in self.items if it not in done]
        for p in {it.path for it in done}:
            self.drop_temp(p)
        msg = tn(len(done), "{n} Etikett gedruckt", "{n} Etiketten gedruckt")
        log.info(msg)
        self.notify(msg)
        self.refresh()
        self.set_status("✓ " + msg, "#0a7d22")


    def archive(self, its):
        stamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
        d = self.cfg["archive_folder"]
        os.makedirs(d, exist_ok=True)
        copied = set()
        for n, it in enumerate(its, 1):
            base = os.path.join(d, f"{stamp}_{os.path.splitext(display_name(it.path))[0]}")
            if it.path not in copied:
                copied.add(it.path)
                try:      # Quelldatei kann inzwischen weg sein
                    shutil.copy2(it.path, base + (os.path.splitext(display_name(it.path))[1] or ".pdf"))
                except OSError as e:
                    log.warning("Archiv: Quelldatei nicht kopiert (%s): %s", e.__class__.__name__, it.path)
            try:
                it.job.image.save(f"{base}_{it.job.label.page + 1}_{n}.png")
            except OSError:
                log.exception("Archiv")

    # ------------------------------------------------------------ Tray & Ablauf
    def start_tray(self):
        import pystray
        M = pystray.MenuItem
        menu = pystray.Menu(
            M(t("Labeldrop öffnen"), lambda: self.q.put(("zeigen",)), default=True),
            M(t("Archiv (gedruckte Etiketten)"), lambda: os.startfile(self.archive_dir())),
            M(t("Einstellungen (config.json)"), lambda: self.q.put(("config",))),
            M(t("Protokoll"), lambda: os.startfile(os.path.join(config.LOCALDATA, "labeldrop.log"))),
            pystray.Menu.SEPARATOR,
            M(t("Labeldrop {v} beenden", v=__version__), lambda: self.q.put(("ende",))),
        )
        self.tray = pystray.Icon("Labeldrop", tray_icon_image(), t("Labeldrop – Versandetiketten"), menu)
        self.tray.run_detached()

    def archive_dir(self):
        d = self.cfg["archive_folder"]
        os.makedirs(d, exist_ok=True)
        return d

    def notify(self, msg):
        try:
            if self.tray:
                self.tray.notify(msg, "Labeldrop")
        except Exception:
            pass

    def poll(self):
        try:
            while True:
                item = self.q.get_nowait()
                try:
                    self.handle(item)
                except Exception:
                    log.exception("handle %s", item[:2])
        except queue.Empty:
            pass
        self.root.after(200, self.poll)

    def handle(self, item):
        cmd = item[0]
        if cmd == "datei":
            self.add_file(item[1], item[2])
        elif cmd == "ergebnis":
            self.on_result(*item[1:])
        elif cmd == "zeigen":
            self.show()
        elif cmd == "config":
            if not os.path.exists(config.CONFIG_PATH):
                config.save(self.cfg)
            os.startfile(config.CONFIG_PATH)
        elif cmd == "ende":
            self.watcher.stop.set()
            if self.tray:
                self.tray.stop()
            self.root.quit()

    def run(self):
        self.worker.start()
        self.watcher.start()
        self.start_tray()
        self.root.after(200, self.poll)
        self.root.mainloop()


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    setup_logging()
    cfg = config.load()
    tray_only = "--tray" in argv
    files = expand_paths([os.path.abspath(a) for a in argv if not a.startswith("--")])
    import win32api
    import win32event
    import winerror
    mutex = win32event.CreateMutex(None, False, MUTEX_NAME)
    if win32api.GetLastError() == winerror.ERROR_ALREADY_EXISTS:
        if not tray_only:
            hand_over(files, cfg)     # laufende Instanz zeigt Fenster / uebernimmt Dateien
        return
    log.info("Start %s, Dateien: %s, nur Tray: %s", __version__, files, tray_only)
    from . import migrate
    migrate.on_start()                      # bis 0.4.x hieß Labeldrop Etikettomat
    try:
        App(files, show=not tray_only).run()
    finally:
        del mutex


if __name__ == "__main__":
    main()
