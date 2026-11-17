"""Alle Vorschau-PNGs eines Ordners als Kontaktbogen (Thumbnails mit Dateinamen) zusammenfassen."""
import glob
import os
import sys

from PIL import Image, ImageDraw

src = sys.argv[1]
out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(src, "_kontaktbogen.png")
filt = sys.argv[3] if len(sys.argv) > 3 else ""
files = [f for f in sorted(glob.glob(os.path.join(src, "*.png"))) if not os.path.basename(f).startswith("_")
         and filt in os.path.basename(f)]
TW, TH, cols = 300, 330, 5
sheet = Image.new("RGB", (cols * TW, ((len(files) + cols - 1) // cols) * (TH + 30)), "white")
d = ImageDraw.Draw(sheet)
for i, f in enumerate(files):
    im = Image.open(f).convert("RGB")
    im.thumbnail((TW - 10, TH - 10))
    x, y = (i % cols) * TW, (i // cols) * (TH + 30)
    sheet.paste(im, (x + 5, y + 5))
    name = os.path.basename(f)[:-4]
    d.text((x + 5, y + TH - 2), f"{i + 1}. {name[:44]}", fill="black")
    d.text((x + 5, y + TH + 12), name[44:88], fill="black")
sheet.save(out)
print(out, len(files))
