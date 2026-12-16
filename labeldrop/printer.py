"""Druck ueber den Windows-Treiber (GDI) mit dem passenden Treiber-Papierformat.

Das Bild wird 1:1 in Geraetepixeln gezeichnet - der Treiber skaliert nichts mehr.
Mit output_file schreibt der Treiber seine Druckdaten in eine Datei statt an den Drucker
(Trockenlauf ohne Etikettenverbrauch).
"""
import re

from PIL import ImageWin

from .i18n import t

try:
    import win32con
    import win32gui
    import win32print
    import win32ui
except ImportError:      # nicht unter Windows (z. B. Tests auf dem CI-Runner): Drucken meldet einen Fehler

    class _NurWindows:
        def __getattr__(self, name):
            raise OSError("Drucken geht nur unter Windows (pywin32 fehlt)")

    win32con = win32gui = win32print = win32ui = _NurWindows()

DC_PAPERS, DC_PAPERNAMES, DC_PAPERSIZE = 2, 16, 3
HORZRES, VERTRES, LOGPIXELSX, LOGPIXELSY = 8, 10, 88, 90
PHYSICALWIDTH, PHYSICALHEIGHT, PHYSICALOFFSETX, PHYSICALOFFSETY = 110, 111, 112, 113


def forms(printer):
    """{Formatname: (RawKind, (Breite, Hoehe) in 0,1 mm)} laut Treiber."""
    h = win32print.OpenPrinter(printer)
    try:
        port = win32print.GetPrinter(h, 2)["pPortName"]
    finally:
        win32print.ClosePrinter(h)
    names = win32print.DeviceCapabilities(printer, port, DC_PAPERNAMES)
    kinds = win32print.DeviceCapabilities(printer, port, DC_PAPERS)
    sizes = win32print.DeviceCapabilities(printer, port, DC_PAPERSIZE)
    out = {}
    for n, k, s in zip(names, kinds, sizes):
        out[n.strip("\x00").strip()] = (k, (s["x"], s["y"]) if isinstance(s, dict) else tuple(s))
    return out


def status(printer):
    h = win32print.OpenPrinter(printer)
    try:
        info = win32print.GetPrinter(h, 2)
        return {"status": info["Status"], "jobs": info["cJobs"], "port": info["pPortName"],
                "attributes": info["Attributes"]}
    finally:
        win32print.ClosePrinter(h)


def _devmode(printer, rawkind, cut=None):
    """DEVMODE fuer den Auftrag: Papierformat (RawKind) und optional Schneiden (cut_every, cut_at_end)."""
    h = win32print.OpenPrinter(printer)
    try:
        dm = win32print.GetPrinter(h, 2)["pDevMode"]
        cut_ok = None
        if cut is not None:
            from . import printticket
            cut_ok = printticket.apply_cut(printer, dm, *cut)
        dm.PaperSize = rawkind
        dm.Orientation = win32con.DMORIENT_PORTRAIT
        dm.Copies = 1
        dm.Fields |= win32con.DM_PAPERSIZE | win32con.DM_ORIENTATION | win32con.DM_COPIES
        win32print.DocumentProperties(0, h, printer, dm, dm, win32con.DM_IN_BUFFER | win32con.DM_OUT_BUFFER)
        return dm, cut_ok
    finally:
        win32print.ClosePrinter(h)


def device_info(printer, form_name):
    fm = forms(printer)
    if form_name not in fm:
        raise KeyError(t("Papierformat „{form}“ gibt es im Treiber von „{printer}“ nicht.", form=form_name,
                         printer=printer) + f" ({', '.join(fm)})")
    dm, _ = _devmode(printer, fm[form_name][0])
    hdc = win32gui.CreateDC("WINSPOOL", printer, dm)
    dc = win32ui.CreateDCFromHandle(hdc)
    try:
        return {k: dc.GetDeviceCaps(v) for k, v in dict(
            dpi_x=LOGPIXELSX, dpi_y=LOGPIXELSY, horzres=HORZRES, vertres=VERTRES, phys_w=PHYSICALWIDTH,
            phys_h=PHYSICALHEIGHT, off_x=PHYSICALOFFSETX, off_y=PHYSICALOFFSETY).items()}
    finally:
        dc.DeleteDC()


def print_images(printer, form_name, images, docname="Labeldrop", output_file=None, cut=None):
    """images: PIL-Bilder in Rollengroesse bei Drucker-dpi. Eine Seite pro Bild.
    cut: None = Treiber-Standard, sonst (cut_every, cut_at_end): cut_every 0 = nicht zwischen den
    Etiketten schneiden (Bogen), 1 = nach jedem, N = nach jedem N-ten; cut_at_end = am Ende schneiden."""
    fm = forms(printer)
    if form_name not in fm:
        raise KeyError(t("Papierformat „{form}“ gibt es im Treiber von „{printer}“ nicht.", form=form_name,
                         printer=printer))
    dm, cut_ok = _devmode(printer, fm[form_name][0], cut)
    hdc = win32gui.CreateDC("WINSPOOL", printer, dm)
    dc = win32ui.CreateDCFromHandle(hdc)
    try:
        dpi = dc.GetDeviceCaps(LOGPIXELSX)
        offx, offy = dc.GetDeviceCaps(PHYSICALOFFSETX), dc.GetDeviceCaps(PHYSICALOFFSETY)
        dc.StartDoc(docname, output_file) if output_file else dc.StartDoc(docname)
        for img in images:
            if img.info.get("dpi_target") and img.info["dpi_target"] != dpi:
                raise RuntimeError(f"Bild fuer {img.info['dpi_target']} dpi, Drucker meldet {dpi} dpi")
            dc.StartPage()
            dib = ImageWin.Dib(img.convert("L"))
            # Bild beginnt an der physischen Etikettenkante -> um den nicht druckbaren Rand verschieben
            dib.draw(dc.GetHandleOutput(), (-offx, -offy, img.width - offx, img.height - offy))
            dc.EndPage()
        dc.EndDoc()
    finally:
        dc.DeleteDC()
    return {"cut_applied": cut_ok}


def printer_names():
    flags = win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS
    return sorted({p[2] for p in win32print.EnumPrinters(flags)}, key=str.lower)


def port_file(name):
    """Datei, in die ein Drucker mit Datei-Anschluss schreibt (der virtuelle Drucker: „Microsoft Print To PDF“ an
    einem lokalen Anschluss, der ein Dateipfad ist) – None, wenn es den Drucker nicht gibt oder er anders druckt."""
    if not name:
        return None
    try:
        h = win32print.OpenPrinter(name)
        try:
            port = win32print.GetPrinter(h, 2)["pPortName"] or ""
        finally:
            win32print.ClosePrinter(h)
    except Exception:                       # noqa: BLE001 - kein Drucker, kein Windows, kein Zugriff
        return None
    return port if re.match(r"^[A-Za-z]:\\.+\.pdf$", port, re.I) else None


def status_text(printer):
    """Kurzer Status fuer die Oberflaeche: (ok, Text)."""
    try:
        st = status(printer)
    except Exception:
        return False, t("nicht gefunden")
    s, attr = st["status"], st["attributes"]
    if attr & 0x400 or s & 0x80:
        return False, t("offline")
    if s & 0x1:
        return False, t("angehalten")
    if s & 0x10:
        return False, t("Etiketten leer")
    if s & 0x2:
        return False, t("Fehler")
    return True, t("bereit")
