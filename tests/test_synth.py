"""Prüfungen mit synthetischen Etiketten (tests/synth.py): laufen überall, auch auf dem CI-Runner ohne testlabels/.
Erkennung, Zuschnitt, Rolle, Maßstab, Lesbarkeit der Codes im Druckbild, Strichcode-Neuaufbau ohne Reste und der
Ablauf in service.py (Liste, Druck mit Rollenwechsel, Archiv, Nachdruck, Doppeldruck-Schutz). Es wird nichts gedruckt.
  .venv\\Scripts\\python.exe tests\\test_synth.py
"""
import os
import shutil
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
tmp = tempfile.mkdtemp(prefix="labeldrop_synth_")
os.environ["APPDATA"] = tmp            # eigene Test-Konfiguration, echtes Profil bleibt unberührt
os.environ["LOCALAPPDATA"] = tmp

import numpy as np  # noqa: E402
import pymupdf  # noqa: E402
import synth  # noqa: E402

from labeldrop import config, pipeline, service  # noqa: E402

work = os.path.join(tmp, "etiketten")
F = synth.write_all(work)
IDENT = synth.dhl_number("34031234567")
LEIT = synth.dhl_number("5432101000123")


def rest_rows(img):
    """Zeilen direkt über/unter einem Strichcode, in denen noch Teile der alten Striche stehen (gestrichelte Linie
    nach dem Neuaufbau). Strichcode = mindestens 40 gleiche Zeilen mit vielen Hell-Dunkel-Wechseln."""
    a = np.asarray(img.convert("L")) < 128
    bad = []
    for m in (a, a.T):                       # waagrechte und senkrechte Codes
        trans = (m[:, 1:] != m[:, :-1]).sum(1)
        y = 0
        while y < len(m):
            if trans[y] < 30:
                y += 1
                continue
            y1 = y
            while y1 + 1 < len(m) and (m[y1 + 1] == m[y]).all():
                y1 += 1
            if y1 - y >= 40:
                above, below = m[max(0, y - 12)], m[min(len(m) - 1, y1 + 12)]
                xs = np.flatnonzero(m[y] & ~above)      # Striche ohne Rahmenlinien
                x0, x1 = max(0, int(xs[0]) - 30), int(xs[-1]) + 31
                for r, ref in ((y - 1, above), (y1 + 1, below)):
                    if 0 <= r < len(m) and (m[r, x0:x1] & ~ref[x0:x1]).any():
                        bad.append(r)
            y = y1 + 1
    return bad


# 1. Erkennung, Zuschnitt und Druckbild
cfg = config.load()
EXPECT = {
    "dhl_paket.pdf": [("dhl_paket", "DHL Paket", "paket")],
    "dhl_retoure.pdf": [("dhl_retoure", "DHL Retoure", "paket")],
    "briefmarken_bogen.pdf": [("internetmarke", "Internetmarke", "brief")] * 2,
    "ups_4x6.pdf": [("ups", "UPS", "paket")],
    "versandschein.pdf": [("unbekannt", "Unbekanntes Etikett", "paket")],
    "retoure_quer.pdf": [("dhl_retoure", "DHL Retoure", "paket")],
}
jobs = {}
for name, want in EXPECT.items():
    jobs[name] = pipeline.process(F[name], cfg)
    got = [(j.label.kind, j.label.title, j.plan.media.id) for j in jobs[name]]
    assert got == want, (name, got)
    for j in jobs[name]:
        assert j.check.ok, (name, j.check.summary())
        assert not rest_rows(j.image), (name, "Reste alter Striche in Zeilen", rest_rows(j.image), j.info)
    print(f"  {name:22} {got[0][1]:20} -> {got[0][2]:5} {jobs[name][0].plan.scale:.0%}  {jobs[name][0].check.summary()}")

