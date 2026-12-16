"""Labeldrop mit Web-Oberflaeche (WebView2 ueber pywebview) + Symbol im Infobereich.

Start: Labeldrop.exe [--tray] [Dateien ...]  bzw. aus dem Quellordner: pythonw Labeldrop.pyw [...]
"""
import logging
import os
import queue
import socket
import subprocess
import sys
import threading
import webbrowser

import webview
from webview.dom import DOMEventHandler

from . import __version__, config, i18n, migrate, updater
from .common import MUTEX_NAME, Watcher, hand_over, setup_logging, single_instance, tray_icon_image
from .i18n import t
from .service import FROZEN, PROGRAM_DIR, Service, expand_paths

log = logging.getLogger("labeldrop")
UI_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ui")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WINDOW = (1260, 880)          # Wunschgröße in logischen Pixeln (pywebview rechnet sie × DPI/96 in echte um)
WINDOW_MIN = (860, 600)


def fit_window(area, want=WINDOW, minimum=WINDOW_MIN, share=0.94):
    """Start- und Mindestgröße für einen Arbeitsbereich (Breite, Höhe in logischen Pixeln): höchstens die
    Wunschgröße und höchstens 94 % des Bildschirms – auf kleinen Bildschirmen (Laptop, 125 %/150 % Skalierung)
    passt das Fenster so ganz drauf, auch die Knöpfe unten. Ohne Messung bleibt es bei der Wunschgröße."""
    if not area or area[0] < 320 or area[1] < 240:
        return want, minimum
    w = min(want[0], int(area[0] * share))
    h = min(want[1], int(area[1] * share))
    return (w, h), (min(minimum[0], w), min(minimum[1], h))


def work_area():
    """Arbeitsbereich (ohne Taskleiste) des Bildschirms unter dem Mauszeiger in logischen Pixeln, oder None.
    Gemessen in echten Pixeln samt der DPI dieses Bildschirms (Per-Monitor-v2 nur für diesen Thread) – unabhängig
    davon, wie pywebview den Prozess später einstellt."""
    try:
        import ctypes
        from ctypes import wintypes
        user32, shcore = ctypes.WinDLL("user32"), ctypes.WinDLL("shcore")    # eigene: argtypes nur hier

        class MONITORINFO(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT),
                        ("dwFlags", wintypes.DWORD)]
        user32.SetThreadDpiAwarenessContext.restype = ctypes.c_void_p
        user32.SetThreadDpiAwarenessContext.argtypes = [ctypes.c_void_p]
        user32.MonitorFromPoint.restype = ctypes.c_void_p
        user32.MonitorFromPoint.argtypes = [wintypes.POINT, wintypes.DWORD]
        user32.GetMonitorInfoW.argtypes = [ctypes.c_void_p, ctypes.POINTER(MONITORINFO)]
        shcore.GetDpiForMonitor.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.POINTER(ctypes.c_uint),
                                            ctypes.POINTER(ctypes.c_uint)]
        old = user32.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))     # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2
        try:
            pt = wintypes.POINT()
            user32.GetCursorPos(ctypes.byref(pt))
            mon = user32.MonitorFromPoint(pt, 2)                              # MONITOR_DEFAULTTONEAREST
            mi = MONITORINFO()
            mi.cbSize = ctypes.sizeof(MONITORINFO)
            if not mon or not user32.GetMonitorInfoW(mon, ctypes.byref(mi)):
                return None
            dpi_x, dpi_y = ctypes.c_uint(96), ctypes.c_uint(96)
            if shcore.GetDpiForMonitor(mon, 0, ctypes.byref(dpi_x), ctypes.byref(dpi_y)) != 0:  # MDT_EFFECTIVE_DPI
                dpi_x.value = 96
        finally:
            if old:
                user32.SetThreadDpiAwarenessContext(old)
        scale = max(96, dpi_x.value) / 96
        r = mi.rcWork
        return round((r.right - r.left) / scale), round((r.bottom - r.top) / scale)
    except Exception:                                   # noqa: BLE001 - dann eben die Wunschgröße
        log.warning("Bildschirmgröße nicht messbar", exc_info=True)
        return None


