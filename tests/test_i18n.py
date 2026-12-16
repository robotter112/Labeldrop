"""Zweisprachigkeit (labeldrop/i18n.py, lang_en.py): Jeder Text, den Code oder Oberfläche durch t()/tn()/note()
schicken, hat eine englische Fassung mit denselben Platzhaltern – und der Katalog enthält nichts, was keiner
mehr benutzt. Dazu Spracherkennung, Wahl im Setup und die Formatierung von Datum und Prozent.
  .venv\\Scripts\\python.exe tests\\test_i18n.py            (--liste: fehlende Texte ausgeben)
"""
import ast
import json
import os
import re
import string
import sys
import tempfile
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
tmp = tempfile.mkdtemp(prefix="labeldrop_i18n_")
os.environ["APPDATA"] = tmp            # eigene Test-Konfiguration, echtes Profil bleibt unberührt
os.environ["LOCALAPPDATA"] = tmp

from labeldrop import config, detect, i18n, service  # noqa: E402
from labeldrop.lang_en import EN  # noqa: E402

PKG = os.path.join(ROOT, "labeldrop")
CALLS = {"t": (0,), "tn": (1, 2), "note": (1,)}       # Funktion -> Positionen der Texte


def python_keys():
    keys, problems = {}, []
    for name in sorted(os.listdir(PKG)):
        if not name.endswith(".py") or name == "lang_en.py":
            continue
        path = os.path.join(PKG, name)
        tree = ast.parse(open(path, encoding="utf-8-sig").read())
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            fn = node.func
            fname = fn.attr if isinstance(fn, ast.Attribute) and isinstance(fn.value, ast.Name) and \
                fn.value.id == "i18n" else (fn.id if isinstance(fn, ast.Name) else None)
            for pos in CALLS.get(fname, ()):
                if pos >= len(node.args):
                    continue
                a = node.args[pos]
                if isinstance(a, ast.Constant) and isinstance(a.value, str):
                    keys.setdefault(a.value, f"{name}:{node.lineno}")
                elif not (fname == "t" and pos == 0 and not isinstance(a, ast.JoinedStr)):
                    # t(variable) ist erlaubt (Standardtexte unten), eine f-Zeichenkette als Schlüssel nie
                    problems.append(f"{name}:{node.lineno}: Text ist keine feste Zeichenkette")
    return keys, problems


JS_STR = r"'((?:[^'\\\n]|\\.)*)'"


def js_unescape(s):
    return re.sub(r"\\(.)", r"\1", s)


def js_keys():
    keys = {}
    src = open(os.path.join(PKG, "ui", "app.js"), encoding="utf-8").read()
    for m in re.finditer(r"\bt\(\s*" + JS_STR, src):
        keys.setdefault(js_unescape(m.group(1)), f"app.js:{src.count(chr(10), 0, m.start()) + 1}")
    for m in re.finditer(r"\btn\([^,()]+(?:\([^()]*\))?[^,()]*,\s*" + JS_STR + r"\s*,\s*" + JS_STR, src, re.S):
        for g in (1, 2):
            keys.setdefault(js_unescape(m.group(g)), f"app.js:{src.count(chr(10), 0, m.start()) + 1}")
    # t( mit etwas anderem als einer festen Zeichenkette – außer t(el.dataset…) für index.html
    bad = [src.count("\n", 0, m.start()) + 1 for m in re.finditer(r"\bt\(\s*(?!['\s)]|el\.dataset|n === 1)", src)]
    html = open(os.path.join(PKG, "ui", "index.html"), encoding="utf-8").read()
    for m in re.finditer(r"<(\w+)\b[^>]*\sdata-t\b(?!-)[^>]*>([^<]+)<", html):
        keys.setdefault(m.group(2).strip(), "index.html")
    for m in re.finditer(r'data-t-label="([^"]+)"', html):
        keys.setdefault(m.group(1), "index.html")
    return keys, bad


def indirect_keys():
    """Texte, die über Variablen in t() gehen: Schneide-Modi, Standardrollen, Titel der Etikettenarten."""
    out = {}
    for d, where in ((service.CUT_SHORT, "service.CUT_SHORT"), (service.CUT_TEXT, "service.CUT_TEXT")):
        for v in d.values():
            out[v] = where
    for label, _ in config.CUT_MODES.values():
        out[label] = "config.CUT_MODES"
    for m in config.DEFAULTS["media"]:
        out[m["name"]] = "config.DEFAULTS"
    out["Unbekanntes Etikett"] = "detect.classify"
    out["Paketetikett"] = "pipeline.carrier_from_codes"
    for _, title, _, _ in detect.KINDS:
        out[title] = "detect.KINDS"
    return out


def fields(s):
    return sorted(f for _, f, _, _ in string.Formatter().parse(s) if f)


