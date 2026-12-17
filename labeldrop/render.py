"""Rendert ein erkanntes Label pixelgenau (1 Bit, Drucker-dpi) auf die Etikettenrolle."""
from dataclasses import dataclass, field

import pymupdf
from PIL import Image

from .detect import Label
from .i18n import note, percent

pymupdf.TOOLS.set_aa_level(0)        # keine Kantenglaettung: scharfe Balken, 1-Bit-tauglich
HI = 4                               # Faktor der Messaufloesung fuer den Barcode-Neuaufbau


@dataclass
class Plan:
    media: object          # config.Media
    rotate: int            # Gesamtdrehung (Grad, gegen Uhrzeigersinn) relativ zur Seite
    scale: float
    fits: bool             # passt bei 100 %
    warnings: list = field(default_factory=list)


def _fit(w, h, mw, mh):
    return min(mw / w, mh / h)


def plan(label: Label, media_list, forced_media=None, max_upscale=1.0, stamp_scale=1.0):
    """Rolle, Drehung und Massstab waehlen. Paketetiketten bekannter Versanddienste duerfen bis
    max_upscale vergroessert werden (fuellt das Etikett), Unbekanntes nie. Briefmarken: Originalgroesse
    (AGB der Post), nur auf ausdruecklichen Wunsch bis stamp_scale vergroessert – nie verkleinert."""
    w, h = label.size_mm
    up = label.upright % 360
    if up in (90, 270):
        w, h = h, w                          # Masse in Leserichtung
    options = []
    cands = [m for m in media_list if forced_media is None or m.id == forced_media]
    for m in cands:
        for extra in (0, -90):               # in Leserichtung oder um 90 Grad gedreht
            ww, hh = (w, h) if extra == 0 else (h, w)
            s = _fit(ww, hh, *m.printable)
            options.append((m, (up + extra) % 360, s))

    def rank(o):
        m, rot, s = o
        fits = s >= 0.995
        pref = 0 if m.id == label.category else 1
        # 1. passt bei 100 %  2. passende Kategorie  3. kleinste Rolle  4. Leserichtung
        return (not fits, pref, m.area if fits else -s, rot != up % 360)

    options.sort(key=rank)
    m, rot, s = options[0]
    fits = s >= 0.995
    grow_ok = (not label.no_scale and label.category == "paket" and label.kind != "unbekannt"
               and max_upscale > 1.0)
    if label.no_scale:
        scale = max(1.0, min(s, stamp_scale))          # passt sie nicht 1:1, bleibt sie trotzdem 1:1
    else:
        scale = min(s, max_upscale if grow_ok else 1.0)
    p = Plan(m, rot, scale, fits)
    if p.scale > 1.005:
        p.warnings.append(note("info", "Briefmarke auf {pct} vergrößert – die Post verlangt Originalgröße "
                                       "(Einstellungen → Größe)", pct=percent(p.scale)) if label.no_scale else
                          note("info", "Etikett auf {pct} vergrößert (füllt die Rolle)", pct=percent(p.scale)))
    if not fits:
        if label.no_scale:
            p.warnings.append(note("warn", "Briefmarke passt nicht 1:1 auf die Rolle – wird NICHT verkleinert gedruckt"))
        else:
            p.warnings.append(note("info", "Etikett wird auf {pct} verkleinert", pct=percent(p.scale)))
    return p


def label_image(doc, label: Label, p: Plan, dpi, aa=False):
    """Graustufenbild nur des Etiketts (gedreht, skaliert) bei dpi."""
    s = max(1.0, p.scale) if label.no_scale else p.scale       # Marken nie verkleinert
    if label.image_xref:
        from .detect import load_image
        img = load_image(doc, label.image_xref)
        if label.image_crop:
            img = img.crop(label.image_crop)
        img = img.rotate(p.rotate, expand=True)
        wmm, hmm = label.image_size_mm
        if p.rotate % 180:
            wmm, hmm = hmm, wmm
        tw, th = round(wmm * s / 25.4 * dpi), round(hmm * s / 25.4 * dpi)
        # Flaechenmittel beim Verkleinern (kantentreu), Lanczos beim Vergroessern
        return img.resize((tw, th), Image.BOX if tw <= img.width else Image.LANCZOS)
    zoom = s * dpi / 72
    mat = pymupdf.Matrix(zoom, zoom).prerotate(-p.rotate)   # prerotate dreht im Uhrzeigersinn
    if aa:
        pymupdf.TOOLS.set_aa_level(8)
    try:
        pix = doc[label.page].get_pixmap(matrix=mat, clip=label.rect, colorspace=pymupdf.csGRAY, alpha=False)
    finally:
        pymupdf.TOOLS.set_aa_level(0)
    return Image.frombytes("L", (pix.width, pix.height), pix.samples)


def render(doc, label: Label, p: Plan, dpi=203, threshold=150, rebuild_barcodes=True):
    """Liefert (PIL-Bild Modus '1' in Rollengroesse, [Meldungen])."""
    MW = round(p.media.w_mm / 25.4 * dpi)
    MH = round(p.media.h_mm / 25.4 * dpi)
    img = label_image(doc, label, p, dpi)
    thr = 128 if label.image_xref else threshold
    img = img.point(lambda v: 255 if v > thr else 0, "1")
    canvas = Image.new("1", (MW, MH), 1)
    x, y = (MW - img.width) // 2, (MH - img.height) // 2
    canvas.paste(img, (x, y))
    notes = []
    if rebuild_barcodes and not label.no_scale:
        from . import barcodes
        hi = label_image(doc, label, p, dpi * HI, aa=True)
        # vergroesserte Codes duerfen hoechstens 1,5 mm ueber das Etikett hinaus, nie in den unbedruckbaren Rand.
        # Passt ein Code so in keiner ganzen Punktbreite, darf er weiter in den freien Rand der Rolle.
        mx, my = p.media.margin_x_mm / 25.4 * dpi, p.media.margin_y_mm / 25.4 * dpi
        m = 1.5 / 25.4 * dpi
        limit = (max(x - m, mx), max(y - m, my), min(x + img.width + m, MW - mx), min(y + img.height + m, MH - my))
        printable = (mx, my, MW - mx, MH - my)
        canvas, notes = barcodes.rebuild(canvas, hi, HI, (x, y), label_scale=p.scale, limit=limit,
                                         wide_limit=printable)
    return canvas, notes


def preview(img, media=None, scale=1.0):
    """RGB-Vorschau mit grauem Rand und roter Etikettenkante."""
    from PIL import ImageDraw
    pad = 16
    out = Image.new("RGB", (img.width + 2 * pad, img.height + 2 * pad), (205, 205, 205))
    out.paste(img.convert("RGB"), (pad, pad))
    ImageDraw.Draw(out).rectangle([pad - 1, pad - 1, pad + img.width, pad + img.height], outline=(220, 0, 0))
    if scale != 1.0:
        out = out.resize((round(out.width * scale), round(out.height * scale)), Image.LANCZOS)
    return out