dhl = jobs["dhl_paket.pdf"][0]
assert {c[1] for c in dhl.check.source} == {f"DHL1001#{IDENT}#DE#54321#0001", IDENT, LEIT}, dhl.check.source
assert 0.85 < dhl.plan.scale <= 1.0, dhl.plan.scale                            # A4-Etikett passt knapp nicht 1:1
assert sum("neu aufgebaut" in i for i in dhl.info) == 2, dhl.info              # Leitcode + Identcode
ret = jobs["dhl_retoure.pdf"][0]
assert ret.label.trimmed == "Retoure@GKP", ret.label.trimmed                    # Fußzeile weggelassen
assert any("Fußzeile" in w for w in ret.warnings), ret.warnings
assert all(j.plan.scale == 1.0 and len(j.check.source) == 1 for j in jobs["briefmarken_bogen.pdf"])
assert jobs["ups_4x6.pdf"][0].plan.scale > 1.05                                  # bekannter Dienst füllt die Rolle
assert jobs["versandschein.pdf"][0].plan.scale == 1.0                            # Unbekanntes nie vergrößert
quer = jobs["retoure_quer.pdf"][0]
assert 0.75 < quer.plan.scale < 0.85, quer.plan.scale                            # quer, auf gut 80 % verkleinert
assert len(quer.check.source) == 4, quer.check.source
assert any("Etikettenrand" in i for i in quer.info), quer.info                   # Kundenreferenz im Rollenrand
print("Erkennung und Druckbilder ok")

# 2. Ablauf in service.py mit Schein-Drucker
calls = []


def fake_print(prn, form, imgs, docname="", output_file=None, cut=None):
    calls.append((form, len(imgs), cut))
    return {"cut_applied": True if cut is not None else None}


service.printer.print_images = fake_print
svc = service.Service(cfg, on_event=lambda k, p=None: None)


def wait(cond, sec=120):
    end = time.time() + sec
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.1)
    return False


def load(path):
    n = len(svc.items)
    svc.add_paths([path], "manuell")
    assert wait(lambda: svc.pending == 0), "Verarbeitung hängt"
    return svc.items[n:]


def placed(src, sub, name, resave=False):
    """src als <sub>/<name>; resave = gleicher Inhalt, andere Bytes (wie ein erneuter Download)."""
    d = os.path.join(tmp, "ablage", sub)
    os.makedirs(d)
    out = os.path.join(d, name)
    if resave:
        with pymupdf.open(src) as doc:
            doc.save(out, garbage=4, deflate=True)
        assert service.file_hash(out) != service.file_hash(src)
    else:
        shutil.copy2(src, out)
    return out


svc.add_paths([F["briefmarken_bogen.pdf"], F["dhl_paket.pdf"], F["dhl_retoure.pdf"]], "manuell")
assert wait(lambda: svc.pending == 0 and len(svc.items) == 4), (svc.pending, len(svc.items))
g = {x["id"]: x for x in svc.state()["groups"]}
assert [c["title"] for c in g["paket"]["items"]] == ["DHL Paket", "DHL Retoure"], g["paket"]["items"]
assert g["brief"]["cut"] == "bogen" and g["paket"]["cut"] == "jedes"
assert svc.thumb(g["paket"]["items"][0]["id"]).startswith("data:image/png;base64,")
assert all(c["ok"] for c in svc.details(g["paket"]["items"][0]["id"])["codes"])

ids = [c["id"] for c in g["paket"]["items"]]
svc.reorder("paket", list(reversed(ids)))
assert [c["title"] for c in svc.state()["groups"][0]["items"]] == ["DHL Retoure", "DHL Paket"]
svc.move(ids[0], -1)
assert [c["title"] for c in svc.state()["groups"][0]["items"]] == ["DHL Paket", "DHL Retoure"]
svc.remove(ids[1])
assert len(svc.items) == 3 and svc.state()["can_undo"]
svc.undo()
assert len(svc.items) == 4
print("Liste: Gruppen, Reihenfolge, Entfernen, Rückgängig ok")

