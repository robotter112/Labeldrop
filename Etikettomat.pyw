"""Startdatei: pythonw Etikettomat.pyw [--tray] [--tk] [Dateien...]  (ohne Konsolenfenster).

--tk erzwingt die einfache Oberflaeche (Notfall), sonst Web-Oberflaeche (WebView2).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

if "--tk" in sys.argv:
    from etikettomat.app import main  # noqa: E402
    main([a for a in sys.argv[1:] if a != "--tk"])
else:
    from etikettomat.webui import main  # noqa: E402
    main(sys.argv[1:])
