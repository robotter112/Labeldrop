"""Ablauftest der Logik (service.py) ohne Oberflaeche und ohne echten Druck.
  .venv\\Scripts\\python.exe tests\\test_service.py
"""
import os
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
if not all(os.path.isdir(os.path.join(ROOT, "testlabels", d)) for d in ("eigene", "dpd")):
    print("UEBERSPRUNGEN: testlabels/ fehlt (echte Etiketten, nicht im Repository)")
    sys.exit(77)
tmp = tempfile.mkdtemp(prefix="etikettomat_svc_")
os.environ["APPDATA"] = tmp
os.environ["LOCALAPPDATA"] = tmp

from etikettomat import config, service  # noqa: E402

calls = []


def fake_print(prn, form, imgs, docname="", output_file=None, cut=None):
    calls.append((form, len(imgs), cut))
    return {"cut_applied": True if cut is not None else None}


service.printer.print_images = fake_print
cfg = config.load()
events = []
svc = service.Service(cfg, on_event=lambda k, p=None: events.append(k))
own = os.path.join(ROOT, "testlabels", "eigene")
files = [os.path.join(own, f) for f in ("internetmarke_einschreiben_2stk.pdf", "dhl_retoure.pdf",
                                         "amazon_ruecksendezentrum.pdf")]
svc.add_paths(files, "manuell")


def wait(cond, sec=60):
    end = time.time() + sec
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.1)
    return False


assert wait(lambda: svc.pending == 0 and len(svc.items) == 4), (svc.pending, len(svc.items))
st = svc.state()
g = {x["id"]: x for x in st["groups"]}
print("Gruppen:", {k: [c["title"] for c in v["items"]] for k, v in g.items()}, "| Auswahl:", st["selection_text"])
assert [c["title"] for c in g["paket"]["items"]] == ["DHL Retoure", "Amazon-Rücksendung"]
assert g["brief"]["cut"] == "bogen" and g["paket"]["cut"] == "jedes"
assert svc.thumb(g["paket"]["items"][0]["id"]).startswith("data:image/png;base64,")
d = svc.details(g["paket"]["items"][0]["id"])
assert d["codes"] and all(c["ok"] for c in d["codes"]), d["codes"]

# Reihenfolge aendern (Amazon nach vorne) und Einzel-Etikett auf andere Rolle legen und zurueck
ids = [c["id"] for c in g["paket"]["items"]]
svc.reorder("paket", list(reversed(ids)))
assert [c["title"] for c in svc.state()["groups"][0]["items"]] == ["Amazon-Rücksendung", "DHL Retoure"]
svc.move(ids[0], -1)       # DHL Retoure wieder nach vorne
assert [c["title"] for c in svc.state()["groups"][0]["items"]] == ["DHL Retoure", "Amazon-Rücksendung"]

# Entfernen + Rueckgaengig
svc.remove(ids[1])
assert len(svc.items) == 3 and svc.state()["can_undo"]
svc.undo()
assert len(svc.items) == 4

# Drucken: eingelegt = Paket -> erst Paket (jedes), dann Rollenwechsel-Frage fuer Brief
r = svc.print_selected()
print("print_selected:", r, calls)
assert r["printed"] == 2 and r["swap"]["roll"] == "brief" and r["swap"]["count"] == 2
assert calls[-1] == ("RD 102mm x 152mm", 2, (1, True))
r = svc.print_roll("brief")
print("print_roll:", r, calls[-1])
assert r["printed"] == 2 and calls[-1] == ("100 x 50 mm", 2, (0, True)) and cfg["loaded_media"] == "brief"
assert not svc.items and len(svc.history.data) == 2 and all(os.path.exists(p) for p in svc.history.data[0]["pngs"])

# Nachdruck aus dem Archiv: Paket-Eintrag braucht Rollenwechsel (eingelegt ist jetzt Brief)
hid = svc.history.data[1]["id"]
r = svc.reprint(hid)
assert r.get("needs_roll", {}).get("roll") == "paket", r
r = svc.reprint(hid, confirmed=True)
assert r["printed"] == 2 and calls[-1] == ("RD 102mm x 152mm", 2, (1, True)) and cfg["loaded_media"] == "paket"

# Doppeldruck-Schutz: gleiche Datei erneut -> markiert, nicht angehakt
svc.add_paths([files[1]], "manuell")
assert wait(lambda: svc.pending == 0 and len(svc.items) == 1)
it = svc.items[0]
assert it.printed_before and not it.checked, (it.printed_before, it.checked)

# Schneide-Modus wechseln wird gemerkt
svc.set_cut("paket", "bogen")
assert config.load()["media"][0]["cut"] == "bogen"
svc.toggle(it.id, True)
svc.print_selected()
assert calls[-1] == ("RD 102mm x 152mm", 1, (0, True))

