"""Einstellungen (JSON in %APPDATA%\\Labeldrop\\config.json, fehlende Werte = Defaults)."""
import json
import os
from dataclasses import dataclass

from . import i18n

APPDATA = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "Labeldrop")
LOCALDATA = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "Labeldrop")
CONFIG_PATH = os.path.join(APPDATA, "config.json")
# Wahl im Setup (Erstinstallation): einmal übernehmen, dann löschen – das Setup kann kein JSON zusammenführen
INSTALLER_PATH = os.path.join(APPDATA, "installer.json")
INSTALLER_KEYS = {"updates": ("auto", "melden", "aus")}       # dazu "language": Sprache des Setups (s. u.)

DEFAULTS = {
    "printer": "Brother TD-4210D",
    "dpi": 203,
    # Etikettenrollen. "form" = Papierformat-Name im Brother-Treiber.
    "media": [
        {"id": "paket", "name": "Paket 102x152", "form": "RD 102mm x 152mm", "w_mm": 101.6, "h_mm": 152.4,
         "cut": "jedes"},
        {"id": "brief", "name": "Brief 100x50", "form": "100 x 50 mm", "w_mm": 100.0, "h_mm": 50.0,
         "cut": "bogen"},
    ],
    "watch_folders": [os.path.join(os.path.expanduser("~"), "Downloads")],
    "spool_folder": os.path.join(LOCALDATA, "spool"),
    "archive_folder": os.path.join(LOCALDATA, "archiv"),
    "virtual_printer": "Versandetikett (Labeldrop)",
    # Druckauftraege ueber den virtuellen Drucker sofort drucken (False = immer erst Vorschau).
    "autoprint_virtual_printer": False,
    # Paketetiketten bekannter Versanddienste bis zu diesem Faktor vergroessern
    "max_upscale": 1.5,
    # Briefmarken (Internetmarke): 1.0 = Originalgroesse, wie es die Post verlangt (AGB, Druck-FAQ).
    # Groesser nur auf ausdruecklichen Wunsch; begrenzt durch die Rolle (100x50: ca. 117 %).
    "stamp_scale": 1.0,
    # aktuell eingelegte Rolle (wird im Fenster umgestellt und gemerkt)
    "loaded_media": "paket",
    "watch_downloads": True,          # neue Versand-PDFs im Download-Ordner uebernehmen
    "accept_virtual_printer": True,   # Druckauftraege des Druckers "Versandetikett (Labeldrop)" uebernehmen
    "keep_open": True,                # Fenster nach dem Drucken offen lassen
    "dedupe": True,                   # Doppeldruck-Schutz
    "theme": "dark",                  # dark | light | system
    "archive_days": 90,               # Archiv aufbewahren (0 = fuer immer)
    "trim_dhl_footer": True,          # DHL-Fusszeile ("Retoure@GKP  A4" ...) weglassen = mehr Platz
    "threshold": 150,
    # Updates aus dem Git: auto = laden und installieren, sobald das Fenster zu ist | melden | aus
    "updates": "auto",
    "language": "auto",               # Oberfläche: auto (wie die Windows-Anzeigesprache) | de | en
}


@dataclass
class Media:
    id: str
    name: str
    form: str
    w_mm: float
    h_mm: float
    margin_x_mm: float = 1.5   # nicht bedruckbarer Rand (wird beim Start aus dem Treiber gelesen)
    margin_y_mm: float = 3.0
    cut: str = "jedes"         # Schneiden: jedes | bogen | alle5 | alle10 | nie | treiber

    @property
    def area(self):
        return self.w_mm * self.h_mm

    @property
    def printable(self):
        return self.w_mm - 2 * self.margin_x_mm, self.h_mm - 2 * self.margin_y_mm


def load():
    cfg = dict(DEFAULTS)
    try:
        with open(CONFIG_PATH, encoding="utf-8") as f:
            cfg.update(json.load(f))
    except FileNotFoundError:
        pass
    except Exception as e:  # kaputte Datei: Defaults nehmen, aber nicht still verschlucken
        print(f"[config] {CONFIG_PATH} nicht lesbar ({e}), nutze Standardwerte")
    return cfg


