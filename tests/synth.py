"""Synthetische Versandetiketten für die Tests – alle Namen, Adressen und Nummern sind erfunden.

Die Tests mit echten Etiketten (testlabels/, nicht im Repository) laufen nur lokal. Damit die wichtigsten
Prüfungen auch auf dem CI-Runner laufen, baut dieses Modul PDF-Dateien, die echten Etiketten im Aufbau gleichen:
Strichcodes und Matrixcodes als Vektorgrafik (wie in den PDFs der Versanddienste), Adressfelder mit
Musteradressen, eine A4-Seite mit Etikett und Hinweistext, ein Bogen mit zwei Briefmarken usw.

  python tests/synth.py <Ordner>     # alle Muster in einen Ordner schreiben (zum Anschauen)
"""
import os
import sys

import numpy as np
import pymupdf
import zxingcpp

MM = 72 / 25.4
A4 = (210 * MM, 297 * MM)
F = zxingcpp.BarcodeFormat

ABSENDER = ["Erika Mustermann", "Musterweg 2", "12345 Musterstadt"]
EMPFAENGER = ["Max Mustermann", "Beispielstraße 10", "54321 Beispielstadt"]


def dhl_number(base):
    """DHL Ident-/Leitcode: Ziffern + Prüfziffer (Gewichte 4/9 von links)."""
    s = sum(int(d) * (4 if i % 2 == 0 else 9) for i, d in enumerate(base))
    return base + str((10 - s % 10) % 10)


def _modules(text, fmt, options=""):
    bc = zxingcpp.create_barcode(text, fmt, options=options) if options else zxingcpp.create_barcode(text, fmt)
    return np.array(bc.to_image(scale=1, add_quiet_zones=False)) < 128


def _runs(row):
    """Dunkle Abschnitte einer Modulzeile: [(Anfang, Ende), ...]."""
    out, i = [], 0
    while i < len(row):
        if row[i]:
            j = i
            while j < len(row) and row[j]:
                j += 1
            out.append((i, j))
            i = j
        else:
            i += 1
    return out


def linear(page, x_mm, y_mm, text, fmt=F.Code128, module_mm=0.375, height_mm=16):
    """Linearer Strichcode: ein Pfad mit einem Rechteck je Strich."""
    row = _modules(text, fmt)[0]
    m, x, y = module_mm * MM, x_mm * MM, y_mm * MM
    shape = page.new_shape()
    for a, b in _runs(row):
        shape.draw_rect(pymupdf.Rect(x + a * m, y, x + b * m, y + height_mm * MM))
    shape.finish(fill=(0, 0, 0), color=None, width=0)
    shape.commit()
    return len(row) * module_mm


def matrix(page, x_mm, y_mm, text, fmt=F.DataMatrix, module_mm=0.42):
    """2D-Code (DataMatrix quadratisch, QR): Rechtecke je Modul-Lauf und Zeile."""
    mods = _modules(text, fmt, "forceSquare" if fmt == F.DataMatrix else "")
    m, x, y = module_mm * MM, x_mm * MM, y_mm * MM
    shape = page.new_shape()
    for r, row in enumerate(mods):
        for a, b in _runs(row):
            shape.draw_rect(pymupdf.Rect(x + a * m, y + r * m, x + b * m, y + (r + 1) * m))
    shape.finish(fill=(0, 0, 0), color=None, width=0)
    shape.commit()
    return mods.shape[1] * module_mm


def text(page, x_mm, y_mm, lines, size=10, bold=False):
    font = "hebo" if bold else "helv"
    for i, ln in enumerate(lines if isinstance(lines, (list, tuple)) else [lines]):
        page.insert_text((x_mm * MM, y_mm * MM + i * size * 1.25), ln, fontsize=size, fontname=font)


def frame(page, x_mm, y_mm, w_mm, h_mm):
    page.draw_rect(pymupdf.Rect(x_mm * MM, y_mm * MM, (x_mm + w_mm) * MM, (y_mm + h_mm) * MM), color=(0, 0, 0),
                   width=0.8)