# Doppeldruck-Schutz an den Codes – der Dateiname zaehlt nicht (eBay-/Retourenscheine heissen oft „Dokument.pdf“)
import shutil  # noqa: E402

import pymupdf  # noqa: E402

work = tempfile.mkdtemp(prefix="etikettomat_namen_")


def placed(src, sub, name, resave=False):
    """src als <sub>/<name>; resave = gleicher Inhalt, andere Bytes (wie ein erneuter Download)."""
    d = os.path.join(work, sub)
    os.makedirs(d)
    out = os.path.join(d, name)
    if resave:
        with pymupdf.open(src) as doc:
            doc.save(out, garbage=4, deflate=True)
        assert service.file_hash(out) != service.file_hash(src)
    else:
        shutil.copy2(src, out)
    return out


def load(path):
    n = len(svc.items)
    svc.add_paths([path], "manuell")
    assert wait(lambda: svc.pending == 0)
    return svc.items[n:]


dpd_a = os.path.join(ROOT, "testlabels", "dpd", "dpd_ro_api_example_a6_withoutcod_dpd.pdf")
dpd_b = os.path.join(ROOT, "testlabels", "dpd", "dpd_ro_api_example_a6_withcod_dpd.pdf")
svc.clear()
new = load(placed(dpd_a, "1", "Dokument.pdf"))
assert len(new) == 1 and new[0].checked and new[0].printed_before is None
assert svc.print_selected()["printed"] == 1
new = load(placed(dpd_b, "2", "Dokument.pdf"))                 # gleicher Name, anderes Etikett -> neu
assert len(new) == 1 and new[0].checked and new[0].printed_before is None, new[0].printed_before
new = load(placed(dpd_a, "3", "Dokument.pdf", resave=True))    # gleiches Etikett, andere Bytes -> erkannt
assert new[0].printed_before and new[0].printed_before.reason == "alle" and not new[0].checked
print("  DPD erneut:", new[0].printed_before.text)
new = load(placed(files[1], "4", "Retourenschein.pdf", resave=True))
assert new[0].printed_before and new[0].printed_before.reason == "nummer" and not new[0].checked
print("  DHL-Retoure erneut:", new[0].printed_before.text)
note = svc.state()["groups"][0]["items"][-1]["notes"][0]
assert note["kind"] == "warn" and "gleiche Sendungsnummer" in note["text"] and "zum Nachdruck" in note["text"], note
new = load(os.path.join(own, "druckauftrag_amazon_virtueller_drucker.pdf"))   # Amazon ohne Identcode
assert new[0].printed_before and new[0].printed_before.reason == "teil" and not new[0].checked
print("  Amazon ueber virtuellen Drucker:", new[0].printed_before.text)
n = len(svc.items)                                              # steht schon in der Liste, nur anderer Name
assert load(placed(dpd_b, "5", "Etikett.pdf")) == [] and len(svc.items) == n
assert svc.state()["message"]["text"] == "Schon in der Liste: Etikett.pdf"

# Quelldatei vor dem Druck weg (Download-Ordner aufgeraeumt) -> Druckbild trotzdem im Archiv (Nachdruck, Schutz)
os.remove(os.path.join(work, "2", "Dokument.pdf"))
assert svc.print_selected()["printed"] == 1
pngs = svc.history.data[0]["pngs"]
assert len(pngs) == 1 and os.path.exists(pngs[0]), pngs

# Einstellungen
s = svc.update_settings({"keep_open": False, "max_upscale": 130, "theme": "light"})
assert s["keep_open"] is False and s["max_upscale"] == 130 and s["theme"] == "light"

# Briefmarken: ab Werk Originalgroesse; auf Wunsch groesser (Obergrenze, begrenzt durch die Rolle), Code lesbar
assert s["stamp_scale"] == 100
assert svc.update_settings({"stamp_scale": 150})["stamp_scale"] == 120
assert svc.update_settings({"stamp_scale": 110})["stamp_scale"] == 110
svc.clear()
new = load(placed(files[0], "6", "Briefmarken.pdf"))       # Einschreiben-Bogen, 2 Marken: Rolle begrenzt auf ~107 %
assert len(new) == 2 and all(1.05 < it.job.plan.scale <= 1.10 and it.job.check.ok for it in new), \
    [(it.job.plan.scale, it.job.check.summary()) for it in new]
notes = svc.state()["groups"][1]["items"][0]["notes"]
assert any(n["kind"] == "info" and "Briefmarke auf" in n["text"] for n in notes), notes
print("  Briefmarken bei 110 %:", [f"{it.job.plan.scale:.0%}" for it in new])
print("Einstellungen ok, Rollen:", [(r["name"], r["form"], r["cut"], r["form_ok"]) for r in s["rolls"]])
print("ALLE PRUEFUNGEN OK")