def apply_installer_choice(cfg):
    """Wahl aus dem Setup (installer.json) in cfg übernehmen, speichern und die Datei löschen. Erst nach dem Umzug
    von Etikettomat aufrufen (migrate.on_start): eine vorher gespeicherte config.json hielte die alte dort fest."""
    if not os.path.isfile(INSTALLER_PATH):
        return False
    try:
        with open(INSTALLER_PATH, encoding="utf-8-sig") as f:
            choice = json.load(f)
        lang = choice.pop("language", None)
        cfg.update({k: v for k, v in choice.items() if v in INSTALLER_KEYS.get(k, ())})
        # Sprache des Setups nur festhalten, wenn sie nicht die von Windows ist (Setup bewusst mit /LANG= in
        # einer anderen Sprache) – sonst „automatisch“, folgt Windows also auch später. Auch nach Deinstallieren
        # und neu Installieren: config.json bleibt dabei stehen, eine frühere Wahl gilt dann nicht mehr.
        if lang in i18n.LANGS:
            cfg["language"] = lang if lang != i18n.detect() else "auto"
        save(cfg)
        os.remove(INSTALLER_PATH)
    except Exception as e:  # noqa: BLE001 - die Wahl geht verloren, das Programm startet trotzdem
        print(f"[config] {INSTALLER_PATH} nicht übernommen ({e})")
        return False
    return True


def save(cfg):
    os.makedirs(APPDATA, exist_ok=True)
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)


_margin_cache = {}


def clear_cache():
    _margin_cache.clear()


def media_list(cfg, query_driver=True):
    """Rollen aus der Konfiguration; Raender und Aufloesung einmalig aus dem Druckertreiber ermitteln.
    Die Aufloesung des Treibers wird in cfg["dpi"] uebernommen: Andere Etikettendrucker (z. B. 300 dpi) drucken
    so ohne Handarbeit in Originalgroesse. Ohne Treiber (anderer PC, CI) bleibt der eingestellte Wert."""
    out = []
    for m in cfg["media"]:
        m = dict(m)
        m.setdefault("cut", "bogen" if m.get("id") == "brief" else "jedes")
        media = Media(**m)
        media.name = i18n.t(media.name)      # Standardnamen („Paket 102x152“) in der Sprache der Oberfläche
        key = (cfg["printer"], media.form)
        if query_driver and key not in _margin_cache:
            try:
                from . import printer
                info = printer.device_info(cfg["printer"], media.form)
                dpi = info["dpi_x"] if info["dpi_x"] == info["dpi_y"] and info["dpi_x"] >= 100 else None
                _margin_cache[key] = (info["off_x"] / info["dpi_x"] * 25.4, info["off_y"] / info["dpi_y"] * 25.4, dpi)
            except Exception as e:
                print(f"[config] Raender fuer '{media.form}' nicht lesbar ({e}) - nehme Standard")
                _margin_cache[key] = (media.margin_x_mm, media.margin_y_mm, None)
        if key in _margin_cache:
            media.margin_x_mm, media.margin_y_mm, dpi = _margin_cache[key]
            if dpi:
                cfg["dpi"] = dpi
        out.append(media)
    return out


# Schneide-Modi: Name -> (nach jedem N-ten Etikett schneiden [0 = nie dazwischen], am Ende schneiden)
CUT_MODES = {
    "jedes": ("nach jedem Etikett schneiden", (1, True)),
    "bogen": ("als Bogen (nur am Ende schneiden)", (0, True)),
    "alle5": ("alle 5 Etiketten schneiden", (5, True)),
    "alle10": ("alle 10 Etiketten schneiden", (10, True)),
    "nie": ("gar nicht schneiden", (0, False)),
    "treiber": ("wie im Druckertreiber eingestellt", None),
}
