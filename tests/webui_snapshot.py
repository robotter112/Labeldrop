"""Bildschirmfotos der Web-Oberflaeche fuer docs/screenshots (Testinstanz mit eigener Konfiguration, druckt nichts).
  .venv\\Scripts\\python.exe tests\\webui_snapshot.py <ausgabeordner> [pdf ...]
Nur oeffentliche Muster-Etiketten verwenden - die Bilder landen im README.
"""
import ctypes
import os
import sys
import tempfile
import threading
import time
from ctypes import wintypes

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
tmp = tempfile.mkdtemp(prefix="labeldrop_web_")
os.environ["APPDATA"] = tmp
os.environ["LOCALAPPDATA"] = tmp

import win32gui  # noqa: E402
import win32process  # noqa: E402
import win32ui  # noqa: E402
from PIL import Image  # noqa: E402

from labeldrop import config, service, webui  # noqa: E402

cfg = config.load()
cfg["watch_downloads"] = False      # sonst landen echte Etiketten aus dem Download-Ordner in den Bildern
cfg["watch_folders"] = []
config.save(cfg)

service.printer.print_images = lambda *a, **k: {"cut_applied": True}   # kein echter Druck
out = sys.argv[1]
files = [os.path.abspath(f) for f in sys.argv[2:]]
os.makedirs(out, exist_ok=True)
ui = webui.WebUI(files=files, show=True)


def hwnd():
    res = []

    def cb(h, _):
        if win32gui.IsWindowVisible(h) and win32gui.GetWindowText(h) == "Labeldrop":
            if win32process.GetWindowThreadProcessId(h)[1] == os.getpid():
                res.append(h)
    win32gui.EnumWindows(cb, None)
    return res[0] if res else None


def capture(h):
    """Fenster zeichnet sich selbst (PrintWindow, PW_RENDERFULLCONTENT): klappt auch verdeckt, anders als ein
    Bildschirmausschnitt. Zugeschnitten auf den sichtbaren Rahmen (ohne den unsichtbaren Schattenrand)."""
    left, top, right, bottom = win32gui.GetWindowRect(h)
    wdc = win32gui.GetWindowDC(h)
    src = win32ui.CreateDCFromHandle(wdc)
    mem = src.CreateCompatibleDC()
    bmp = win32ui.CreateBitmap()
    try:
        bmp.CreateCompatibleBitmap(src, right - left, bottom - top)
        mem.SelectObject(bmp)
        ctypes.windll.user32.PrintWindow(h, mem.GetSafeHdc(), 2)
        info = bmp.GetInfo()
        img = Image.frombuffer("RGB", (info["bmWidth"], info["bmHeight"]), bmp.GetBitmapBits(True),
                               "raw", "BGRX", 0, 1)
    finally:
        mem.DeleteDC()
        src.DeleteDC()
        win32gui.ReleaseDC(h, wdc)
        win32gui.DeleteObject(bmp.GetHandle())
    frame = wintypes.RECT()
    if not ctypes.windll.dwmapi.DwmGetWindowAttribute(h, 9, ctypes.byref(frame), ctypes.sizeof(frame)):
        img = img.crop((frame.left - left, frame.top - top, frame.right - left, frame.bottom - top))
    return img


def shot(name, wait=1.5):
    time.sleep(wait)
    h = hwnd()
    if h:
        capture(h).save(os.path.join(out, name), optimize=True)
        print("Bild:", name, flush=True)


def js(code):
    return ui.window.evaluate_js(code)


def click(sel, wait=1.0):
    time.sleep(wait)
    return js(f"(function(){{var e=document.querySelector({sel!r}); if(e){{e.click(); return true}} return false}})()")


def scenario():
    end = time.time() + 90
    while time.time() < end and not (ui.ready and ui.service.pending == 0 and len(ui.service.items) >= len(files)):
        time.sleep(0.3)
    time.sleep(3)
    try:
        shot("liste-dunkel.png")
        click(".thumb [data-act=zoom]")
        shot("lupe.png", 2.0)
        click("[data-act=modal-close]")
        js("window.etk.openSettings()")
        shot("einstellungen.png", 2.0)
        click("[data-act=back]")
        print("Thema umgeschaltet:", click("[data-act=theme]", 1.5), flush=True)
        shot("liste-hell.png", 2.0)
        print("Drucken geklickt:", click("[data-act=print]", 0.5), flush=True)
        shot("rollenwechsel.png", 2.5)
        print("Rolle ok geklickt:", click("[data-act=swap-ok]", 0.5), flush=True)
        time.sleep(4)
        click("[data-act=theme]")
        shot("zuletzt-gedruckt.png", 2.5)
        print("Druck geoeffnet:", click("[data-act=history-open]", 0.5), flush=True)
        shot("zuletzt-gedruckt-gross.png", 2.5)
        click("[data-act=modal-close]")
        ui.service.update_settings({"language": "en"})
        js("window.etk.refresh()")
        shot("englisch.png", 2.5)
    finally:
        ui.quit()


orig = ui.started


def started():
    orig()
    threading.Thread(target=scenario, daemon=True).start()


ui.started = started
ui.run()
print("fertig")