def _dhl(page, x, y, title, ident, leit, footer=None):
    """DHL-artiges Etikett 103 x 150 mm mit Leitcode, Identcode und Matrixcode, links oben bei (x, y) mm."""
    frame(page, x, y, 103, 150)
    text(page, x + 5, y + 13, "DHL", size=26, bold=True)
    text(page, x + 34, y + 12, title, size=14, bold=True)
    text(page, x + 5, y + 22, "Von: " + ", ".join(ABSENDER), size=8)
    text(page, x + 5, y + 34, "An:", size=9, bold=True)
    text(page, x + 12, y + 40, EMPFAENGER, size=12)
    matrix(page, x + 72, y + 28, f"DHL1001#{ident}#DE#{EMPFAENGER[2][:5]}#0001")
    text(page, x + 5, y + 70, f"Leitcode {leit[:5]}.{leit[5:8]}.{leit[8:11]}.{leit[11:]}", size=9)
    linear(page, x + 5, y + 73, leit, F.ITF)
    text(page, x + 5, y + 100, f"Sendungsnummer {ident[:4]} {ident[4:8]} {ident[8:]}", size=9)
    linear(page, x + 5, y + 103, ident, F.ITF)
    if footer:      # Herkunftsvermerk knapp unter dem Rahmen (wie bei DHL)
        text(page, x + 1, y + 154, footer, size=6)


def dhl_paket(path, ident_base="34031234567", leit_base="5432101000123"):
    """A4-Seite: DHL-Paketetikett oben links, darunter Hinweistext (wie aus dem Online-Portal)."""
    doc = pymupdf.open()
    page = doc.new_page(width=A4[0], height=A4[1])
    _dhl(page, 10, 10, "PAKET", dhl_number(ident_base), dhl_number(leit_base))
    text(page, 12, 190, ["Hinweis: Drucken Sie dieses Etikett aus und kleben Sie es gut sichtbar auf die größte Seite "
                         "des Pakets.", "Bitte falten Sie das Etikett nicht und decken Sie die Strichcodes nicht ab. "
                         "Dieser Abschnitt ist für Ihre Unterlagen."], size=9)
    doc.save(path)
    return path


def dhl_retoure(path, ident_base="34039876543", leit_base="5432101000999"):
    """A4-Seite: DHL-Retourenschein mit Herkunftsvermerk unten im Rahmen (wird beim Druck weggelassen)."""
    doc = pymupdf.open()
    page = doc.new_page(width=A4[0], height=A4[1])
    _dhl(page, 10, 10, "Retoure", dhl_number(ident_base), dhl_number(leit_base), footer="Retoure@GKP")
    text(page, 12, 190,["Hinweis: Bitte geben Sie das Paket in einer Filiale oder Packstation ab.",
                         "Sendungsinformation: Diese Quittung ist für Ihre Unterlagen."], size=9)
    doc.save(path)
    return path


def briefmarken(path, n=2):
    """A4-Bogen mit n Internetmarken (je Matrixcode + Text), 30 mm untereinander."""
    doc = pymupdf.open()
    page = doc.new_page(width=A4[0], height=A4[1])
    for i in range(n):
        y = 20 + 30 * i
        matrix(page, 20, y, f"SYN{i:02d}" + "4F2A9B3E00012375C1D2E3F4A5B6C7D8E9F0A1B2C3D4")
        text(page, 33, y + 3, ["Deutsche Post", f"1C 4F2A 9B3E 0{i} 0123 7D5C", "IM 07.04.26  0,95 EUR"], size=7)
    doc.save(path)
    return path


def ups(path, tracking="1Z999AA10123456784"):
    """Etikettgroße Seite (4 x 6 Zoll) wie ein UPS-Etikett aus dem Versandportal."""
    doc = pymupdf.open()
    page = doc.new_page(width=101.6 * MM, height=152.4 * MM)
    text(page, 5, 10, "UPS", size=22, bold=True)
    text(page, 5, 18, ["SHIP FROM:"] + ABSENDER, size=8)
    text(page, 5, 45, ["SHIP TO:"] + EMPFAENGER, size=11)
    text(page, 5, 85, f"TRACKING #: {tracking[:2]} {tracking[2:5]} {tracking[5:8]} {tracking[8:10]} "
                      f"{tracking[10:14]} {tracking[14:]}", size=9)
    linear(page, 8, 90, tracking, F.Code128, module_mm=0.33, height_mm=22)
    doc.save(path)
    return path


def ohne_dienst(path, with_qr=True, ref="SYN-4711-0001"):
    """Etikettgroßes Formular ohne erkennbaren Versanddienst, Codes ohne Sendungsnummer.
    with_qr=False: derselbe Schein ohne QR-Code (wie über den virtuellen Drucker, bei dem ein Code fehlt)."""
    doc = pymupdf.open()
    page = doc.new_page(width=100 * MM, height=150 * MM)
    text(page, 6, 12, "Versandschein", size=16, bold=True)
    text(page, 6, 22, ["Absender:"] + ABSENDER, size=8)
    text(page, 6, 48, ["Empfänger:"] + EMPFAENGER, size=11)
    text(page, 6, 80, f"Referenz {ref}", size=8)
    linear(page, 6, 83, ref, F.Code128, height_mm=14)
    text(page, 6, 104, "Route 54321-B", size=8)
    linear(page, 6, 107, "ROUTE54321B", F.Code128, height_mm=14)
    if with_qr:
        matrix(page, 70, 12, f"https://example.org/s/{ref}", F.QRCode, module_mm=0.6)
    doc.save(path)
    return path


