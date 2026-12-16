"""Findet Versandetiketten auf PDF-Seiten.

Ergebnis pro Etikett ist ein Label: Seite + Ausschnitt (Vektor-Clip oder eingebettetes Bild)
+ Art (DHL Retoure, Internetmarke, ...) + Kategorie ("paket"/"brief") fuer die Rollenwahl.
"""
import io
import re
from dataclasses import dataclass, field

import pymupdf

from .i18n import note

MM = 72 / 25.4


def mm(v):
    return v / MM


@dataclass
class Label:
    page: int                      # 0-basiert
    kind: str                      # dhl_retoure, dhl_paket, amazon_retoure, internetmarke, ups, hermes, ...
    title: str                     # Anzeigename
    category: str                  # "paket" oder "brief"
    rect: pymupdf.Rect             # Ausschnitt in Seitenkoordinaten (nach remove_rotation)
    upright: int = 0               # Drehung (Grad, gegen Uhrzeigersinn) damit Text normal lesbar ist
    image_xref: int = 0            # >0: Etikett ist ein eingebettetes Rasterbild
    image_size_mm: tuple = None    # physische Groesse des (beschnittenen) Rasterbilds
    image_crop: tuple = None       # Pixel-Ausschnitt im Rasterbild
    no_scale: bool = False         # Briefmarken nie skalieren
    score: float = 0.0
    notes: list = field(default_factory=list)
    trimmed: str = None            # weggelassene Fusszeile

    @property
    def size_mm(self):
        if self.image_xref and self.image_size_mm:
            return self.image_size_mm
        return mm(self.rect.width), mm(self.rect.height)


# --------------------------------------------------------------------------- Klassifikation

KINDS = [
    # (kind, Titel, Kategorie, Muster)
    ("internetmarke", "Internetmarke", "brief",
     re.compile(r"\b[0-9A-F]{2} [0-9A-F]{4} [0-9A-F]{4} \d{2} \d{4} [0-9A-F]{4}\b|INTERNETMARKE|"
                r"Deutsche Post.*?(EINSCHREIBEN|Warensendung|B[üu]chersendung|\bIM\s+\d\d\.\d\d\.\d\d)|"
                r"(EINSCHREIBEN|Warensendung|B[üu]chersendung|\bIM\s+\d\d\.\d\d\.\d\d).*?Deutsche Post", re.S)),
    ("amazon_retoure", "Amazon-Rücksendung", "paket", re.compile(r"R[üu]cksendeetikett|R[üu]cksendungs[üu]bersicht|amazon", re.I)),
    ("dhl_retoure", "DHL Retoure", "paket", re.compile(r"DHL Retoure|Retoure@|DHL RETOURE")),
    ("dhl_warenpost", "DHL Warenpost", "paket", re.compile(r"Warenpost", re.I)),
    ("dhl_paket", "DHL Paket", "paket", re.compile(r"\bDHL\b.*?(Leitcode|Identcode|Sendungsnummer|Paket|P[äa]ckchen)|(Leitcode|Identcode).*?\bDHL\b", re.S)),
    ("ups", "UPS", "paket", re.compile(r"\b1Z ?[0-9A-Z]{3} ?[0-9A-Z]{3} ?[0-9A-Z]{2} ?[0-9A-Z]{4} ?[0-9A-Z]{4}\b|\bUPS\b")),
    ("hermes", "Hermes", "paket", re.compile(r"\bHermes\b", re.I)),
    ("gls", "GLS", "paket", re.compile(r"\bGLS\b")),
    ("dpd", "DPD", "paket", re.compile(r"\bDPD\b")),
]


def classify(text, meta):
    creator = f"{meta.get('creator', '')} {meta.get('producer', '')}"
    if "deutschepost" in creator.replace(" ", "").lower() or "Deutsche Post AG" in creator:
        return KINDS[0][:3]          # Internetmarke-PDFs (auch Vorschau/MUSTER) tragen diese Kennung
    for kind, title, cat, rx in KINDS:
        if rx.search(text):
            return kind, title, cat
    return "unbekannt", "Unbekanntes Etikett", "auto"   # auto = kleinste Rolle, auf die es 1:1 passt


