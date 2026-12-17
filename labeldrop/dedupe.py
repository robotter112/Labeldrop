"""Doppeldruck-Schutz: merkt sich jedes gedruckte Etikett an seinen Codes und erkennt es wieder –
egal wie die Datei heißt und ob sie Byte für Byte gleich ist.

Verglichen werden die Codes, die im Original gelesen wurden (Barcodes, Matrixcodes). Ein neues Etikett A gilt
gegenüber einem gedruckten Etikett B als schon gedruckt, wenn
  1. eine Sendungsnummer übereinstimmt (DHL-Identcode, DHL-Matrixcode, JJD/SSCC, UPS 1Z) – auch wenn andere Codes
     abweichen: eBay-Matrixcodes tragen z. B. eine Signatur, die bei jedem Herunterladen neu ausfällt;
  2. (keine gemeinsame Sendungsnummer, aber beide haben eine) -> anderes Paket. Gleiche Leit- und Routingcodes
     heißen nur „gleiche Zieladresse“ – alle Amazon-Retouren gehen z. B. an dasselbe Lager;
  3. alle Codes gleich sind;
  4. die Codes des einen eine Teilmenge des anderen sind, mindestens 2 gemeinsam – derselbe Schein auf anderem
     Weg (virtueller Drucker), bei dem ein Code nicht mitkam.
Etiketten ohne lesbare Codes: gleiche Datei (SHA-1) und gleiche Position in der Datei.

Speicher %LOCALAPPDATA%\\Labeldrop\\gedruckt.json:
  {"version": 2,
   "etiketten": [{"zeit", "titel", "datei", "hash", "nr", "codes": [[Format, Text], ...]}, ...],   # älteste zuerst
   "dateien": {sha1: zeit}}       # Altbestand bis 0.2.0: nur der Datei-Hash ist bekannt
"""
import json
import logging
import os
import re
from dataclasses import dataclass
from datetime import datetime

from .i18n import date_time, t
from .pipeline import _dhl_check_ok

log = logging.getLogger("labeldrop")
VERSION = 2
MAX_LABELS = 5000
RANK = {"nummer": 0, "alle": 1, "teil": 2}


def _now():
    return datetime.now().strftime("%d.%m.%Y %H:%M")


def shipment_ids(codes):
    """Sendungsnummern, die sich aus den Codes eines Etiketts ablesen lassen."""
    ids = set()
    for fmt, text in codes:
        t = text.replace(" ", "")
        if t.startswith("DHL1001#"):                       # DHL-Matrixcode: 2. Feld = Identcode
            f = t.split("#")
            if len(f) > 1 and f[1]:
                ids.add(f[1])
        elif fmt.startswith("ITF") and len(t) == 12 and t.isdigit() and _dhl_check_ok(t):
            ids.add(t)                                      # DHL-Identcode (der 14-stellige Leitcode = Adresse)
        elif re.fullmatch(r"JJD\d{10,}", t):
            ids.add(t)
        elif m := re.fullmatch(r"(?:\(00\)|00)?(340434\d{12})", t):
            ids.add(m.group(1))                             # DHL-SSCC, mit oder ohne Datenbezeichner (00)
        elif re.fullmatch(r"1Z[0-9A-Z]{16}", t.upper()):
            ids.add(t.upper())                              # UPS
    return ids


def compare(a, b):
    """Vergleicht die Codes zweier Etiketten. -> (Grund, gemeinsam, gesamt, Sendungsnummer) oder None."""
    a = {tuple(x) for x in a or ()}
    b = {tuple(x) for x in b or ()}
    if not a or not b:
        return None
    shared = a & b
    total = max(len(a), len(b))
    ida, idb = shipment_ids(a), shipment_ids(b)
    if ida & idb:
        return "nummer", len(shared), total, sorted(ida & idb)[0]
    if ida and idb:
        return None
    if a == b:
        return "alle", len(shared), total, ""
    if (a <= b or b <= a) and len(shared) >= 2:
        return "teil", len(shared), total, ""
    return None


