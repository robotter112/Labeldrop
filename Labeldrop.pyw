"""Startdatei: pythonw Labeldrop.pyw [--tray] [--tk] [Dateien...]  (ohne Konsolenfenster).
Im installierten Programm ist das Labeldrop.exe (PyInstaller baut sie aus dieser Datei).

--tk erzwingt die einfache Oberflaeche (Notfall), sonst Web-Oberflaeche (WebView2).
--selbsttest <Datei> prueft alle Bausteine und schreibt das Ergebnis in die Datei (Build-Pruefung).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

if "--selbsttest" in sys.argv:
    from labeldrop.selftest import main  # noqa: E402
    rest = [a for a in sys.argv[1:] if a != "--selbsttest"]
    sys.exit(main(rest[0] if rest else None))
elif "--tk" in sys.argv:
    from labeldrop.app import main  # noqa: E402
    main([a for a in sys.argv[1:] if a != "--tk"])
else:
    from labeldrop.webui import main  # noqa: E402
    main(sys.argv[1:])