# --------------------------------------------------------------------------- Bausteine

LABEL_WORDS = re.compile(
    r"\b(Von|An|Empf[äa]nger|Absender|Sendungsn(?:r|ummer)|Leitcode|Identcode|Routingcode|Tracking|Ship ?to|"
    r"From|To|Paket|P[äa]ckchen|Retoure|Deutsche Post|DHL|Hermes|DPD|GLS|UPS|EINSCHREIBEN|Warensendung)\b", re.I)
INFO_WORDS = re.compile(
    r"(f[üu]r Ihre Unterlagen|Drucken Sie|Tipp:|So sendest|Schneide|Annahmestellen|G[üu]ltigkeit|nicht lesbar|"
    r"Artikelbeschreibung|Hinweis|Anleitung|Einlieferungsbeleg|Quittung|Sendungsinformation|instructions|"
    r"Bitte (?:kleben|falten|geben|entfernen)|fold|cut here)", re.I)


def remove_rotation(doc):
    for page in doc:
        if page.rotation:
            page.remove_rotation()


def is_full_span_line(r, W, H):
    return (r.height < 1.5 and r.width >= 0.85 * W) or (r.width < 1.5 and r.height >= 0.85 * H)


def cut_lines(page, drawings):
    """Lange gerade Linien ueber (fast) die ganze Seite = Schnitt-/Faltlinien. Auch gestrichelte
    Linien aus vielen kurzen Segmenten werden erkannt (Segmente auf gleicher Hoehe aufsummiert)."""
    W, H = page.rect.width, page.rect.height
    hs, vs = [], []
    hbuck, vbuck = {}, {}
    for d in drawings:
        r = d["rect"]
        if r.height < 1.5 and r.width >= 0.85 * W:
            hs.append((r.y0 + r.y1) / 2)
        elif r.width < 1.5 and r.height >= 0.85 * H:
            vs.append((r.x0 + r.x1) / 2)
        elif r.height < 1.5 and r.width < 0.2 * W:  # Strichel-Segment
            k = round((r.y0 + r.y1) / 2)
            hbuck.setdefault(k, []).append(r)
        elif r.width < 1.5 and r.height < 0.2 * H:
            k = round((r.x0 + r.x1) / 2)
            vbuck.setdefault(k, []).append(r)
    for k, segs in hbuck.items():
        if len(segs) >= 10 and sum(s.width for s in segs) > 0.3 * W and \
                max(s.x1 for s in segs) - min(s.x0 for s in segs) >= 0.85 * W:
            hs.append(k)
    for k, segs in vbuck.items():
        if len(segs) >= 10 and sum(s.height for s in segs) > 0.3 * H and \
                max(s.y1 for s in segs) - min(s.y0 for s in segs) >= 0.85 * H:
            vs.append(k)
    return _dedupe(hs), _dedupe(vs)


def _dedupe(vals, tol=3):
    out = []
    for v in sorted(vals):
        if not out or v - out[-1] > tol:
            out.append(v)
    return out


def barcode_groups(drawings):
    """Zeichnungsgruppen mit vielen Rechtecken: lineare Barcodes (parallele Balken) und 2D-Codes."""
    linear, matrix = [], []
    for d in drawings:
        rs = [it[1] for it in d["items"] if it[0] == "re"]
        if len(rs) < 10:
            continue
        r = d["rect"]
        thin_v = sum(1 for x in rs if x.height > 4 * x.width)
        thin_h = sum(1 for x in rs if x.width > 4 * x.height)
        if max(thin_v, thin_h) >= 0.8 * len(rs) and len(rs) < 400:
            linear.append(r)
        elif 0.7 < (r.width / max(r.height, 0.1)) < 1.4:
            matrix.append(r)
    return linear, matrix


def image_infos(page):
    try:
        return page.get_image_info(xrefs=True)
    except Exception:
        return []


