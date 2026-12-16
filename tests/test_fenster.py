"""Programmfenster: Größe passend zum Arbeitsbereich (fit_window) und mittig darauf (centered, center_window).
Nur unter Windows: webui braucht pywebview, center_window ein echtes Fenster – hier ein unsichtbares ohne WebView2.
  .venv\\Scripts\\python.exe tests\\test_fenster.py
"""
import os
import sys
import tempfile

if sys.platform != "win32":
    print("UEBERSPRUNGEN: nur unter Windows (pywebview, Win32-Fenster)")
    sys.exit(77)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
tmp = tempfile.mkdtemp(prefix="labeldrop_fenster_")
os.environ["APPDATA"] = tmp                 # webui lädt config – nie die echte Konfiguration
os.environ["LOCALAPPDATA"] = tmp

import win32api  # noqa: E402
import win32con  # noqa: E402
import win32gui  # noqa: E402

from labeldrop import webui  # noqa: E402


def main():
    # Größe: höchstens Wunschgröße und 94 % des Arbeitsbereichs, die Mindestgröße schrumpft mit
    assert webui.fit_window(None) == (webui.WINDOW, webui.WINDOW_MIN)
    assert webui.fit_window((2560, 1392)) == ((1260, 880), (860, 600))
    assert webui.fit_window((1024, 720)) == ((962, 676), (860, 600))       # Runner: 1024 x 768, Taskleiste 48 px
    assert webui.fit_window((810, 560)) == ((761, 526), (761, 526))
    print("Größe: Wunschgröße, 94 % des Arbeitsbereichs, Mindestgröße ok")

    # Lage: mittig im Arbeitsbereich – auch auf einem zweiten Bildschirm, mit Taskleiste oben; zu groß: bündig
    assert webui.centered((156, 156, 1118, 832), (0, 0, 1024, 720)) == (31, 22)    # Runner, vorher gestaffelt
    assert webui.centered((0, 0, 1260, 880), (1920, 0, 4480, 1392)) == (2570, 256)
    assert webui.centered((0, 0, 600, 400), (0, 48, 1024, 768)) == (212, 208)
    assert webui.centered((0, 0, 1300, 900), (-1280, 0, 0, 984)) == (-1280, 42)
    print("Lage: mittig, zweiter Bildschirm, Taskleiste oben, zu groß bündig ok")

    # echtes Fenster, unsichtbar wie beim Start im Infobereich: gestaffelt hingestellt wie von Windows, dann mittig.
    # Geprüft am Bildschirm, auf dem es danach liegt – der Mauszeiger darf sich derweil bewegen.
    w, h = 400, 300
    hwnd = win32gui.CreateWindowEx(0, "Static", "Labeldrop-Test", win32con.WS_OVERLAPPEDWINDOW,
                                   156, 156, w, h, 0, 0, 0, None)
    try:
        where = webui.center_window(hwnd)
        r = win32gui.GetWindowRect(hwnd)
        left, top, right, bottom = win32api.GetMonitorInfo(
            win32api.MonitorFromWindow(hwnd, win32con.MONITOR_DEFAULTTONEAREST))["Work"]
        assert where == r[:2], (where, r)
        assert (r[2] - r[0], r[3] - r[1]) == (w, h), r                                 # Größe bleibt
        assert abs((r[0] - left) - (right - r[2])) <= 1, (r, (left, top, right, bottom))
        assert abs((r[1] - top) - (bottom - r[3])) <= 1, (r, (left, top, right, bottom))
        assert not win32gui.IsWindowVisible(hwnd)                                      # bleibt versteckt
    finally:
        win32gui.DestroyWindow(hwnd)
    print("Echtes Fenster: mittig im Arbeitsbereich, Größe und Sichtbarkeit unverändert ok")
    print("ALLE PRUEFUNGEN OK")


if __name__ == "__main__":
    main()
