"""Doppeldruck-Schutz (dedupe.py): Vergleichsregeln, Speichern/Laden, Umstieg vom alten Format.
  .venv\\Scripts\\python.exe tests\\test_dedupe.py

Alle Nummern hier sind ausgedacht (gültige Prüfziffern, aber keine echten Sendungen).
"""
import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from etikettomat import dedupe  # noqa: E402


def dhl(body):
    """Ausgedachte DHL-Nummer (Identcode 11+1 / Leitcode 13+1 Stellen) mit gültiger Prüfziffer."""
    s = sum(int(d) * (4 if i % 2 == 0 else 9) for i, d in enumerate(body))
    return body + str((10 - s % 10) % 10)


ID1, ID2 = dhl("10000000001"), dhl("10000000002")
LEIT = dhl("1111122233300")                      # Leitcode = Zieladresse, bei allen Retouren ans selbe Lager gleich
ITF, C128, DM = "ITF", "Code 128", "Data Matrix"


def check(a, b, reason):
    r = dedupe.compare(a, b)
    got = r[0] if r else None
    assert got == reason, (got, reason, a, b)
    assert (dedupe.compare(b, a) or [None])[0] == got, "Vergleich muss symmetrisch sein"
    return r


# eBay: Matrixcode mit Signatur ändert sich bei jedem Herunterladen, Identcode + Leitcode bleiben -> gleiches Paket
r = check([(DM, "abc|SHA256withECDSA|SIG-1"), (ITF, ID1), (ITF, LEIT)],
          [(DM, "abc|SHA256withECDSA|SIG-2"), (ITF, ID1), (ITF, LEIT)], "nummer")
assert r[1:] == (2, 3, ID1), r

# Zwei Amazon-Retouren ans selbe Lager: Leitcode gleich, RMA + Identcode verschieden -> zwei Pakete
check([(C128, "RMA-AAAA"), (ITF, LEIT), (ITF, ID1)], [(C128, "RMA-BBBB"), (ITF, LEIT), (ITF, ID2)], None)

# Zwei DHL-Retouren an denselben Händler: 2 von 4 Codes gleich (Routing + Referenz), Sendungsnummer verschieden
check([(C128, "(403)12345678+99000900090002"), (C128, "(Y)ref"), (DM, f"DHL1001#{ID1}#1#261117#DE"), (ITF, ID1)],
      [(C128, "(403)12345678+99000900090002"), (C128, "(Y)ref"), (DM, f"DHL1001#{ID2}#2#261118#DE"), (ITF, ID2)],
      None)

# Derselbe DHL-Schein, aber im einen Fall nur der Matrixcode lesbar -> Sendungsnummer aus dem Matrixcode
check([(DM, f"DHL1001#{ID1}#1#261117#DE")], [(ITF, ID1), (ITF, LEIT)], "nummer")

# Amazon über den virtuellen Drucker: ein Code kam nicht mit (Teilmenge, 2 gemeinsam, keiner widerspricht)
r = check([(C128, "RMA-AAAA"), (ITF, LEIT)], [(C128, "RMA-AAAA"), (ITF, LEIT), (ITF, ID1)], "teil")
assert r[1:3] == (2, 3), r

# Nur der Leitcode gemeinsam reicht nie
check([(ITF, LEIT)], [(C128, "RMA-AAAA"), (ITF, LEIT), (ITF, ID1)], None)
check([(C128, "X"), (ITF, LEIT)], [(C128, "Y"), (ITF, LEIT)], None)

# Internetmarken: jede Marke hat ihren eigenen Matrixcode
check([(DM, "DEA\x85\x00\x08marke-1")], [(DM, "DEA\x85\x00\x08marke-2")], None)
check([(DM, "DEA\x85\x00\x08marke-1")], [(DM, "DEA\x85\x00\x08marke-1")], "alle")

# Sendungsnummern anderer Formen
check([(C128, "(00)340434000000000017")], [(C128, "00340434000000000017")], "nummer")
check([(C128, "JJD000390000000001")], [(C128, "JJD000390000000001"), (C128, "anders")], "nummer")
check([(C128, "1Z999AA10123456784")], [(C128, "1z999aa10123456784"), (C128, "x")], "nummer")
assert dedupe.shipment_ids([(ITF, LEIT)]) == set(), "Leitcode (14 Stellen) ist keine Sendungsnummer"
assert dedupe.shipment_ids([(ITF, ID1[:-1] + str((int(ID1[-1]) + 1) % 10))]) == set(), "falsche Prüfziffer"