def score_rect(page, reg, drawings, images):
    text = page.get_text("text", clip=reg)
    s = 3 * len(LABEL_WORDS.findall(text)) - 6 * len(INFO_WORDS.findall(text))
    s -= sum(1 for ln in text.splitlines() if len(ln) > 90)          # Fliesstext
    linear, matrix = barcode_groups([d for d in drawings if reg.contains(d["rect"])])
    s += 12 * len(linear) + 3 * len(matrix)
    for im in images:
        r = pymupdf.Rect(im["bbox"])
        if reg.contains(r):
            ar = r.width / max(r.height, 0.1)
            if ar > 2.5 or ar < 0.4:
                s += 8      # Barcode als Bild
            elif 0.8 < ar < 1.25 and r.width < 45 * MM:
                s += 3      # 2D-Code als Bild
    return s


def content_bbox(page, reg, drawings, hs, vs, skip=()):
    """Vereinigung aller Inhalte in reg (ohne Schnittlinien und Scheren-Symbole darauf).
    skip: Textbloecke (Rechtecke), die nicht mitzaehlen (z.B. DHL-Fusszeile)."""
    W, H = page.rect.width, page.rect.height
    box = pymupdf.Rect()
    for d in drawings:
        r = d["rect"]
        if is_full_span_line(r, W, H):
            continue
        if max(r.width, r.height) < 15 * MM and (
                any(r.y0 - 6 * MM < y < r.y1 + 6 * MM for y in hs) or
                any(r.x0 - 6 * MM < x < r.x1 + 6 * MM for x in vs)):
            continue  # Schere auf der Schnittlinie
        if d.get("fill") == (1.0, 1.0, 1.0) and not d.get("color"):
            continue  # weisse Flaechen
        if r.height < 1.5 and r.width < 0.2 * W and any(abs((r.y0 + r.y1) / 2 - y) < 2 for y in hs):
            continue  # Strichel-Segment einer Schnittlinie
        if r.width < 1.5 and r.height < 0.2 * H and any(abs((r.x0 + r.x1) / 2 - x) < 2 for x in vs):
            continue
        if reg.intersects(r):
            box |= (r & reg)
    for b in page.get_text("blocks", clip=reg):
        if b[4].strip():
            r = pymupdf.Rect(b[:4])
            if any(abs((r & k).get_area() - r.get_area()) < 0.2 * r.get_area() + 1 for k in skip):
                continue
            box |= (r & reg)
    for im in image_infos(page):
        r = pymupdf.Rect(im["bbox"])
        if reg.intersects(r):
            box |= (r & reg)
    return box


# Reine Herkunfts-/Formatvermerke am unteren Rand von DHL-Labels (keine Versandinformation)
FOOTER_RX = re.compile(r"^(Retoure@\S+|.*@DHL\b.*|Common Label\b.*|A[3-6]|910-\d{3}-\d{3}\S*)$", re.I)


def trim_footer(page, box, upright, drawings, hs, vs, zone_mm=8):
    """DHL-Fusszeile am unteren Rand (in Leserichtung) weglassen.
    Liefert (neue Box, weggelassener Text) oder (box, None)."""
    up = upright % 360
    found, texts = [], []
    for b in page.get_text("dict", clip=box)["blocks"]:
        if b.get("type") != 0:
            continue
        lines = ["".join(sp["text"] for sp in ln["spans"]).strip() for ln in b["lines"]]
        lines = [ln for ln in lines if ln]
        if not lines or not all(FOOTER_RX.match(ln) for ln in lines):
            continue
        r = pymupdf.Rect(b["bbox"])
        gap = {0: box.y1 - r.y1, 270: box.x1 - r.x1, 90: r.x0 - box.x0, 180: r.y0 - box.y0}.get(up, 99)
        if gap <= zone_mm * MM:
            found.append(r)
            texts += lines
    if not found:
        return box, None
    new = content_bbox(page, box, drawings, hs, vs, skip=found)
    gained = {0: box.y1 - new.y1, 270: box.x1 - new.x1, 90: new.x0 - box.x0, 180: new.y0 - box.y0}.get(up, 0)
    if new.is_empty or gained < 2 * MM:
        return box, None
    return new, " · ".join(texts)