def centered(window, work):
    """Linke obere Ecke, die ein Fenster mittig in den Arbeitsbereich setzt (Rechtecke: links, oben, rechts, unten);
    ist es größer, bündig links bzw. oben."""
    w, h = window[2] - window[0], window[3] - window[1]
    return (work[0] + max(0, (work[2] - work[0] - w) // 2),
            work[1] + max(0, (work[3] - work[1] - h) // 2))


def center_window(hwnd):
    """Fenster mittig in den Arbeitsbereich (ohne Taskleiste) des Bildschirms unter dem Mauszeiger setzen; -> neue
    linke obere Ecke oder None. pywebview stellt die Bildschirmmitte erst ein, wenn das Fenster schon angelegt ist –
    dann wirkt sie nicht mehr, und Windows stellt es gestaffelt hin (26, 52 … 156 px vom Rand): Auf kleinen
    Bildschirmen ragte es rechts und unten hinaus. Fensterrahmen, Arbeitsbereich und neue Lage stehen hier alle in
    den Koordinaten des aufrufenden Threads – passend, wie auch immer der Prozess DPI-mäßig eingestellt ist."""
    try:
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.WinDLL("user32")                 # eigene: pystray und pywebview nutzen windll.user32

        class MONITORINFO(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT),
                        ("dwFlags", wintypes.DWORD)]
        user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
        user32.MonitorFromPoint.restype = ctypes.c_void_p
        user32.MonitorFromPoint.argtypes = [wintypes.POINT, wintypes.DWORD]
        user32.GetMonitorInfoW.argtypes = [ctypes.c_void_p, ctypes.POINTER(MONITORINFO)]
        user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                        ctypes.c_int, wintypes.UINT]
        rc, pt, mi = wintypes.RECT(), wintypes.POINT(), MONITORINFO()
        mi.cbSize = ctypes.sizeof(MONITORINFO)
        if not user32.GetWindowRect(hwnd, ctypes.byref(rc)):
            return None
        user32.GetCursorPos(ctypes.byref(pt))
        mon = user32.MonitorFromPoint(pt, 2)                              # MONITOR_DEFAULTTONEAREST
        if not mon or not user32.GetMonitorInfoW(mon, ctypes.byref(mi)):
            return None
        a = mi.rcWork
        x, y = centered((rc.left, rc.top, rc.right, rc.bottom), (a.left, a.top, a.right, a.bottom))
        if not user32.SetWindowPos(hwnd, None, x, y, 0, 0, 0x0015):         # NOSIZE | NOZORDER | NOACTIVATE
            return None
        return x, y
    except Exception:                                   # noqa: BLE001 - dann bleibt es, wo Windows es hinstellt
        log.warning("Fenster nicht mittig gesetzt", exc_info=True)
        return None


def free_port():
    """Freier Port fuer den eingebauten Webserver der Oberflaeche. pywebview nimmt sonst immer 42001 – laeuft dort
    schon ein anderes pywebview-Programm (oder eine zweite Labeldrop-Fassung), zeigte das Fenster dessen
    Oberflaeche: Windows laesst beide Programme denselben Port oeffnen. Browser-Speicher nutzt die Oberflaeche
    nicht, ein wechselnder Port schadet also nicht."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Api:
    """Alles, was die Oberflaeche (app.js) aufrufen darf. Rueckgaben muessen JSON-tauglich sein."""

    def __init__(self, ui):
        self._ui = ui

    @property
    def _s(self):
        return self._ui.service

    def state(self):
        return self._s.state()

    def i18n(self):
        return i18n.catalog()

    def thumb(self, iid):
        return self._s.thumb(iid)

    def details(self, iid):
        return self._s.details(iid)

    def history_preview(self, hid):
        return self._s.history_preview(hid)

    def history_details(self, hid):
        return self._s.history_details(hid)

    def toggle(self, iid, value=None):
        self._s.toggle(iid, value)

    def set_group_checked(self, roll, value):
        self._s.set_group_checked(roll, value)

    def remove(self, iid):
        self._s.remove(iid)

    def undo(self):
        self._s.undo()

    def clear(self):
        self._s.clear()

    def move(self, iid, direction):
        self._s.move(iid, direction)

    def reorder(self, roll, ids):
        self._s.reorder(roll, ids)

    def set_item_roll(self, iid, roll):
        self._s.set_item_roll(iid, roll)

    def set_loaded(self, roll):
        self._s.set_loaded(roll)

    def set_cut(self, roll, mode):
        self._s.set_cut(roll, mode)

    def print_selected(self):
        return self._s.print_selected()

    def print_roll(self, roll):
        return self._s.print_roll(roll)

    def reprint(self, hid, confirmed=False):
        return self._s.reprint(hid, confirmed)

    def test_print(self, roll):
        self._s.test_print(roll)

    def pick_files(self):
        dlg = getattr(getattr(webview, "FileDialog", None), "OPEN", None) or webview.OPEN_DIALOG
        paths = self._ui.window.create_file_dialog(
            dlg, allow_multiple=True,
            file_types=(t("Versandetiketten") + " (*.pdf;*.png;*.jpg;*.jpeg;*.gif)", t("Alle Dateien") + " (*.*)"))
        if paths:
            self._s.add_paths(list(paths), "manuell")

    def settings(self):
        return self._s.settings()

    def update_settings(self, patch):
        res = self._s.update_settings(patch)
        if "theme" in patch:
            self._ui.update_background()
        if "language" in patch:
            self._ui.update_tray()
        return res

    def update_roll(self, rid, patch):
        return self._s.update_roll(rid, patch)

    def add_roll(self, form):
        return self._s.add_roll(form)

    def remove_roll(self, rid):
        return self._s.remove_roll(rid)

    def open_archive(self):
        d = self._s.cfg["archive_folder"]
        os.makedirs(d, exist_ok=True)
        os.startfile(d)

    def open_log(self):
        os.startfile(os.path.join(config.LOCALDATA, "labeldrop.log"))

    def hide(self):
        self._ui.hide()

    def restart(self):
        self._ui.restart()

    def check_updates(self):
        self._ui.updater.check_now()
        return self._ui.updater.snapshot()

    def install_update(self):
        self._ui.updater.request_install("" if self._ui.visible else "--tray")

    def open_page(self, which):
        url = {"quellcode": updater.REPO_URL, "releases": updater.REPO_URL + "/releases",
               "fehler": updater.REPO_URL + "/issues"}.get(which)
        if url:
            webbrowser.open(url)

    def setup_printer(self):
        return self._ui.setup_printer()

    def open_license(self):
        for name in ("LICENSE.txt", "LICENSE"):
            p = os.path.join(PROGRAM_DIR, name)
            if os.path.isfile(p):
                subprocess.Popen(["notepad.exe", p])
                return


class WebUI:
    def __init__(self, files=(), show=True):
        self.cfg = config.load()
        i18n.set_language(self.cfg.get("language"))
        log.info("Sprache %s (Einstellung %s)", i18n.current(), self.cfg.get("language", "auto"))
        self.events = queue.Queue()
        self.window = None
        self.ready = False
        self.quitting = False
        self.tray = None
        self._refresh_timer = None
        self.service = Service(self.cfg, on_event=self.on_service_event)
        self.watcher = Watcher(self.cfg, self.events)
        self.files = list(files)
        self.show_at_start = show
        self.visible = show
        self.updater = updater.Updater(self.cfg, on_change=self.push_refresh)
        self.service.updater = self.updater
        # Versionswechsel seit dem letzten Start (Update) melden
        last = self.cfg.get("last_version")
        self.updated_from = last if last and last != __version__ else None
        if last != __version__:
            self.cfg["last_version"] = __version__
            try:
                config.save(self.cfg)
            except OSError:
                log.exception("config speichern")
        if self.updated_from:
            log.info("aktualisiert von %s auf %s", last, __version__)
            self.service._say(t("{notice} (vorher {old}).", notice=self.update_notice(), old=last))

    def update_notice(self):
        """„Labeldrop wurde auf … aktualisiert“ – nach dem Update von Etikettomat (bis 0.4.x) mit dem neuen Namen."""
        try:
            renamed = updater.parse_version(self.updated_from) < (0, 5, 0)
        except ValueError:                  # Testbuild o. Ä.
            renamed = False
        if renamed:
            return t("Etikettomat heißt jetzt Labeldrop – aktualisiert auf {v}", v=__version__)
        return t("Labeldrop wurde auf {v} aktualisiert", v=__version__)

    # ------------------------------------------------------------------ Ereignisse aus der Logik
    def on_service_event(self, kind, payload=None):
        if kind == "changed":
            self.push_refresh()
        elif kind == "show":
            self.show()
        elif kind == "printed" and self.window is not None and self.tray is not None:
            pass

    def push_refresh(self):
        """Oberflaeche neu laden lassen (gebuendelt, hoechstens ~10x pro Sekunde)."""
        if self._refresh_timer is not None:
            return

        def fire():
            self._refresh_timer = None
            if self.ready and self.window is not None:
                try:
                    self.window.evaluate_js("window.etk && window.etk.refresh()")
                except Exception:
                    log.exception("refresh")
        self._refresh_timer = threading.Timer(0.08, fire)
        self._refresh_timer.daemon = True
        self._refresh_timer.start()

    def show(self, settings=False):
        if self.window is None:
            return
        try:
            self.visible = True
            self.window.show()
            self.window.restore()
            if settings and self.ready:
                self.window.evaluate_js("window.etk && window.etk.openSettings()")
        except Exception:
            log.exception("show")

    def update_background(self):
        pass   # Hintergrundfarbe kommt aus dem CSS; Fensterrahmen folgt Windows

    def hide(self):
        self.visible = False
        self.window.hide()
        self.updater.wake.set()               # wartet ein Update auf ein geschlossenes Fenster?

    # ------------------------------------------------------------------ Fenster
    def on_closing(self):
        if self.quitting:
            return True
        threading.Timer(0.01, self.hide).start()   # Schliessen = verstecken, Programm laeuft weiter
        return False

    def on_loaded(self):
        self.ready = True
        try:
            doc = self.window.dom.document
            doc.events.dragover += DOMEventHandler(lambda e: None, True, False)
            doc.events.drop += DOMEventHandler(self.on_drop, True, False)
        except Exception:
            log.exception("Drag&Drop anmelden")
        self.push_refresh()

    def on_drop(self, event):
        files = (event.get("dataTransfer") or {}).get("files") or []
        paths = [f.get("pywebviewFullPath") for f in files if f.get("pywebviewFullPath")]
        if paths:
            log.info("abgelegt: %s", paths)
            self.service.add_paths(paths, "manuell")

    # ------------------------------------------------------------------ Hintergrund
    def pump_events(self):
        """Ereignisse der Ordnerueberwachung (Eingang, virtueller Drucker, Downloads)."""
        while True:
            item = self.events.get()
            try:
                if item[0] == "datei":
                    self.service.add_paths([item[1]], item[2])
                elif item[0] == "zeigen":
                    # Desktop-Symbol erneut geklickt: liegt inzwischen eine neuere Version auf der Platte und
                    # ist nichts in Arbeit, gleich die neue Version starten statt das alte Fenster zu zeigen.
                    if self.service.restart_info() and self.service.is_idle():
                        log.info("neue Version auf der Platte (%s) – Neustart beim Öffnen",
                                 self.service.restart_info()["on_disk"])
                        self.restart()
                    else:
                        self.show()
                elif item[0] == "beenden":     # das Setup will Dateien ersetzen
                    log.info("Beenden angefordert (Setup)")
                    self.quit()
            except Exception:
                log.exception("Ereignis %s", item[:2])

    def start_tray(self):
        import pystray

        M = pystray.MenuItem                # Texte als Funktion: beim Aufbau des Menüs übersetzt (Sprachwechsel)
        v = __version__
        menu = pystray.Menu(
            M(lambda _: t("Labeldrop öffnen"), lambda: self.show(), default=True),
            M(lambda _: t("Einstellungen"), lambda: self.show(settings=True)),
            M(lambda _: t("Archiv (gedruckte Etiketten)"), lambda: Api(self).open_archive()),
            M(lambda _: t("Protokoll"), lambda: Api(self).open_log()),
            M(lambda _: t("Nach Updates suchen"), lambda: self.updater.check_now()),
            pystray.Menu.SEPARATOR,
            M(lambda _: t("Labeldrop {v} neu starten", v=v), lambda: self.restart()),
            M(lambda _: t("Labeldrop {v} beenden", v=v), lambda: self.quit()),
        )
        self.tray = pystray.Icon("Labeldrop", tray_icon_image(), self.tray_title(), menu)
        self.tray.run_detached()

    def tray_title(self):
        return t("Labeldrop {v} – Versandetiketten", v=__version__)

    def update_tray(self):
        """Nach einem Sprachwechsel: Menü und Hinweistext des Symbols im Infobereich neu."""
        if self.tray is None:
            return
        try:
            self.tray.title = self.tray_title()
            self.tray.update_menu()
        except Exception:                                  # noqa: BLE001 - kommt beim nächsten Start
            log.exception("Tray-Sprache")

    # ------------------------------------------------------------------ Updates
    def setup_printer(self):
        """Virtuellen Drucker einrichten (drucker.ps1). Windows fragt dabei evtl. nach Administratorrechten.
        Wartet auf das Skript (pywebview ruft die Api in eigenen Threads auf, die Oberflaeche bleibt bedienbar)
        und gibt die neuen Einstellungen zurueck."""
        script = os.path.join(PROGRAM_DIR, "drucker.ps1") if FROZEN else \
            os.path.join(PROGRAM_DIR, "packaging", "drucker.ps1")
        svc = self.service
        # nur die Windows-eigenen Module – aus PowerShell 7 gestartet, fände Windows PowerShell sonst dessen Fassungen
        modules = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "WindowsPowerShell", "v1.0",
                               "Modules")
        try:
            r = subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", script,
                                "-Einrichten"], creationflags=subprocess.CREATE_NO_WINDOW, timeout=300,
                               env=dict(os.environ, PSModulePath=modules))
            ok = r.returncode == 0
        except Exception as e:                      # noqa: BLE001 - nur melden
            log.warning("Drucker einrichten: %s", e)
            ok = False
        log.info("Drucker einrichten: %s", "ok" if ok else "gescheitert")
        with svc.lock:
            if ok:                                  # drucker.ps1 entfernt dabei den alten „Versandetikett (Etikettomat)“
                svc.cfg["virtual_printer"] = config.DEFAULTS["virtual_printer"]
                svc._save_cfg()
                self.watcher.refresh_printer()
            svc._say(t("Drucker „{name}“ ist eingerichtet.", name=config.DEFAULTS["virtual_printer"]) if ok else
                     t("Drucker nicht eingerichtet (Administratorrechte abgelehnt?) – Protokoll ansehen."),
                     "ok" if ok else "warn")
        svc._changed()
        return svc.settings()

    def may_install(self):
        """Still installieren nur, wenn niemand etwas davon merkt: Fenster zu, nichts in der Liste."""
        return not self.visible and self.service.is_idle()

    def install_update(self, start_args="--tray"):
        if self.updater.launch(start_args):
            self.quit()

    def restart(self):
        """Neu starten (z. B. nach einem Update): neue Instanz anstossen, die auf das Ende dieser wartet."""
        args = [sys.executable] + ([] if FROZEN else [os.path.join(ROOT, "Labeldrop.pyw")])
        try:
            subprocess.Popen(args + ["--neustart"], cwd=PROGRAM_DIR, close_fds=True,
                             creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP)
        except OSError:
            log.exception("Neustart")
            return
        log.info("Neustart angestossen")
        self.quit()

    def quit(self):
        self.quitting = True
        self.watcher.stop.set()
        self.updater.stop.set()
        self.updater.wake.set()
        try:
            if self.tray:
                self.tray.stop()
        except Exception:
            pass
        try:
            self.window.destroy()
        except Exception:
            pass

    def started(self):
        self.watcher.start()
        threading.Thread(target=self.pump_events, daemon=True, name="ereignisse").start()
        try:
            self.start_tray()
        except Exception:
            log.exception("Tray")
        if self.updated_from and not self.show_at_start and self.tray:
            threading.Timer(3, lambda: self.tray.notify(self.update_notice() + ".", "Labeldrop")).start()
        threading.Thread(target=self.updater.run, args=(self.may_install, self.install_update),
                         daemon=True, name="updates").start()
        if self.files:
            self.service.add_paths(self.files, "start")

    def on_before_show(self):
        """Im Fenster-Thread, sobald pywebview das Fenster angelegt hat und bevor es erscheint – auch beim Start
        versteckt im Infobereich."""
        try:
            hwnd = self.window.native.Handle.ToInt64()
        except Exception:                                 # noqa: BLE001 - dann bleibt es, wo Windows es hinstellt
            log.warning("Fenster-Handle fehlt", exc_info=True)
            return
        log.info("Fenster mittig bei %s", center_window(hwnd))

    def run(self):
        theme = self.cfg.get("theme", "dark")
        area = work_area()
        (width, height), min_size = fit_window(area)
        log.info("Fenster %d x %d (Arbeitsbereich %s)", width, height, area)
        self.window = webview.create_window(
            "Labeldrop", url=os.path.join(UI_DIR, "index.html"), js_api=Api(self),
            width=width, height=height, min_size=min_size, hidden=not self.show_at_start,
            background_color="#f3f4f6" if theme == "light" else "#111317", text_select=False)
        self.window.events.before_show += self.on_before_show
        self.window.events.closing += self.on_closing
        self.window.events.loaded += self.on_loaded
        ico = os.path.join(ROOT, "labeldrop.ico")
        webview.start(self.started, gui="edgechromium", private_mode=False, http_port=free_port(),
                      storage_path=os.path.join(config.LOCALDATA, "webview"),
                      icon=ico if os.path.exists(ico) else None,
                      debug=os.environ.get("LABELDROP_DEBUG") == "1")


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    setup_logging()
    cfg = config.load()
    tray_only = "--tray" in argv
    files = expand_paths([os.path.abspath(a) for a in argv if not a.startswith("--")])
    # --neustart: die alte Instanz beendet sich gerade – warten, bis sie die Sperre freigibt
    mutex, free = single_instance(MUTEX_NAME, wait=20 if "--neustart" in argv else 0)
    if not free:
        if not tray_only:
            hand_over(files, cfg)
        return
    log.info("Start %s (Web-Oberfläche), Dateien: %s, nur Tray: %s", __version__, files, tray_only)
    migrate.on_start()                      # bis 0.4.x hieß Labeldrop Etikettomat
    try:
        WebUI(files, show=not tray_only).run()
    except Exception:
        log.exception("Web-Oberfläche nicht startbar – nehme die einfache Oberfläche")
        del mutex
        from . import app
        app.main(argv)
        return
    finally:
        log.info("Ende")
