"""Test: eine PDF-Seite wie ein Browser auf einen Windows-Drucker schicken (GDI, Seitenformat A4/Letter).
  .venv\\Scripts\\python.exe tests\\print_to_virtual.py <pdf> ["Versandetikett (Etikettomat)"]
"""
import sys

import pymupdf
import win32con
import win32gui
import win32print
import win32ui
from PIL import Image, ImageWin

pdf = sys.argv[1]
name = sys.argv[2] if len(sys.argv) > 2 else "Versandetikett (Etikettomat)"
page = pymupdf.open(pdf)[0]
h = win32print.OpenPrinter(name)
dm = win32print.GetPrinter(h, 2)["pDevMode"]
dm.PaperSize = win32con.DMPAPER_LETTER if page.rect.width > 600 else win32con.DMPAPER_A4
dm.Fields |= win32con.DM_PAPERSIZE
win32print.ClosePrinter(h)
dc = win32ui.CreateDCFromHandle(win32gui.CreateDC("WINSPOOL", name, dm))
dpi = dc.GetDeviceCaps(88)
offx, offy = dc.GetDeviceCaps(112), dc.GetDeviceCaps(113)
pix = page.get_pixmap(dpi=min(dpi, 300))
img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
f = dpi / min(dpi, 300)
dc.StartDoc("Testseite " + pdf.split("\\")[-1])
dc.StartPage()
ImageWin.Dib(img).draw(dc.GetHandleOutput(), (-offx, -offy, round(img.width * f) - offx, round(img.height * f) - offy))
dc.EndPage()
dc.EndDoc()
dc.DeleteDC()
print(f"gesendet an '{name}' ({dpi} dpi)")