def dominant_text_dir(page, reg):
    votes = {}
    for bl in page.get_text("dict", clip=reg)["blocks"]:
        for ln in bl.get("lines", []):
            d = (round(ln["dir"][0]), round(ln["dir"][1]))
            votes[d] = votes.get(d, 0) + sum(len(s["text"]) for s in ln["spans"])
    d = max(votes, key=votes.get) if votes else (1, 0)
    # dir (0,-1): Text laeuft nach oben -> 90 Grad im Uhrzeigersinn drehen = -90
    return {(1, 0): 0, (0, -1): -90, (0, 1): 90, (-1, 0): 180}.get(d, 0)


def grow(r, d_mm):
    d = d_mm * MM
    return pymupdf.Rect(r.x0 - d, r.y0 - d, r.x1 + d, r.y1 + d)


def cluster_content(page, drawings, gap_mm=10):
    """Inhalte nach Abstand gruppieren (fuer Seiten ohne Schnittlinien)."""
    W, H = page.rect.width, page.rect.height
    boxes = [d["rect"] for d in drawings if not is_full_span_line(d["rect"], W, H)
             and not (d.get("fill") == (1.0, 1.0, 1.0) and not d.get("color"))
             and d["rect"].width * d["rect"].height < 0.9 * W * H]
    boxes += [pymupdf.Rect(b[:4]) for b in page.get_text("blocks") if b[4].strip()]
    boxes += [pymupdf.Rect(i["bbox"]) for i in image_infos(page)]
    boxes = [b for b in boxes if not b.is_empty or b.width > 0 or b.height > 0]
    clusters = []
    for b in boxes:
        g = grow(b, gap_mm / 2)
        hit = [c for c in clusters if grow(c, gap_mm / 2).intersects(g)]
        nb = pymupdf.Rect(b)
        for c in hit:
            nb |= c
            clusters.remove(c)
        clusters.append(nb)
    # Nachlaufend verschmelzen, bis stabil
    changed = True
    while changed:
        changed = False
        for i in range(len(clusters)):
            for j in range(i + 1, len(clusters)):
                if grow(clusters[i], gap_mm / 2).intersects(grow(clusters[j], gap_mm / 2)):
                    clusters[i] |= clusters[j]
                    del clusters[j]
                    changed = True
                    break
            if changed:
                break
    return clusters


# --------------------------------------------------------------------------- Rasterbilder

def raster_label(doc, page):
    """Dominantes eingebettetes Bild (z.B. Amazon: 1800x1200 px = 4x6 Zoll @300 dpi)."""
    area = page.rect.width * page.rect.height
    best = None
    for im in image_infos(page):
        r = pymupdf.Rect(im["bbox"])
        if r.width * r.height > 0.12 * area and min(im["width"], im["height"]) >= 500:
            if best is None or r.width * r.height > best[1].width * best[1].height:
                best = (im["xref"], r, im["width"], im["height"])
    if not best:
        return None
    xref, r, iw, ih = best
    ar = max(iw, ih) / min(iw, ih)
    if abs(ar - 1.5) < 0.03:              # 4x6 Zoll Etikett
        dpi = max(iw, ih) / 6.0
    else:                                 # sonst: so gross wie auf der Seite dargestellt (drehungsfest)
        dpi = ((iw * ih) / (mm(r.width) * mm(r.height))) ** 0.5 * 25.4
    crop = image_content_box(doc, xref)   # weissen Rand im Bild abschneiden
    cw, ch = crop[2] - crop[0], crop[3] - crop[1]
    return xref, r, (cw / dpi * 25.4, ch / dpi * 25.4), r.width * r.height / area, crop, dpi


def load_image(doc, xref):
    from PIL import Image
    pix = pymupdf.Pixmap(doc, xref)
    if pix.alpha or pix.n > 3:
        pix = pymupdf.Pixmap(pymupdf.csRGB, pix)
    return Image.open(io.BytesIO(pix.tobytes("png"))).convert("L")


def image_content_box(doc, xref, pad_px=6):
    from PIL import ImageOps
    img = load_image(doc, xref)
    box = ImageOps.invert(img.point(lambda v: 255 if v > 200 else 0)).getbbox() or (0, 0, img.width, img.height)
    return (max(0, box[0] - pad_px), max(0, box[1] - pad_px), min(img.width, box[2] + pad_px),
            min(img.height, box[3] + pad_px))


