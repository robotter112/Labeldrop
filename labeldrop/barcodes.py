"""Barcode-Neuaufbau fuer den Thermodruck.

Beim Verkleinern oder Umrechnen (z.B. 300 -> 203 dpi) landen Strichkanten zwischen den Druckpunkten;
schmale und breite Striche werden dann ungleichmaessig (2 oder 3 Punkte, 4 oder 5 ...). Fuer Scanner ist
das Gift. Hier wird jeder lineare Strichcode im hochaufgeloesten Bild vermessen und im Druckbild mit
ganzzahligen Punktbreiten neu gezeichnet: gleiche Strichfolge, gleicher Inhalt, gleiche Position.
Ob das Ergebnis identisch lesbar ist, prueft anschliessend verify.check().
"""
import math

import numpy as np

try:
    import zxingcpp
except ImportError:
    zxingcpp = None

TWO_WIDTH = {"ITF", "ITF14", "Code39", "Code39Ext", "Code39Std", "Codabar", "Code32", "PZN"}
MODULE = {"Code128", "Code 128", "EAN13", "EAN-13", "EAN8", "EAN-8", "UPCA", "UPC-A", "UPCE", "UPC-E", "Code93",
          "Code 93"}


def _fmt(b):
    return str(b.format).split(".")[-1]


def _runs(row):
    """bool-Zeile -> (start, [Laengen]) ab erstem bis letztem dunklen Pixel; abwechselnd Strich/Luecke."""
    idx = np.flatnonzero(row)
    if len(idx) < 4:
        return None, []
    a, b = idx[0], idx[-1] + 1
    seg = row[a:b]
    change = np.flatnonzero(np.diff(seg.astype(np.int8))) + 1
    edges = np.concatenate(([0], change, [len(seg)]))
    return a, list(np.diff(edges))


def _two_width(widths):
    w = np.array(widths, float)
    s = np.sort(w)
    gaps = np.diff(s)
    i = int(np.argmax(gaps))
    thr = (s[i] + s[i + 1]) / 2
    narrow = w[w < thr].mean()
    wide = w[w >= thr].mean() if (w >= thr).any() else narrow * 2.5
    return [1 if x >= thr else 0 for x in w], narrow, wide / narrow