if __name__ == "__main__":
    py, py_problems = python_keys()
    js, js_bad = js_keys()
    indirect = indirect_keys()
    used = {**indirect, **js, **py}
    # Marken- und Produktnamen bleiben, wie sie sind: kein Eintrag nötig
    same = {"Internetmarke", "DHL Retoure", "DHL Warenpost", "DHL Paket", "UPS", "Hermes", "GLS", "DPD", "offline",
            "Status", "Original", "Updates"}
    missing = {k: w for k, w in used.items() if k not in EN and k not in same}
    if "--liste" in sys.argv:
        for k, w in sorted(missing.items(), key=lambda x: x[1]):
            print(f"{w:28} {k!r}")
        sys.exit(0)
    assert not py_problems, py_problems
    assert not js_bad, f"app.js: t() ohne feste Zeichenkette in Zeile {js_bad}"
    assert not missing, "ohne englische Fassung:\n" + "\n".join(f"  {w}: {k!r}" for k, w in sorted(missing.items()))
    stale = sorted(k for k in EN if k not in used)
    assert not stale, f"im Katalog, aber nirgends benutzt: {stale}"
    for k, v in EN.items():
        assert fields(k) == fields(v), f"Platzhalter verschieden: {k!r} -> {v!r}"
        assert '"' not in v, f"gerade Anführungszeichen (brechen HTML-Attribute): {v!r}"
        assert v.strip() and (v == v.strip()) == (k == k.strip()), f"Leerraum am Rand anders als im Deutschen: {v!r}"
        assert ("<b>" in k) == ("<b>" in v), f"Hervorhebung fehlt: {k!r}"
    print(f"Katalog: {len(EN)} Texte, benutzt {len(used)} (Python {len(py)}, Oberfläche {len(js)}), "
          f"Platzhalter gleich ok")

    # Sprache: Einstellung, Erkennung, Übersetzen samt Platzhaltern
    assert i18n.resolve("de") == "de" and i18n.resolve("en") == "en"
    assert i18n.resolve("auto") in i18n.LANGS and i18n.resolve("xx") in i18n.LANGS and i18n.resolve(None) in i18n.LANGS
    if sys.platform != "win32":
        old = {k: os.environ.pop(k, None) for k in ("LC_ALL", "LC_MESSAGES", "LANG")}
        for code, want in (("de_AT.UTF-8", "de"), ("de_CH.UTF-8", "de"), ("fr_CH.UTF-8", "en"), ("C", "en")):
            os.environ["LANG"] = code
            assert i18n.detect() == want, (code, i18n.detect())
        for k, v in old.items():
            os.environ.pop(k, None)
            if v is not None:
                os.environ[k] = v
    assert i18n.current() == "de" and i18n.t("Liste geleert") == "Liste geleert"
    i18n.set_language("en")
    assert i18n.t("Liste geleert") == EN["Liste geleert"]
    assert i18n.tn(1, "{n} Etikett gedruckt", "{n} Etiketten gedruckt") == EN["{n} Etikett gedruckt"].format(n=1)
    assert "7" in i18n.tn(7, "{n} Etikett gedruckt", "{n} Etiketten gedruckt")
    assert i18n.t("gibt es nicht im Katalog {x}", x=1) == "gibt es nicht im Katalog 1"     # bleibt deutsch
    assert i18n.t("{text} – zum Nachdruck anhaken.", text="X").startswith("X – ")             # Platzhalter „text“
    assert i18n.note("warn", "Fußzeile „{text}“ weggelassen – mehr Platz fürs Etikett", text="Y").kind == "warn"
    n = i18n.note("info", "Etikett wird auf {pct} verkleinert", pct=i18n.percent(0.94))
    assert isinstance(n, str) and n.kind == "info" and "94%" in n, n
    when = datetime(2026, 12, 1, 9, 5)
    assert i18n.date_time(when) == "1 Dec 2026, 09:05" and i18n.short_time(when, when.date()) == "09:05"
    assert i18n.short_time(when, datetime(2026, 12, 16).date()) == "1 Dec, 09:05"
    assert i18n.catalog()["lang"] == "en" and i18n.catalog()["texts"] is EN
    i18n.set_language("de")
    assert i18n.date_time(when) == "01.12.2026 09:05" and i18n.short_time(when, datetime(2026, 12, 16).date()) == \
        "01.12. 09:05" and i18n.percent(0.94) == "94 %" and i18n.catalog() == {"lang": "de", "texts": {}}
    print("Sprache: Einstellung, Erkennung, Übersetzen, Einzahl/Mehrzahl, Datum, Prozent ok")

    # Wahl im Setup: Sprache nur festhalten, wenn sie nicht die von Windows ist. „vorher“: Stand der config.json –
    # die bleibt beim Deinstallieren stehen; installer.json schreibt das Setup nur bei einer neuen Installation.
    other = "en" if i18n.detect() == "de" else "de"
    for before, lang, want in (("auto", i18n.detect(), "auto"), ("auto", other, other),
                               (other, i18n.detect(), "auto"),     # neu installiert, jetzt in der Sprache von Windows
                               ("auto", "xx", "auto"), (other, "xx", other), (other, None, other)):
        os.makedirs(config.APPDATA, exist_ok=True)
        with open(config.INSTALLER_PATH, "w", encoding="utf-8") as f:
            json.dump({"updates": "aus", **({"language": lang} if lang else {})}, f)
        cfg = config.load()
        cfg["language"] = before
        assert config.apply_installer_choice(cfg) and not os.path.exists(config.INSTALLER_PATH)
        assert cfg["updates"] == "aus" and cfg["language"] == want, (before, lang, cfg["language"])
        assert config.load()["language"] == want, (before, lang)
    os.remove(config.CONFIG_PATH)
    print("Setup-Sprache: gleich wie Windows = automatisch (auch nach Neuinstallation), sonst übernommen ok")

    # Standardnamen der Rollen folgen der Sprache, eigene Namen bleiben
    cfg = config.load()
    cfg["media"] = [dict(cfg["media"][0]), dict(cfg["media"][1], name="Meine Rolle")]
    i18n.set_language("en")
    names = [m.name for m in config.media_list(cfg, query_driver=False)]
    assert names == [EN["Paket 102x152"], "Meine Rolle"], names
    i18n.set_language("de")
    assert [m.name for m in config.media_list(cfg, query_driver=False)][0] == "Paket 102x152"
    print("Rollennamen: Standard übersetzt, eigene bleiben ok")
    print("ALLE PRUEFUNGEN OK")