# Drucken: eingelegt ist Paket -> erst Paket (jedes Etikett schneiden), dann Rollenwechsel für die Briefmarken
r = svc.print_selected()
assert r["printed"] == 2 and r["swap"]["roll"] == "brief" and r["swap"]["count"] == 2, r
assert calls[-1] == ("RD 102mm x 152mm", 2, (1, True)), calls
r = svc.print_roll("brief")
assert r["printed"] == 2 and calls[-1] == ("100 x 50 mm", 2, (0, True)) and cfg["loaded_media"] == "brief"
assert not svc.items and len(svc.history.data) == 2
assert all(os.path.exists(p) for h in svc.history.data for p in h["pngs"])
hid = svc.history.data[1]["id"]                         # Nachdruck Paket, eingelegt ist Brief -> erst fragen
assert svc.reprint(hid).get("needs_roll", {}).get("roll") == "paket"
r = svc.reprint(hid, confirmed=True)
assert r["printed"] == 2 and calls[-1] == ("RD 102mm x 152mm", 2, (1, True)) and cfg["loaded_media"] == "paket"
print("Druck, Rollenwechsel, Archiv, Nachdruck ok")

# Mosaik „Zuletzt gedruckt“: kleine Druckbilder je Eintrag, groß mit Titel; ein gelöschtes Archivbild fehlt dann
# auch, wenn es schon einmal angezeigt (zwischengespeichert) war
e = next(x for x in svc.state()["history"] if x["id"] == hid)
assert e["count"] == 2 and e["images"] == 2 and "Paket 102x152" in e["text"], e
p = svc.history_preview(hid)
assert p["total"] == 2 and len(p["images"]) == 2 and not p["wide"], {k: v for k, v in p.items() if k != "images"}
assert all(u.startswith("data:image/png;base64,") for u in p["images"])
d = svc.history_details(hid)
assert d["count"] == 2 and d["missing"] == 0 and d["cut"] == "jedes Etikett einzeln geschnitten", d["cut"]
assert sorted(x["title"] for x in d["images"]) == ["DHL Paket", "DHL Retoure"], [x["title"] for x in d["images"]]
assert all(x["src"].startswith("data:image/png;base64,") for x in d["images"])
gone = next(h for h in svc.history.data if h["id"] == hid)["pngs"][0]
os.remove(gone)
p = svc.history_preview(hid)
assert p["total"] == 2 and len(p["images"]) == 1, (p["total"], len(p["images"]))
d = svc.history_details(hid)
assert d["missing"] == 1 and [bool(x["src"]) for x in d["images"]].count(False) == 1
r = svc.reprint(hid, confirmed=True)
assert r["printed"] == 1 and calls[-1][1] == 1, (r, calls[-1])
assert svc.history_preview("gibt-es-nicht") is None and svc.history_details("gibt-es-nicht") is None
print("Mosaik: Vorschau, Großansicht, fehlendes Archivbild, Nachdruck des Rests ok")

# Englisch: Rollennamen, Schneiden, Meldungen folgen der Einstellung sofort – zurück auf Deutsch für den Rest
s = svc.update_settings({"language": "en"})
assert s["language"] == "en" and s["language_auto"] in ("de", "en")
st = svc.state()
assert st["lang"] == "en" and st["groups"][0]["name"] == "Parcel 102x152", st["groups"][0]["name"]
assert st["groups"][0]["cut_text"] == "each label cut separately", st["groups"][0]["cut_text"]
assert next(x for x in st["history"] if x["id"] == hid)["cut"] == "each label cut separately"
assert svc.reprint(hid, confirmed=True)["printed"] == 1                     # ein Archivbild fehlt (oben gelöscht)
assert svc.state()["message"]["text"] == "1 label printed again", svc.state()["message"]
assert svc.update_settings({"language": "xx"})["language"] == "en"          # Unsinn ändert nichts
s = svc.update_settings({"language": "de"})
assert s["language"] == "de" and svc.state()["groups"][0]["name"] == "Paket 102x152"
print("Sprache: Umschalten auf Englisch und zurück ok")

# Doppeldruck-Schutz: dieselbe Datei, Sendungsnummer bei geänderten übrigen Codes, alle Codes, Teilmenge
it = load(F["dhl_retoure.pdf"])[0]
assert it.printed_before and not it.checked
svc.set_cut("paket", "bogen")
assert config.load()["media"][0]["cut"] == "bogen"
svc.toggle(it.id, True)
svc.print_selected()
assert calls[-1] == ("RD 102mm x 152mm", 1, (0, True)), calls[-1]