def _modules(widths, fmt):
    w = np.array(widths, float)
    total = None
    if fmt in ("Code128", "Code 128") and (len(w) - 7) % 6 == 0:
        total = 11 * ((len(w) - 7) // 6) + 13
    elif fmt in ("EAN13", "EAN-13", "UPCA", "UPC-A") and len(w) == 59:
        total = 95
    elif fmt in ("EAN8", "EAN-8") and len(w) == 43:
        total = 67
    u = w.sum() / total if total else np.median(np.sort(w)[: max(3, len(w) // 4)])
    for _ in range(4):
        counts = np.clip(np.rint(w / u), 1, 4)
        u = w.sum() / counts.sum()
    counts = np.clip(np.rint(w / u), 1, 4).astype(int)
    if total and counts.sum() != total:       # Rundungsfehler: Elemente mit groesstem Fehler korrigieren
        err = w / u - counts
        for _ in range(abs(int(total - counts.sum()))):
            if counts.sum() < total:
                j = int(np.argmax(np.where(counts < 4, err, -9)))
                counts[j] += 1
            else:
                j = int(np.argmin(np.where(counts > 1, err, 9)))
                counts[j] -= 1
            err = w / u - counts
    return list(counts), u


def _pattern(widths, fmt, scale_to_out, label_scale=1.0):
    """Liefert Liste von Kandidaten [(Breiten in Druckpunkten, Beschreibung)], bester zuerst."""
    cands = []
    if fmt in TWO_WIDTH:
        cls, narrow, ratio = _two_width(widths)
        for n in _sizes(narrow * scale_to_out, label_scale):
            wide = min(max(round(ratio * n), math.ceil(2.25 * n)), 3 * n)
            cands.append(([wide if c else n for c in cls], f"schmal {n}/breit {wide} Punkte"))
    elif fmt in MODULE:
        counts, u = _modules(widths, fmt)
        for n in _sizes(u * scale_to_out, label_scale):
            cands.append(([c * n for c in counts], f"Modul {n} Punkte"))
    return cands


def _sizes(x_out, label_scale):
    """Moegliche Punktbreiten, groesste zuerst: bei verkleinerten Etiketten bis hoechstens zur
    Originalbreite (wenn der Platz reicht), sonst die naechstliegende."""
    lo = max(2, math.floor(x_out))
    if label_scale < 0.999:
        hi = max(lo, round(x_out / label_scale))
    else:
        hi = max(2, round(x_out))
    return list(range(hi, lo - 1, -1))


def rebuild(out_img, hi_img, k, offset, label_scale=1.0, limit=None, wide_limit=None):
    """out_img: PIL '1' Druckbild (wird nicht veraendert), hi_img: PIL 'L' Etikett in k-facher Aufloesung,
    offset: (x, y) Position des Etiketts im Druckbild, label_scale: Massstab des Etiketts,
    limit: (x0, y0, x1, y1) Bereich, in dem ein vergroesserter Code liegen darf,
    wide_limit: groesserer Bereich fuer Codes, die in limit in keiner Punktbreite Platz haben.
    Liefert (neues PIL-Bild, [Meldungen])."""
    if zxingcpp is None:
        return out_img, []
    hi = np.asarray(hi_img.convert("L")) < 128
    out = ~np.asarray(out_img.convert("L")).astype(bool)          # True = schwarz
    out = out.copy()
    notes = []
    linear = zxingcpp.BarcodeFormat.ITF | zxingcpp.BarcodeFormat.Code128 | zxingcpp.BarcodeFormat.Code39 | \
        zxingcpp.BarcodeFormat.Codabar | zxingcpp.BarcodeFormat.EAN13 | zxingcpp.BarcodeFormat.EAN8 | \
        zxingcpp.BarcodeFormat.UPCA | zxingcpp.BarcodeFormat.Code93
    try:
        found = zxingcpp.read_barcodes(hi_img, formats=linear, try_rotate=True)
    except TypeError:
        found = [b for b in zxingcpp.read_barcodes(hi_img, try_rotate=True) if _fmt(b) in TWO_WIDTH | MODULE]
    for b in found:
        fmt = _fmt(b)
        p = b.position
        xs = [p.top_left.x, p.top_right.x, p.bottom_right.x, p.bottom_left.x]
        ys = [p.top_left.y, p.top_right.y, p.bottom_right.y, p.bottom_left.y]
        horizontal = (max(xs) - min(xs)) >= (max(ys) - min(ys))
        # Arbeitsansicht: Strichcode verlaeuft immer entlang der x-Achse
        H = hi if horizontal else hi.T
        O = out if horizontal else out.T
        a0, a1 = (min(xs), max(xs)) if horizontal else (min(ys), max(ys))
        c = int(round(((min(ys) + max(ys)) / 2) if horizontal else ((min(xs) + max(xs)) / 2)))
        if not (0 <= c < H.shape[0]):
            continue
        m = 2 * k
        lo, hi_a = max(0, int(a0) - m), min(H.shape[1], int(a1) + m + 1)
        start, widths = _runs(H[c, lo:hi_a])
        if start is None or len(widths) < 10 or len(widths) % 2 == 0:
            notes.append(f"{fmt} {b.text[:14]}: nicht vermessbar, unveraendert")
            continue
        start += lo
        length = sum(widths)
        # Strichhoehe: solange die Zeilen dasselbe Muster zeigen
        cols = np.zeros(length, bool)
        pos = 0
        for i, w in enumerate(widths):
            if i % 2 == 0:
                cols[pos:pos + w] = True
            pos += w
        bar_cols, space_cols = np.flatnonzero(cols) + start, np.flatnonzero(~cols) + start

        def same(r):
            return H[r, bar_cols].mean() > 0.85 and (len(space_cols) == 0 or H[r, space_cols].mean() < 0.15)
        top = c
        while top - 1 >= 0 and same(top - 1):
            top -= 1
        bot = c
        while bot + 1 < H.shape[0] and same(bot + 1):
            bot += 1
        # in Druckpunkte umrechnen
        ox, oy = offset if horizontal else (offset[1], offset[0])
        s0 = ox + start / k
        s1 = ox + (start + length) / k
        t0 = int(round(oy + top / k))
        t1 = int(round(oy + (bot + 1) / k))
        if t1 - t0 < 3:
            continue
        center = (s0 + s1) / 2
        # tatsaechliche Ausdehnung der alten Striche im Druckbild (Rundung beim Rendern)
        base = max(0, int(s0) - 4)
        row = O[(t0 + t1) // 2, base:min(O.shape[1], int(s1) + 5)]
        dark = np.flatnonzero(row)
        if len(dark) == 0:
            continue
        old0, old1 = base + int(dark[0]), base + int(dark[-1]) + 1
        # ebenso die tatsaechliche Hoehe: Durch Rundung stehen die alten Striche oben oder unten oft eine Zeile
        # ueber t0/t1 hinaus. Die Zeile gehoert dazu, sonst bliebe sie als gestrichelte Linie in der Ruhezone stehen.
        mid = O[(t0 + t1) // 2, old0:old1]

        def old_row(r):
            if not 0 <= r < O.shape[0]:
                return False
            rr = O[r, old0:old1]
            return rr.sum() >= 0.3 * mid.sum() and not (rr & ~mid).any()   # nur Teile der alten Striche

        for _ in range(2):
            if old_row(t0 - 1):
                t0 -= 1
            if old_row(t1):
                t1 += 1
        done = False
        areas = [(limit, "")]
        if wide_limit is not None:
            areas.append((wide_limit, ", ueber den Etikettenrand hinaus"))
        for area, where in areas:
            if area is not None:
                lim0, lim1 = (area[0], area[2]) if horizontal else (area[1], area[3])
            else:
                lim0, lim1 = 0, O.shape[1]
            for widths_out, desc in _pattern(widths, fmt, 1.0 / k, label_scale):
                total = sum(widths_out)
                x0 = int(round(center - total / 2))
                if t0 < 0 or t1 > O.shape[0]:
                    continue
                if x0 < old0 or x0 + total > old1:
                    # groesser als bisher: muss im erlaubten Bereich liegen (notfalls etwas verschieben) und
                    # rundherum eine weisse Ruhezone von 10 Modulen haben (ausser dort, wo die alten Striche waren)
                    if total > lim1 - lim0:
                        continue
                    x0 = int(min(max(x0, lim0), lim1 - total))
                    q = 10 * min(widths_out)
                    need0, need1 = max(0, min(x0, old0) - q), min(O.shape[1], max(x0 + total, old1) + q)
                    band = O[t0:t1, need0:need1].copy()
                    band[:, old0 - need0:old1 - need0] = False
                    if band.any():
                        continue
                O[t0:t1, old0:old1] = False
                x = x0
                for i, w in enumerate(widths_out):
                    if i % 2 == 0:
                        O[t0:t1, x:x + w] = True
                    x += w
                notes.append(f"{fmt} {b.text[:14]}: neu aufgebaut ({desc}, {total / (s1 - s0):.0%} der Laenge{where})")
                done = True
                break
            if done:
                break
        if not done:
            notes.append(f"{fmt} {b.text[:14]}: kein Platz fuer Neuaufbau, unveraendert")
    from PIL import Image
    img = Image.fromarray(np.where(out, 0, 255).astype(np.uint8), "L").convert("1")
    img.info.update(out_img.info)
    return img, notes
