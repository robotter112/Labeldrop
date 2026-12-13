"""Selbsttest des fertigen Programms: Labeldrop.exe --selbsttest <Ergebnisdatei>

Läuft nach jedem Build in der EXE (tools/build.py) und prüft, ob alle Bausteine darin funktionieren:
PDF lesen und rendern, Barcodes schreiben und lesen, ein Etikett durch die ganze Verarbeitung schicken,
Signaturprüfung, Oberfläche (WebView2 über pythonnet), Notfall-Oberfläche (Tk), Drucker, Infobereich.
Ändert nichts, druckt nichts, öffnet kein Fenster. Rückgabe 0 = alles in Ordnung.
"""
import os
import sys
import time
import traceback

# Testvektor mit einem Wegwerf-Schlüssel (nur für diesen Test, kein Release-Schlüssel)
TEST_KEY = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAILm2bz5xd4zIQuhsXVZ1J+ydS4ryq/Y04TLhHyvTWXiL"
TEST_MSG = b"Etikettomat Selbsttest"           # feste Testdaten (signiert, nicht umbenennen)
TEST_SIG = """-----BEGIN SSH SIGNATURE-----
U1NIU0lHAAAAAQAAADMAAAALc3NoLWVkMjU1MTkAAAAgubZvPnF3jMhC6GxdVnUn7J1Liv
Kr9jThMuEfK9NZeIsAAAAWZXRpa2V0dG9tYXQtc2VsYnN0dGVzdAAAAAAAAAAGc2hhNTEy
AAAAUwAAAAtzc2gtZWQyNTUxOQAAAEAVqnjiyj4fYoRAPpt2kjD2/ysHm1GllYzkIDZNRJ
Pr5s2NRfH5X9FV0AhmFAU/gIYnrQxSCzYpwyzi1Rnv/14M
-----END SSH SIGNATURE-----
"""
CODE = "ETK-SELBSTTEST-2026"


def _ver(dist):
    from importlib.metadata import PackageNotFoundError, version
    try:
        return version(dist)
    except PackageNotFoundError:
        return "?"


def _pdf_with_barcode():
    import numpy as np
    import pymupdf
    import zxingcpp
    from PIL import Image
    import io
    bc = zxingcpp.write_barcode_to_image(zxingcpp.create_barcode(CODE, zxingcpp.BarcodeFormat.Code128), scale=4)
    buf = io.BytesIO()
    Image.fromarray(np.array(bc)).save(buf, "PNG")
    doc = pymupdf.open()
    page = doc.new_page(width=288, height=432)                      # 4 x 6 Zoll
    page.insert_text((24, 40), "Labeldrop Selbsttest", fontsize=14)
    page.insert_image(pymupdf.Rect(24, 80, 264, 160), stream=buf.getvalue())
    return doc.tobytes()


def step_pdf_barcode():
    import numpy as np
    import pymupdf
    import zxingcpp
    doc = pymupdf.open(stream=_pdf_with_barcode(), filetype="pdf")
    pix = doc[0].get_pixmap(dpi=203, colorspace=pymupdf.csGRAY)
    img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width)
    found = [r.text for r in zxingcpp.read_barcodes(img)]
    assert CODE in found, f"Barcode nicht gelesen: {found}"
    return f"PyMuPDF {pymupdf.VersionBind}, zxing-cpp {_ver('zxing-cpp')}"


def step_pipeline():
    from . import config, pipeline
    cfg = config.load()
    jobs = pipeline.process(_pdf_with_barcode(), cfg, source_name="selbsttest.pdf")
    assert jobs, "kein Etikett erkannt"
    codes = [t for j in jobs if j.check for (_f, t) in j.check.source]
    assert CODE in codes, f"Code nicht im Etikett: {codes}"
    return f"{len(jobs)} Etikett, {jobs[0].plan.media.name}, {jobs[0].image.size[0]}x{jobs[0].image.size[1]} px"


def step_signature():
    from . import sshsig, updater
    sshsig.verify(TEST_MSG, TEST_SIG, "etikettomat-selbsttest", [TEST_KEY])
    try:
        sshsig.verify(TEST_MSG + b"!", TEST_SIG, "etikettomat-selbsttest", [TEST_KEY])
    except sshsig.SignatureError:
        pass
    else:
        raise AssertionError("veränderte Daten wurden akzeptiert")
    for k in updater.TRUSTED_KEYS:
        sshsig.parse_public_key(k)
    return f"{len(updater.TRUSTED_KEYS)} Herausgeber-Schlüssel"


def step_ui_files():
    from . import webui
    missing = [f for f in ("index.html", "app.js", "app.css") if not os.path.isfile(os.path.join(webui.UI_DIR, f))]
    assert not missing, f"fehlt: {missing}"
    ico = os.path.join(webui.ROOT, "labeldrop.ico")
    assert os.path.isfile(ico), "Symbol fehlt"
    return webui.UI_DIR


def step_webview():
    import webview
    from webview.platforms import edgechromium   # lädt pythonnet (clr) und die WebView2-Bibliotheken
    return f"pywebview {_ver('pywebview')}, pythonnet {_ver('pythonnet')} ({edgechromium.__name__})"


def step_tk():
    import tkinter
    import tkinterdnd2  # noqa: F401
    return f"Tk {tkinter.TkVersion}"


def step_printer():
    import win32print
    names = [p[2] for p in win32print.EnumPrinters(win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS)]
    return f"{len(names)} Drucker"


def step_tray():
    import pystray._win32  # noqa: F401
    import win32event  # noqa: F401
    return "ok"


STEPS = [("PDF + Barcode", step_pdf_barcode), ("Verarbeitung", step_pipeline), ("Signaturprüfung", step_signature),
         ("Oberflächen-Dateien", step_ui_files), ("WebView2/pythonnet", step_webview), ("Tk", step_tk),
         ("Drucker", step_printer), ("Infobereich", step_tray)]


def main(out_path=None):
    from . import __version__
    out = open(out_path, "w", encoding="utf-8") if out_path else sys.stdout

    def emit(line):
        """Sofort schreiben: stürzt ein Baustein hart ab, steht trotzdem da, wie weit es kam."""
        if out:
            out.write(line + "\n")
            out.flush()

    if out_path:
        import faulthandler
        faulthandler.enable(file=out)            # harter Absturz (z. B. in einer DLL): Stelle mitschreiben
    emit(f"Labeldrop {__version__} Selbsttest {time.strftime('%Y-%m-%d %H:%M:%S')}")
    emit(f"Programm: {sys.executable} (frozen={bool(getattr(sys, 'frozen', False))})")
    failed = 0
    for name, fn in STEPS:
        emit(f"...     {name}")
        t = time.perf_counter()
        try:
            info = fn()
            emit(f"ok      {name}: {info} ({time.perf_counter() - t:.1f} s)")
        except Exception as e:
            failed += 1
            emit(f"FEHLER  {name}: {e!r}")
            emit("        " + traceback.format_exc().replace("\n", "\n        "))
    emit("ALLES OK" if not failed else f"{failed} FEHLER")
    if out_path:
        out.close()
    return 1 if failed else 0
