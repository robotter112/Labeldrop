"""Barcode-Gegencheck: liest alle Codes im Original (hochaufloesend) und im fertigen 203-dpi-Druckbild.

Ergebnis: welche Codes im Original stehen und ob jeder davon im Druckbild identisch lesbar ist.
"""
from dataclasses import dataclass, field

import pymupdf
from PIL import Image

from .i18n import t

try:
    import zxingcpp
except ImportError:      # Pruefung ist optional
    zxingcpp = None


@dataclass
class Check:
    source: list = field(default_factory=list)     # [(Format, Text)]
    printed: list = field(default_factory=list)
    missing: list = field(default_factory=list)    # im Original, aber im Druckbild nicht lesbar

    @property
    def ok(self):
        return not self.missing

    def summary(self):
        if zxingcpp is None:
            return t("Barcode-Prüfung nicht verfügbar")
        if not self.source:
            return t("keine Barcodes im Original gefunden")
        if self.ok:
            return t("alle {n} Codes lesbar", n=len(self.source))
        return t("{n} von {total} Codes NICHT lesbar: {codes}", n=len(self.missing), total=len(self.source),
                 codes=", ".join(f"{fmt} {text[:20]}" for fmt, text in self.missing))


def _read(img):
    out = set()
    for scale in (1.0,):
        res = zxingcpp.read_barcodes(img, try_rotate=True, try_downscale=True)
        for b in res:
            out.add((str(b.format).split(".")[-1], b.text))
    return out


def source_image(doc, label, dpi=400):
    if label.image_xref:
        from .detect import load_image
        img = load_image(doc, label.image_xref)
        return img.crop(label.image_crop) if label.image_crop else img
    old = pymupdf.TOOLS.anti_aliasing_values() if hasattr(pymupdf.TOOLS, "anti_aliasing_values") else None
    pymupdf.TOOLS.set_aa_level(8)
    try:
        pix = doc[label.page].get_pixmap(clip=label.rect, dpi=dpi, colorspace=pymupdf.csGRAY, alpha=False)
    finally:
        pymupdf.TOOLS.set_aa_level(0)
    return Image.frombytes("L", (pix.width, pix.height), pix.samples)


def check(doc, label, printed_img):
    c = Check()
    if zxingcpp is None:
        return c
    src = _read(source_image(doc, label))
    # Druckbild: wie ein Scanner es sieht - 1 Bit, mit weissem Rand
    out = _read(printed_img.convert("L"))
    c.source = sorted(src)
    c.printed = sorted(out)
    c.missing = sorted(src - out)
    return c