# --------------------------------------------------------------------------- Hauptfunktion

LABEL_SIZED = (165, 215)  # mm: Seiten bis zu dieser Groesse sind selbst schon ein Etikett


def image_to_pdf(data):
    """Etikett als Bilddatei (PNG/GIF/JPG): eine PDF-Seite in physischer Etikettengroesse bauen."""
    from PIL import Image
    im = Image.open(io.BytesIO(data))
    w, h = im.size
    ar = max(w, h) / min(w, h)
    meta_dpi = (im.info.get("dpi") or (0, 0))[0]
    if abs(ar - 1.5) < 0.03:
        dpi = max(w, h) / 6.0                 # 4x6 Zoll
    elif meta_dpi and meta_dpi >= 150:
        dpi = meta_dpi
    else:
        dpi = 203                             # typische Thermo-Aufloesung
    if im.mode not in ("1", "L", "RGB"):
        bg = Image.new("RGB", im.size, "white")
        bg.paste(im.convert("RGBA"), mask=im.convert("RGBA").split()[3])
        im = bg
    buf = io.BytesIO()
    im.save(buf, "PNG")
    doc = pymupdf.open()
    page = doc.new_page(width=w / dpi * 72, height=h / dpi * 72)
    page.insert_image(page.rect, stream=buf.getvalue())
    return doc


def open_any(path_or_bytes):
    if isinstance(path_or_bytes, (bytes, bytearray)):
        data = bytes(path_or_bytes)
    else:
        with open(path_or_bytes, "rb") as f:
            data = f.read()
    head = data[:1024].lstrip(b"\xef\xbb\xbf")
    if b"%PDF" in head:
        return pymupdf.open(stream=data, filetype="pdf")
    return image_to_pdf(data)




def analyze(path_or_bytes, trim_footer=True):
    """Liefert (doc, [Label, ...]). doc bleibt offen (Rendering braucht es)."""
    doc = open_any(path_or_bytes)
    remove_rotation(doc)
    labels = []
    meta = doc.metadata or {}
    for pno, page in enumerate(doc):
        text = page.get_text()
        kind, title, cat = classify(text, meta)
        labels.extend(analyze_page(doc, page, pno, kind, title, cat, trim_footer))
    return doc, labels


# --------------------------------------------------------------------------- ganzseitige Scans

def _components(bw):
    """Zusammenhaengende Flaechen (Pixelwert 255) -> Liste von (x0, y0, x1, y1)."""
    w, h = bw.size
    px = bw.load()
    seen = bytearray(w * h)
    out = []
    for y in range(h):
        for x in range(w):
            if px[x, y] and not seen[y * w + x]:
                stack = [(x, y)]
                seen[y * w + x] = 1
                x0 = x1 = x
                y0 = y1 = y
                while stack:
                    cx, cy = stack.pop()
                    x0, x1, y0, y1 = min(x0, cx), max(x1, cx), min(y0, cy), max(y1, cy)
                    for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                        if 0 <= nx < w and 0 <= ny < h and px[nx, ny] and not seen[ny * w + nx]:
                            seen[ny * w + nx] = 1
                            stack.append((nx, ny))
                out.append((x0, y0, x1 + 1, y1 + 1))
    return out


def _barcode_rows(img):
    """Anzahl identischer, aufeinanderfolgender Zeilen/Spalten mit vielen Hell-Dunkel-Wechseln
    (= Strichcode-Balken). Text erzeugt fast nie viele identische Zeilen hintereinander."""
    import numpy as np
    a = np.asarray(img.convert("L")) < 128

    def runs(b):
        if b.shape[0] < 2 or b.shape[1] < 2:
            return 0
        trans = np.count_nonzero(b[:, 1:] != b[:, :-1], axis=1)
        same = np.all(b[1:] == b[:-1], axis=1) & (trans[1:] >= 30)
        best = cur = 0
        for v in same:
            cur = cur + 1 if v else 0
            best = max(best, cur)
        return best
    return max(runs(a), runs(a.T))