@dataclass
class Match:
    when: str
    reason: str            # nummer | alle | teil | datei
    title: str = ""
    file: str = ""
    shared: int = 0
    total: int = 0
    number: str = ""

    @property
    def text(self):
        try:                                # gespeichert immer im deutschen Format: „16.12.2026 11:07“
            when = date_time(datetime.strptime(self.when, "%d.%m.%Y %H:%M"))
        except ValueError:
            when = self.when
        what = t(" („{title}“, {file})", title=self.title, file=self.file) if self.title and self.file else ""
        if self.reason == "nummer":
            return t("Schon gedruckt am {when} – gleiche Sendungsnummer {number}{what}", when=when,
                     number=self.number, what=what)
        if self.reason == "alle":
            same = t("alle {n} Codes gleich", n=self.total) if self.total > 1 else t("gleicher Code")
            return t("Schon gedruckt am {when} – {same}{what}", when=when, same=same, what=what)
        if self.reason == "teil":
            return t("Schon gedruckt am {when} – {shared} von {total} Codes gleich, keiner weicht ab{what}",
                     when=when, shared=self.shared, total=self.total, what=what)
        return t("Diese Datei wurde schon am {when} gedruckt", when=when)


class PrintedRegistry:
    """Liste der gedruckten Etiketten. Nicht threadsicher – Aufrufer halten ihre Sperre."""

    def __init__(self, path, history=None):
        self.path = path
        self.labels, self.files = [], {}
        raw = None
        try:
            with open(path, encoding="utf-8") as f:
                raw = json.load(f)
        except FileNotFoundError:
            pass
        except Exception:
            log.exception("gedruckt.json nicht lesbar")
        if isinstance(raw, dict) and raw.get("version") == VERSION:
            self.labels = [r for r in raw.get("etiketten", []) if isinstance(r, dict)]
            self.files = dict(raw.get("dateien", {}))
        elif isinstance(raw, dict) and raw:                 # Format bis 0.2.0: {sha1: "TT.MM.JJJJ hh:mm"}
            self.files = {k: v for k, v in raw.items() if isinstance(v, str)}
            n = self._backfill(history or [])
            log.info("gedruckt.json auf Version %d umgestellt: %d Dateien, %d Etiketten aus dem Archiv",
                     VERSION, len(self.files), n)
            self.save()

    def _backfill(self, history):
        """Einmalig beim Umstieg: Codes aus den archivierten Druckbildern lesen, damit auch früher Gedrucktes
        an den Codes erkannt wird (bisher war nur der Datei-Hash bekannt)."""
        try:
            from PIL import Image

            from .verify import _read, zxingcpp
        except Exception:
            return 0
        if zxingcpp is None:
            return 0
        n = 0
        for e in reversed(history):                         # Verlauf: neueste zuerst
            try:
                when = datetime.fromisoformat(e["ts"]).strftime("%d.%m.%Y %H:%M")
            except (KeyError, ValueError):
                continue
            titles = e.get("titles", [])
            for k, png in enumerate(e.get("pngs", [])):
                try:
                    with Image.open(png) as im:
                        codes = sorted(_read(im.convert("L")))
                except Exception:
                    continue
                if not codes:
                    continue
                m = re.match(r"\d{4}-\d\d-\d\d_\d{6}_(.*)_\d+_\d+\.png$", os.path.basename(png))
                self.labels.append({"zeit": when, "titel": titles[k] if k < len(titles) else "",
                                    "datei": m.group(1) if m else "", "hash": None, "nr": None,
                                    "codes": [list(c) for c in codes]})
                n += 1
        return n

    def find(self, codes, file_hash=None, index=None):
        """Das passendste schon gedruckte Etikett (Match) oder None."""
        codes = [tuple(c) for c in codes or ()]
        best = None
        if codes:
            for rec in reversed(self.labels):               # neueste zuerst
                r = compare(codes, rec.get("codes"))
                if r and (best is None or RANK[r[0]] < RANK[best[0][0]]):
                    best = (r, rec)
                    if r[0] == "nummer":
                        break
        elif file_hash:
            for rec in reversed(self.labels):
                if not rec.get("codes") and rec.get("hash") == file_hash and rec.get("nr") == index:
                    return Match(rec.get("zeit", ""), "datei")
        if best:
            (reason, shared, total, number), rec = best
            return Match(rec.get("zeit", ""), reason, rec.get("titel", ""), rec.get("datei", ""),
                         shared, total, number)
        if file_hash and file_hash in self.files:
            return Match(self.files[file_hash], "datei")
        return None

    def add(self, codes, title, file, file_hash=None, index=None):
        self.labels.append({"zeit": _now(), "titel": title, "datei": file, "hash": file_hash, "nr": index,
                            "codes": [list(c) for c in codes or ()]})
        del self.labels[:-MAX_LABELS]

    def save(self):
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                # ensure_ascii bleibt an (Standard): Matrixcodes (Internetmarke) enthalten Steuerzeichen und Binärdaten
                json.dump({"version": VERSION, "etiketten": self.labels, "dateien": self.files}, f, indent=1)
            os.replace(tmp, self.path)
        except OSError:
            log.exception("speichern %s", self.path)