def retoure_quer(path, ident_base="34035555555", leit_base="5432101000777", ref="(Y)Recycling Musterteil 10203040"):
    """A4-Seite mit quer liegendem DHL-Retourenschein ohne Rahmen (180 x 101 mm, Inhalt um 90° gedreht), wie aus
    dem Rücksendeportal eines Händlers. Die Kundenreferenz steht als langer, flacher Code 128 fast über die ganze
    Breite: Auf der Paketrolle (gut 80 %) bekommt sie in ganzen Druckpunkten nur Platz, wenn sie über den
    Etikettenrand hinaus in den freien Rand der Rolle darf."""
    ident, leit = dhl_number(ident_base), dhl_number(leit_base)
    doc = pymupdf.open()
    page = doc.new_page(width=A4[0], height=A4[1])
    X0, Y0, W = 15, 20, 101          # Etikett hochkant (u nach rechts, v nach unten), auf der Seite um 90° gedreht

    def box(u0, v0, u1, v1):         # Rechteck in Etikett-mm -> Seite; Striche bleiben achsparallele Rechtecke
        return pymupdf.Rect((X0 + v0) * MM, (Y0 + W - u1) * MM, (X0 + v1) * MM, (Y0 + W - u0) * MM)

    def write(u, v, lines, size, bold=False):
        for i, ln in enumerate(lines if isinstance(lines, list) else [lines]):
            vv = v + i * size * 1.25 / MM
            page.insert_text(((X0 + vv) * MM, (Y0 + W - u) * MM), ln, fontsize=size,
                             fontname="hebo" if bold else "helv", rotate=90)

    def code(u, v, mods, m):
        shape = page.new_shape()
        for r, row in enumerate(mods):
            for a, b in _runs(row):
                shape.draw_rect(box(u + a * m, v + r * m, u + b * m, v + (r + 1) * m))
        shape.finish(fill=(0, 0, 0), color=None, width=0)
        shape.commit()

    def bars(u, v, value, fmt, m, h):
        shape = page.new_shape()
        for a, b in _runs(_modules(value, fmt)[0]):
            shape.draw_rect(box(u + a * m, v, u + b * m, v + h))
        shape.finish(fill=(0, 0, 0), color=None, width=0)
        shape.commit()

    def rule(v):
        page.draw_rect(box(4, v, 97, v + 0.2), color=None, fill=(0, 0, 0), width=0)

    dm = f"DHL1001#{ident}#DE#{EMPFAENGER[2][:5]}#0001"
    write(4, 10, "DHL Retoure", 16, bold=True)
    write(4, 18, ["Von: " + ABSENDER[0]] + ABSENDER[1:], 9)
    code(78, 12, _modules(dm, F.DataMatrix, "forceSquare"), 0.4)
    write(4, 36, "An:", 9, bold=True)
    write(12, 36, EMPFAENGER, 12)
    rule(54)
    write(8, 61, "Kundenreferenz: " + ref, 7)
    rule(65)
    code(8, 69, _modules(dm, F.DataMatrix, "forceSquare"), 0.4)
    rule(85)
    n = _modules(ref, F.Code128).shape[1]
    bars((W - 86) / 2, 89, ref, F.Code128, 86 / n, 11)
    write(8, 104, "Kundenreferenz: " + ref, 7)
    rule(108)
    bars(8, 112, leit, F.ITF, 0.5, 25)
    write(8, 141, f"Leitcode {leit[:5]}.{leit[5:8]}.{leit[8:11]}.{leit[11:]}", 8)
    bars(8, 146, ident, F.ITF, 0.5, 26)
    write(8, 177, f"Sendungsnummer {ident[:4]} {ident[4:8]} {ident[8:]}", 8)
    text(page, 15, 140, "Hinweis: Bitte geben Sie das Paket in einer Filiale oder Packstation ab.", size=9)
    doc.save(path)
    return path


ALLE = {"dhl_paket.pdf": dhl_paket, "dhl_retoure.pdf": dhl_retoure, "briefmarken_bogen.pdf": briefmarken,
        "ups_4x6.pdf": ups, "versandschein.pdf": ohne_dienst, "retoure_quer.pdf": retoure_quer}


def write_all(folder):
    os.makedirs(folder, exist_ok=True)
    return {name: fn(os.path.join(folder, name)) for name, fn in ALLE.items()}


if __name__ == "__main__":
    for p in write_all(sys.argv[1] if len(sys.argv) > 1 else "synth_etiketten").values():
        print(p)
