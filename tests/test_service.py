"""Ablauftest der Logik (service.py) ohne Oberflaeche und ohne echten Druck.
  .venv\\Scripts\\python.exe tests\\test_service.py
"""
import os
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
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

# Einstellungen
s = svc.update_settings({"keep_open": False, "max_upscale": 130, "theme": "light"})
assert s["keep_open"] is False and s["max_upscale"] == 130 and s["theme"] == "light"
print("Einstellungen ok, Rollen:", [(r["name"], r["form"], r["cut"], r["form_ok"]) for r in s["rolls"]])
print("ALLE PRUEFUNGEN OK")