def _count_codes(img):
    try:
        import zxingcpp
        return len(zxingcpp.read_barcodes(img, try_rotate=True))
    except Exception:
        return 0


def raster_segments(doc, page, xref, img_rect, kind, title, cat, notes):
    from PIL import Image, ImageFilter
    img = load_image(doc, xref)
    px_per_mm = ((img.width * img.height) / (mm(img_rect.width) * mm(img_rect.height))) ** 0.5
    f = 1.5 / px_per_mm                                     # 1,5 px pro mm
    small = img.resize((max(1, round(img.width * f)), max(1, round(img.height * f))), Image.BOX)
    ink = small.point(lambda v: 255 if v < 170 else 0).filter(ImageFilter.MaxFilter(7))   # ~4,7 mm schliessen
    # Teile, die sich ueberlappen oder < 6 mm auseinander liegen, gehoeren zusammen (Etikett-Abschnitte)
    boxes = [b for b in _components(ink) if (b[2] - b[0]) * (b[3] - b[1]) > 20]
    gap = 3    # 2 mm bei 1,5 px/mm (ueberlappende/angrenzende Abschnitte, aber keine Textzeilen-Ketten)
    merged = True
    while merged:
        merged = False
        for i in range(len(boxes)):
            for j in range(i + 1, len(boxes)):
                a, b = boxes[i], boxes[j]
                if a[0] - gap < b[2] and b[0] - gap < a[2] and a[1] - gap < b[3] and b[1] - gap < a[3]:
                    boxes[i] = (min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]))
                    del boxes[j]
                    merged = True
                    break
            if merged:
                break
    labels = []
    for (x0, y0, x1, y1) in boxes:
        wmm, hmm = (x1 - x0) / 1.5, (y1 - y0) / 1.5
        if min(wmm, hmm) < 35 or max(wmm, hmm) < 50:
            continue
        crop = (round(x0 / f), round(y0 / f), round(x1 / f), round(y1 / f))
        bars = _barcode_rows(img.crop(crop))
        if bars < 8:
            continue
        size = ((crop[2] - crop[0]) / px_per_mm, (crop[3] - crop[1]) / px_per_mm)
        lab = Label(page.number, kind, title, cat, img_rect, 0, xref, size, crop, False, bars, list(notes))
        lab.n_codes = _count_codes(img.crop(crop))
        labels.append(lab)
    if len(labels) > 1:
        # Beileger (z.B. Amazon-Ruecksendungsuebersicht mit 1 Code) neben dem eigentlichen Etikett weglassen
        top = max(l.n_codes for l in labels)
        labels = [l for l in labels if l.n_codes >= max(1, top - 1)] or labels
    return labels


def internetmarke_stamps(page, drawings, images):
    """Bereiche einzelner Marken: Inhalts-Cluster, die genau einen DataMatrix-Code enthalten."""
    codes = []
    for im in images:
        r = pymupdf.Rect(im["bbox"])
        if 0.85 < r.width / max(r.height, 0.1) < 1.18 and 7 * MM < r.width < 25 * MM:
            codes.append(r)
    codes += [r for r in barcode_groups(drawings)[1] if 7 * MM < r.width < 25 * MM]
    if not codes:
        return []
    for gap in (4, 2.5, 1.5):
        clusters = cluster_content(page, drawings, gap_mm=gap)
        hits = []
        for c in clusters:
            n = sum(1 for r in codes if c.contains((r.tl + r.br) / 2))
            if n == 1:
                hits.append(c)
            elif n > 1:
                break      # mehrere Marken verschmolzen -> kleinerer Abstand
        else:
            if hits:
                return sorted(hits, key=lambda r: (round(r.y0 / 20), r.x0))
    return []


# --------------------------------------------------------------------------- pro Seite