# Ohne Codes kein Vergleich
check([], [(ITF, ID1)], None)
print("Vergleichsregeln ok")

# ---------------------------------------------------------------- Register: merken, finden, speichern
tmp = tempfile.mkdtemp(prefix="etikettomat_dedupe_")
path = os.path.join(tmp, "gedruckt.json")
reg = dedupe.PrintedRegistry(path)
assert reg.find([(ITF, ID1)]) is None
reg.add([(DM, "abc|SIG-1"), (ITF, ID1), (ITF, LEIT)], "DHL Paket", "Dokument.pdf", "hash-a", 0)
reg.add([], "Beileger", "Dokument.pdf", "hash-a", 1)                 # Etikett ohne Codes
reg.add([(C128, "RMA-AAAA"), (ITF, LEIT), (ITF, ID2)], "Amazon-Rücksendung", "Rücksendezentrum.pdf", "hash-b", 0)
reg.add([(DM, "DEA\x85\x00marke-1")], "Internetmarke", "Briefmarken.pdf", "hash-c", 0)
reg.save()

reg = dedupe.PrintedRegistry(path)                                   # neu laden
m = reg.find([(DM, "abc|SIG-2"), (ITF, ID1), (ITF, LEIT)], "hash-x", 0)
assert m and m.reason == "nummer" and m.title == "DHL Paket" and m.file == "Dokument.pdf", m
print("  ", m.text)
assert ID1 in m.text and "Dokument.pdf" in m.text
m = reg.find([(C128, "RMA-AAAA"), (ITF, LEIT)])
assert m and m.reason == "teil" and "2 von 3" in m.text, m
print("  ", m.text)
m = reg.find([(DM, "DEA\x85\x00marke-1")])
assert m and m.reason == "alle" and "gleicher Code" in m.text, m
print("  ", m.text)
assert reg.find([(DM, "DEA\x85\x00marke-2")]) is None, "andere Marke"
assert reg.find([(C128, "RMA-CCCC"), (ITF, LEIT), (ITF, dhl("10000000003"))]) is None, "andere Amazon-Retoure"
# gleicher Dateiname, anderes Etikett -> nicht gedruckt
assert reg.find([(DM, "xyz|SIG"), (ITF, dhl("10000000004")), (ITF, LEIT)], "hash-neu", 0) is None
# ohne Codes: gleiche Datei + gleiche Position
assert reg.find([], "hash-a", 1).reason == "datei"
assert reg.find([], "hash-a", 2) is None and reg.find([], "hash-z", 1) is None
with open(path, encoding="utf-8") as f:
    raw = json.load(f)
assert raw["version"] == 2 and len(raw["etiketten"]) == 4, raw
print("Register ok")

# ---------------------------------------------------------------- Umstieg vom Format bis 0.2.0 ({sha1: zeit})
sample = os.path.join(ROOT, "testlabels", "eigene", "dhl_retoure.pdf")
legacy = os.path.join(tmp, "alt", "gedruckt.json")
os.makedirs(os.path.dirname(legacy))
with open(legacy, "w", encoding="utf-8") as f:
    json.dump({"0123456789abcdef0123456789abcdef01234567": "11.12.2026 21:46"}, f)
history = []
src_codes = None
if os.path.exists(sample):
    from etikettomat import config, pipeline
    job = pipeline.process(sample, config.load())[0]
    src_codes = job.check.source
    png = os.path.join(tmp, "alt", "2026-11-17_100455_Retourenlabel_1_1.png")
    job.image.save(png)
    history = [{"ts": "2026-11-17T10:04:55", "titles": ["DHL Retoure"], "pngs": [png, os.path.join(tmp, "fehlt.png")]}]
reg = dedupe.PrintedRegistry(legacy, history)
assert reg.find([], "0123456789abcdef0123456789abcdef01234567", 0).text == \
    "Diese Datei wurde schon am 11.12.2026 21:46 gedruckt"
if src_codes:
    m = reg.find(src_codes, "anderer-hash", 0)
    assert m and m.reason in ("nummer", "alle") and m.when == "17.11.2026 10:04" and m.file == "Retourenlabel", m
    print("  Altbestand aus dem Archiv:", m.text)
else:
    print("  (testlabels fehlen – Nachlesen aus dem Archiv nicht geprüft)")
with open(legacy, encoding="utf-8") as f:
    raw = json.load(f)
assert raw["version"] == 2 and raw["dateien"], raw
assert dedupe.PrintedRegistry(legacy).labels == reg.labels, "umgestelltes Register laesst sich wieder laden"
print("Umstieg ok")
print("ALLE PRUEFUNGEN OK")
