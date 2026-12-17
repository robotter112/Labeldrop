"""Sprache der Oberfläche: Deutsch oder Englisch.

Die Texte stehen im Code auf Deutsch und gehen durch t(); der deutsche Text ist zugleich der Schlüssel in der
englischen Übersetzung (lang_en.EN). Platzhalter in geschweiften Klammern ({n}, {name}) füllt t() mit den
benannten Werten – in beiden Sprachen gleich benannt (tests/test_i18n.py prüft das). Die Oberfläche (ui/app.js)
holt sich denselben Katalog über die Api und übersetzt genauso.

Einstellung "language": auto | de | en. Automatisch zählt die Windows-Anzeigesprache: jedes Deutsch (Deutschland,
Österreich, Schweiz, Liechtenstein, Luxemburg …) -> Deutsch, alles andere -> Englisch. So wählt auch das Setup
(LanguageDetectionMethod=uilanguage).
"""
import locale
import os
import sys

from .lang_en import EN

LANGS = ("de", "en")
SETTINGS = ("auto",) + LANGS
_lang = "de"                    # bis set_language(): Deutsch wie im Code (Tests, Kommandozeile)

MONTHS_EN = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def detect():
    """Sprache aus Windows: "de" bei deutscher Anzeigesprache, sonst "en" (auch, wenn nichts zu erkennen ist)."""
    try:
        if sys.platform == "win32":
            import ctypes
            langid = ctypes.windll.kernel32.GetUserDefaultUILanguage()
            return "de" if langid & 0x3FF == 0x07 else "en"         # LANG_GERMAN, gleich welche Region
        code = os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES") or os.environ.get("LANG") or \
            (locale.getlocale()[0] or "")
        return "de" if code.lower().startswith("de") else "en"
    except Exception:                                                 # noqa: BLE001 - dann eben Englisch
        return "en"


def resolve(setting):
    """Einstellung -> Sprache: "de"/"en" gelten wie gewählt, alles andere ("auto", fehlt, Unsinn) wie Windows."""
    return setting if setting in LANGS else detect()


def set_language(setting):
    global _lang
    _lang = resolve(setting)
    return _lang


def current():
    return _lang


def t(text, /, **values):
    """Text in der eingestellten Sprache, Platzhalter gefüllt. Fehlt eine Übersetzung, bleibt es Deutsch.
    Die Parameter vor / sind nur positionsgebunden: Platzhalter dürfen auch {text}, {kind} oder {n} heißen."""
    s = EN.get(text, text) if _lang == "en" else text
    return s.format(**values) if values else s


def tn(n, one, many, /, **values):
    """Einzahl oder Mehrzahl je nach n – {n} steht im Text: tn(3, "{n} Etikett", "{n} Etiketten")."""
    return t(one if n == 1 else many, n=n, **values)


class Note(str):
    """Hinweis zu einem Etikett: der übersetzte Text, dazu die Art für die Oberfläche – info, warn oder bad.
    Bleibt ein str, damit Protokoll, Tests und die einfache Oberfläche (app.py) ihn wie gewöhnlichen Text nehmen können."""
    kind = "warn"


def note(kind, text, /, **values):
    n = Note(t(text, **values))
    n.kind = kind
    return n


def date_time(dt):
    """16.12.2026 11:07 | 16 Dec 2026, 11:07"""
    if _lang == "en":
        return f"{dt.day} {MONTHS_EN[dt.month - 1]} {dt.year}, {dt:%H:%M}"
    return dt.strftime("%d.%m.%Y %H:%M")


def short_time(dt, today):
    """Uhrzeit, an anderen Tagen mit Datum: 11:07 | 01.12. 09:15 | 1 Dec, 09:15"""
    if dt.date() == today:
        return dt.strftime("%H:%M")
    if _lang == "en":
        return f"{dt.day} {MONTHS_EN[dt.month - 1]}, {dt:%H:%M}"
    return dt.strftime("%d.%m. %H:%M")


def percent(x):
    """0.94 -> „94 %“ (Deutsch, mit Leerzeichen) | „94%“ (Englisch)"""
    s = f"{x:.0%}"
    return s if _lang == "en" else s.replace("%", " %")


def catalog():
    """Für die Oberfläche: Sprache und – bei Englisch – die Übersetzungen."""
    return {"lang": _lang, "texts": EN if _lang == "en" else {}}
