"""Diagnose: warum ein Barcode nicht vergroessert werden darf (Grenzen/Ruhezone). Druckt nichts."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from etikettomat import barcodes, config, detect, render  # noqa: E402

pdf = sys.argv[1]
cfg = config.load()
doc, labels = detect.analyze(pdf, trim_footer=True)
lab = labels[0]
p = render.plan(lab, config.media_list(cfg), None, 1.5)
dpi = 203
img = render.label_image(doc, lab, p, dpi).point(lambda v: 255 if v > 150 else 0, "1")
MW, MH = round(p.media.w_mm / 25.4 * dpi), round(p.media.h_mm / 25.4 * dpi)
from PIL import Image  # noqa: E402
canvas = Image.new("1", (MW, MH), 1)
x, y = (MW - img.width) // 2, (MH - img.height) // 2
canvas.paste(img, (x, y))
hi = render.label_image(doc, lab, p, dpi * render.HI, aa=True)
mx, my = p.media.margin_x_mm / 25.4 * dpi, p.media.margin_y_mm / 25.4 * dpi
m = 1.5 / 25.4 * dpi
limit = (max(x - m, mx), max(y - m, my), min(x + img.width + m, MW - mx), min(y + img.height + m, MH - my))
print("Massstab", p.scale, "Etikett im Bild x", x, "-", x + img.width, "Grenze", [round(v) for v in limit])

# barcodes.rebuild mit Protokoll der Ablehnungsgruende nachbauen
orig_pattern = barcodes._pattern


def pattern(widths, fmt, s, ls=1.0):
    c = orig_pattern(widths, fmt, s, ls)
    print(f"  {fmt}: {len(widths)} Elemente, Kandidaten {[d for _, d in c]}, Gesamtlaengen {[sum(w) for w, _ in c]}")
    return c


barcodes._pattern = pattern
out, notes = barcodes.rebuild(canvas, hi, render.HI, (x, y), label_scale=p.scale, limit=limit)
for n in notes:
    print("  ->", n)
arr = ~np.asarray(canvas.convert("L")).astype(bool)
print("Bildgroesse", arr.shape)