neu = synth.dhl_paket(os.path.join(tmp, "dhl_neu_leitcode.pdf"), leit_base="5432101000777")
it = load(placed(neu, "1", "Dokument.pdf"))[0]
assert it.printed_before and it.printed_before.reason == "nummer" and not it.checked, it.printed_before
note = svc.state()["groups"][0]["items"][-1]["notes"][0]
assert note["kind"] == "warn" and "gleiche Sendungsnummer" in note["text"], note
svc.clear()
it = load(placed(F["versandschein.pdf"], "2", "Dokument.pdf"))[0]
assert it.checked and it.printed_before is None
assert svc.print_selected()["printed"] == 1
it = load(placed(F["versandschein.pdf"], "3", "Dokument.pdf", resave=True))[0]
assert it.printed_before and it.printed_before.reason == "alle" and not it.checked, it.printed_before
svc.clear()               # sonst gilt der Schein ohne QR-Code schon als „in der Liste“ (Teilmenge des vorigen)
ohne_qr = synth.ohne_dienst(os.path.join(tmp, "versandschein_ohne_qr.pdf"), with_qr=False)
it = load(placed(ohne_qr, "4", "Dokument.pdf"))[0]
assert it.printed_before and it.printed_before.reason == "teil" and not it.checked, it.printed_before
n = len(svc.items)
assert load(placed(ohne_qr, "5", "Kopie.pdf")) == [] and len(svc.items) == n
assert svc.state()["message"]["text"] == "Schon in der Liste: Kopie.pdf"
print("Doppeldruck-Schutz: Datei, Sendungsnummer, alle Codes, Teilmenge, schon in der Liste ok")

# Quelldatei vor dem Druck weg -> Druckbild trotzdem im Archiv
svc.clear()
it = load(placed(F["ups_4x6.pdf"], "6", "Etikett.pdf"))[0]
assert it.checked
os.remove(os.path.join(tmp, "ablage", "6", "Etikett.pdf"))
assert svc.print_selected()["printed"] == 1
pngs = svc.history.data[0]["pngs"]
assert len(pngs) == 1 and os.path.exists(pngs[0]), pngs

# Einstellungen, Briefmarken auf Wunsch größer (Obergrenze 120 %), Codes bleiben lesbar
s = svc.update_settings({"keep_open": False, "max_upscale": 130, "theme": "light"})
assert s["keep_open"] is False and s["max_upscale"] == 130 and s["theme"] == "light" and s["stamp_scale"] == 100
assert s["dpi"] == 203, s["dpi"]                                                 # TD-4210D bzw. Standard ohne Treiber
assert svc.update_settings({"stamp_scale": 150})["stamp_scale"] == 120
assert svc.update_settings({"stamp_scale": 110})["stamp_scale"] == 110
svc.clear()
new = load(placed(F["briefmarken_bogen.pdf"], "7", "Briefmarken.pdf"))
assert len(new) == 2 and all(abs(i.job.plan.scale - 1.10) < 0.005 and i.job.check.ok for i in new), \
    [(i.job.plan.scale, i.job.check.summary()) for i in new]
notes = svc.state()["groups"][1]["items"][0]["notes"]
assert any(n["kind"] == "info" and "Briefmarke auf" in n["text"] for n in notes), notes
print("Archiv ohne Quelldatei, Einstellungen, Briefmarken 110 % ok")

# Andere Etikettendrucker: Auflösung und Ränder kommen aus dem Treiber (hier ein angenommenes 300-dpi-Modell)
real_info = service.printer.device_info
service.printer.device_info = lambda prn, form: {"dpi_x": 300, "dpi_y": 300, "off_x": 18, "off_y": 35,
                                                 "horzres": 1164, "vertres": 1730, "phys_w": 1200, "phys_h": 1800}