def analyze_page(doc, page, pno, kind, title, cat, trim=True):
    W, H = page.rect.width, page.rect.height
    drawings = page.get_drawings()
    images = image_infos(page)
    hs, vs = cut_lines(page, drawings)
    notes = []
    no_scale = kind == "internetmarke"

    if not page.get_text().strip() and not drawings and not images:
        return []  # leere Seite

    # 1) Seite ist selbst schon etikettgross -> ganze Seite, Rand wegschneiden
    small = sorted((mm(W), mm(H)))
    if small[0] <= LABEL_SIZED[0] and small[1] <= LABEL_SIZED[1] and small[0] <= 110:
        rl = raster_label(doc, page)
        if rl and rl[3] > 0.8:   # Seite = ein Bild
            xref, r, size, _, crop, _ = rl
            return [Label(pno, kind, title, cat, r, 0, xref, size, crop, no_scale, 100, notes)]
        box = content_bbox(page, page.rect, drawings, [], [])
        up = dominant_text_dir(page, box)
        trimmed = None
        if trim and kind.startswith("dhl"):
            box, trimmed = trim_footer(page, box, up, drawings, [], [])
        box = grow(box, 1.0) & page.rect
        return [Label(pno, kind, title, cat, box, up, no_scale=no_scale, score=100, notes=notes, trimmed=trimmed)]

    # 2) Rasterbild: eingebettetes Etikett (Browser-Ausdruck) oder ganzseitiger Scan
    rl = raster_label(doc, page)
    if rl and rl[3] < 0.8:
        xref, r, size, _, crop, _ = rl
        up = -90 if kind == "amazon_retoure" else 0   # Amazon-Bild ist quer, Text laeuft nach oben
        return [Label(pno, kind, title, cat, r, up, xref, size, crop, False, 90, notes)]
    if rl and rl[3] >= 0.8 and len(page.get_text().strip()) < 20:
        segs = raster_segments(doc, page, rl[0], rl[1], kind, title, cat, notes)
        if segs:
            if len(segs) > 1:
                for s in segs:
                    s.notes.append(note("warn", "{n} Etiketten auf dieser Seite", n=len(segs)))
            return segs
        notes.append(note("warn", "Seite ist ein Bild ohne erkennbares Etikett – ganze Seite"))

    # 3) Internetmarke auf grossem Bogen: jede Marke an ihrem DataMatrix-Code erkennen
    if kind == "internetmarke":
        stamps = internetmarke_stamps(page, drawings, images)
        if stamps:
            out = []
            for i, r in enumerate(stamps):
                box = grow(r, 1.0) & page.rect
                lab = Label(pno, kind, title, cat, box, dominant_text_dir(page, box), no_scale=True, score=50,
                            notes=list(notes))
                if len(stamps) > 1 and i == 0:
                    lab.notes.append(note("warn", "Markenbogen: {n} Marken", n=len(stamps)))
                out.append(lab)
            return out

    # 4) Vektor: Bereiche durch Schnittlinien, sonst Inhalts-Cluster
    regions = []
    ys = [0] + hs + [H]
    xs = [0] + vs + [W]
    for i in range(len(ys) - 1):
        for j in range(len(xs) - 1):
            r = pymupdf.Rect(xs[j], ys[i], xs[j + 1], ys[i + 1])
            if r.width > 30 * MM and r.height > 20 * MM:
                regions.append(r)
    candidates = []
    for reg in regions:
        box = content_bbox(page, reg, drawings, hs, vs)
        if not box.is_empty:
            candidates.append(box)
    if len(regions) <= 1:
        candidates = cluster_content(page, drawings) or candidates
    if not candidates:
        return []
    scored = sorted(((score_rect(page, grow(c, 0.5) & page.rect, drawings, images), c) for c in candidates),
                    key=lambda t: t[0], reverse=True)
    sc, box = scored[0]
    if len(scored) > 1 and scored[1][0] >= sc - 3:
        notes.append(note("warn", "Etikett nicht eindeutig – bitte Vorschau prüfen"))
    up = dominant_text_dir(page, box)
    trimmed = None
    if trim and kind.startswith("dhl"):
        box, trimmed = trim_footer(page, box, up, drawings, hs, vs)
    box = grow(box, 1.0) & page.rect
    return [Label(pno, kind, title, cat, box, up, no_scale=no_scale, score=sc, notes=notes, trimmed=trimmed)]