try:
    config.clear_cache()
    cfg300 = config.load()
    j = pipeline.process(F["dhl_paket.pdf"], cfg300)[0]
    assert cfg300["dpi"] == 300 and j.image.info["dpi_target"] == 300, (cfg300["dpi"], j.image.info)
    assert j.image.size == (1200, 1800), j.image.size                        # 101,6 x 152,4 mm bei 300 dpi
    assert j.check.ok and not rest_rows(j.image), (j.check.summary(), j.info)
    m = config.media_list(cfg300)[0]
    assert abs(m.margin_x_mm - 18 / 300 * 25.4) < 0.01 and abs(m.margin_y_mm - 35 / 300 * 25.4) < 0.01
finally:
    service.printer.device_info = real_info
    config.clear_cache()
print("Anderer Drucker: 300 dpi und Ränder aus dem Treiber ok")

# Druckerwechsel: Rollen bekommen das gleich große Format des neuen Treibers (Formatnamen wie in echten Treibern)
BROTHER = {"RD 102mm x 152mm": (420, (1016, 1524)), "RD 102mm x 50mm": (421, (1016, 499)),
           "RD 102mm": (430, (1016, 1524)), "Benutzerdefinierte Größe": (256, (1016, 1524)),
           "100 x 50 mm": (518, (1000, 500))}
TREIBER = {"Brother TD-4210D": BROTHER,
           "Zebra ZD421": {"4.00x6.00in": (256, (1016, 1524)), "4.00x2.00in": (257, (1016, 508)),
                           "A4": (9, (2100, 2970))},
           "Brother TD-4520DN": {k: BROTHER[k] for k in ("Benutzerdefinierte Größe", "RD 102mm",   # gleiche Größe
                                                         "RD 102mm x 152mm", "RD 102mm x 50mm")},
           "Bürodrucker": {"A4": (9, (2100, 2970)), "Letter": (1, (2159, 2794))}}
real_forms = service.printer.forms
service.printer.forms = lambda prn: TREIBER[prn] if prn in TREIBER else real_forms(prn)


def switch(prn):
    return {r["id"]: r for r in svc.update_settings({"printer": prn})["rolls"]}


try:
    assert svc.cfg["printer"] == "Brother TD-4210D"
    cuts = {m["id"]: m["cut"] for m in svc.cfg["media"]}
    rolls = switch("Zebra ZD421")
    assert rolls["paket"]["form"] == "4.00x6.00in" and rolls["paket"]["form_ok"], rolls["paket"]
    assert rolls["brief"]["form"] == "4.00x2.00in" and rolls["brief"]["form_ok"], rolls["brief"]
    assert (rolls["brief"]["w_mm"], rolls["brief"]["h_mm"]) == (101.6, 50.8), rolls["brief"]
    assert {i: r["cut"] for i, r in rolls.items()} == cuts, (rolls, cuts)                 # Schneide-Modus bleibt
    rolls = switch("Brother TD-4520DN")                # drei Formate 102 x 152: das mit zwei Maßen im Namen
    assert rolls["paket"]["form"] == "RD 102mm x 152mm" and rolls["brief"]["form"] == "RD 102mm x 50mm", rolls
    rolls = switch("Bürodrucker")
    assert not rolls["paket"]["form_ok"] and rolls["paket"]["form"] == "RD 102mm x 152mm", rolls   # nichts Passendes
    rolls = switch("Brother TD-4210D")                 # zurück: wieder genau die Formate von vorher
    assert rolls["paket"]["form"] == "RD 102mm x 152mm" and rolls["brief"]["form"] == "100 x 50 mm", rolls
    assert (rolls["brief"]["w_mm"], rolls["brief"]["h_mm"]) == (100.0, 50.0), rolls["brief"]
    assert config.load()["roll_forms"]["Zebra ZD421"]["paket"][0] == "4.00x6.00in"   # gespeichert
finally:
    service.printer.forms = real_forms
    config.clear_cache()
print("Druckerwechsel: Rollenformate nach Größe, gemerkt je Drucker ok")
print("ALLE PRUEFUNGEN OK")
