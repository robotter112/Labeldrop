# Etikettomat

Schneidet Versandetiketten aus den PDFs von DHL, Deutsche Post (Internetmarke), Amazon & Co. aus und druckt sie
direkt auf den **Brother TD-4210D** – ohne Snipping-Tool, ohne P-touch Editor.

- Erkennt das Etikett auf der Seite (A4-Vorlagen, Browser-Ausdrucke, Markenbögen, ganzseitige Scans)
- wählt die Rolle (Paket 102×152 / Brief 100×50), dreht, skaliert und rendert pixelgenau in 203 dpi
- setzt Strichcodes punktgenau neu und **liest jeden Code im fertigen Druckbild gegen**
- steuert das **Schneidemesser pro Druck** (jedes Etikett / Bogen / alle N / nie)
- Sammelfenster mit Vorschau, Sortieren, Rollenwechsel-Dialog, Verlauf & Nachdruck
- **Doppeldruck-Schutz an den Codes**: erkennt schon gedruckte Etiketten an Sendungsnummer und Barcodes – egal,
  wie die Datei heißt

Versionen und Änderungen: [CHANGELOG.md](CHANGELOG.md) · Technik und Entscheidungen: [docs/ARCHITEKTUR.md](docs/ARCHITEKTUR.md)

![Etikettomat – Liste mit Schnittvorschau](docs/screenshots/liste-dunkel.png)

| Lupe mit Barcode-Prüfung | Rollenwechsel beim Drucken |
|---|---|
| ![Lupe](docs/screenshots/lupe.png) | ![Rollenwechsel](docs/screenshots/rollenwechsel.png) |
| **Einstellungen** | **Helles Design** |
| ![Einstellungen](docs/screenshots/einstellungen.png) | ![Hell](docs/screenshots/liste-hell.png) |

<sub>Bildschirmfotos mit öffentlichen Muster-Etiketten (DPD-API-Beispiele, DHL-Musterlabel, Internetmarke-Vorschau).</sub>

---

## Bedienung

**Desktop-Symbol „Etikettomat“** öffnet das Fenster (das Programm läuft ab Windows-Start im Hintergrund,
Symbol im Infobereich). Schließen versteckt nur das Fenster.

1. PDFs **ins Fenster oder aufs Desktop-Symbol ziehen** (auch viele auf einmal oder einen Ordner) –
   oder „Dateien hinzufügen“, Rechtsklick → Senden an → Etikettomat, Download, Drucker „Versandetikett (Etikettomat)“.
2. Die Etiketten erscheinen **nach Rolle gruppiert** (Paket / Brief) – genau so, wie sie gedruckt werden.
   **Lupe** = groß ansehen inkl. Barcode-Prüfung, **Mülleimer** = entfernen (mit Rückgängig),
   **Ziehen oder Pfeile** = Reihenfolge ändern (die Nummer ist die Druckreihenfolge auf dem Streifen).
3. Pro Rolle **Schneiden** wählen: *Jedes* · *Bogen* (am Stück, ein Schnitt am Ende) · *Alle 5* · *Alle 10* · *Nie*.
   Die **Schnittvorschau** zeigt, wo das Messer schneidet. Der Modus wird je Rolle gemerkt und überschreibt
   bei jedem Druck die Voreinstellung im Brother-Treiber (der Treiber selbst bleibt unverändert).
4. **Drucken (n)** – erst alles für die oben gewählte *eingelegte Rolle*, dann fragt er nach dem Rollenwechsel.
   Gedrucktes wandert nach **„Zuletzt gedruckt“** (Nachdruck aus dem Archiv möglich), das Fenster bleibt offen.

Die **Version** steht oben neben dem Namen. Nach einem Update meldet das Fenster, dass eine neuere Version bereitliegt –
„Jetzt neu starten“ (auch im Menü des Infobereich-Symbols) übernimmt sie.

**Einstellungen** (Schieberegler-Symbol oben rechts): Drucker, Rollen (Treiberformat, Schneide-Standard,
**Schnitttest** mit 2 Testetiketten), Automatik (Downloads, virtueller Drucker, Autostart, Fenster offen lassen,
Doppeldruck-Schutz), DHL-Fußzeile weglassen, Vergrößern bis 150 %, Briefmarken-Größe, Hell/Dunkel/Wie Windows, Archiv.

### Was automatisch passiert

- **Rolle:** Internetmarke/Einschreiben → *Brief 100×50* (ab Werk 1:1 wie von der Post verlangt; in den
  Einstellungen bis 115 % vergrößerbar – auf eigenes Risiko, nie verkleinert);
  Pakete → *Paket 102×152*. Pro Etikett in der Lupe umstellbar.
- **Zuschnitt:** Anleitungen, Quittungsteil, Schnittlinien und reine DHL-Herkunftsvermerke
  („Retoure@GKP · A4“, „Common Label …@DHL Business Portal“) fallen weg. **Die Anordnung des Etiketts wird nie
  verändert** – es bleibt so originalgetreu wie möglich.
- **Größe:** DHL-A4-Labels (ca. 100×180–200 mm) passen nur verkleinert (~77–83 %) auf 102×152; kleinere
  Paketetiketten bekannter Versanddienste werden bis 150 % vergrößert.
- **Barcodes:** werden mit ganzzahligen Druckpunkten neu gesetzt – in verkleinerten Labels, wo Platz ist, in der
  Originalbreite des Versanddienstes (z. B. DHL-Leitcode 0,375 mm). Inhalt und Position bleiben gleich.
- **Doppeldruck-Schutz:** schon gedruckte Etiketten werden markiert und nicht angehakt – erkannt an gleicher
  Sendungsnummer oder gleichen Codes, nicht am Dateinamen. Gleicher Leitcode allein (gleiche Zieladresse) zählt nicht.
  Details: [docs/ARCHITEKTUR.md](docs/ARCHITEKTUR.md#doppeldruck-schutz-dedupepy).
- **Archiv:** jedes gedruckte Etikett (PDF + Druckbild) in `%LOCALAPPDATA%\Etikettomat\archiv` (Aufbewahrung einstellbar).

---

## Installation (neuer PC)

**Voraussetzungen**

| Was | Hinweis |
|---|---|
| Windows 10/11 | WebView2-Laufzeit ist bei Windows 11 dabei (sonst: Microsoft „Evergreen“-Installer) |
| Python **3.13** (python.org, 64 bit) | `py -3.13` muss funktionieren |
| Git | zum Klonen |
| Brother-Treiber **TD-4210D** | Papierformate im Treiber anlegen: **„RD 102mm x 152mm“** (Standard) und **„100 x 50 mm“** (Treiber → Druckeinstellungen → Papierformat-Einstellungen). Andere Namen gehen auch – dann in den Einstellungen des Etikettomat zuordnen. |

**Schritte**

```powershell
git clone https://git.fastm.de/Max/etikettomat.git "$env:USERPROFILE\etikettomat"
cd "$env:USERPROFILE\etikettomat"
powershell -ExecutionPolicy Bypass -File install.ps1
```

`install.ps1` legt die Python-Umgebung `.venv` an (exakte Versionen aus `requirements.lock.txt`), erzeugt das Symbol,
die Verknüpfungen (Desktop, Startmenü, Autostart, „Senden an“) und den Drucker „Versandetikett (Etikettomat)“
und startet das Programm. Entfernen: `uninstall.ps1` (Programmordner, Einstellungen und Archiv bleiben).

Persönliche Daten liegen **nicht** im Repository: Einstellungen `%APPDATA%\Etikettomat\config.json`,
Archiv/Verlauf/Protokoll `%LOCALAPPDATA%\Etikettomat\`. Für einen Umzug diese beiden Ordner mitkopieren.

---

## Entwicklung

```powershell
.venv\Scripts\python.exe -m etikettomat preview <pdf...> --out vorschau   # nur Vorschaubilder, druckt nichts
.venv\Scripts\python.exe -m etikettomat print <pdf> --dry-run x.prn      # Treiberdaten in Datei statt Drucker
.venv\Scripts\python.exe -m etikettomat printer                          # Formate/Ränder aus dem Treiber
.venv\Scripts\pythonw.exe Etikettomat.pyw --tk                           # einfache Notfall-Oberfläche
$env:ETIKETTOMAT_DEBUG = "1"                                              # WebView-Entwicklertools (F12)
```

**Tests** (drucken nie wirklich – der Drucker wird abgefangen bzw. nur Vorschaubilder erzeugt):

| Test | Prüft |
|---|---|
| `tests/test_service.py` | Logik: Laden, Sortieren, Rückgängig, Rollenwechsel, Schneide-Modi, Nachdruck, Doppeldruck-Schutz (gleicher Name / andere Bytes / virtueller Drucker), Einstellungen |
| `tests/test_dedupe.py` | Doppeldruck-Regeln (Sendungsnummer, Leitcode, Teilmenge), Speichern, Umstieg vom alten `gedruckt.json` |
| `tests/test_restart.py` | Versionsanzeige, Hinweis auf neuere Version, Neustart wartet auf die alte Instanz |
| `tests/test_watcher.py` | Download-Überwachung meldet jede Datei einmal (auch wenn der Browser danach die Herkunftsmarke schreibt) |
| `tests/test_app_flow.py` | dasselbe für die Notfall-Oberfläche |
| `tests/run_samples.py` | alle Muster in `testlabels/` → `testlauf/` + Übersicht inkl. Barcode-Gegencheck |
| `tests/webui_snapshot.py <ordner> <pdf…>` | klickt die Web-Oberfläche durch und speichert Bildschirmfotos |
| `tests/contact_sheet.py testlauf` | Kontaktbogen aller Vorschaubilder |

**Git:** Repository `https://git.fastm.de/Max/etikettomat` (privat, Push per HTTPS + Gitea-Zugangstoken).
Commits und Tags werden mit dem SSH-Schlüssel des jeweiligen PCs signiert (`gpg.format=ssh`, Schlüssel im
Gitea-Konto verifiziert). Commit-Nachrichten auf Deutsch: kurze Betreffzeile, darunter *was* und *warum*.

**Release erstellen**

1. Tests laufen lassen (`test_service.py`, `test_dedupe.py`, `test_watcher.py`, `test_restart.py`, `test_app_flow.py`, `run_samples.py` –
   Ergebnis notieren).
2. Version in `etikettomat/__init__.py` erhöhen ([SemVer](https://semver.org/lang/de/): Fehlerbehebung = Patch,
   neue Funktion = Minor) und `CHANGELOG.md` ergänzen; committen.
3. **Annotierten, signierten Tag** mit Release-Notes setzen und pushen:
   `git tag -s vX.Y.Z -F release-notes.txt` → `git push origin main --follow-tags`.
   Die Notes enthalten: Zusammenfassung, Neu, Geändert, Behoben, Bekannte Grenzen, Tests, Hinweise zur Installation.
   Ansehen: `git tag -n99 vX.Y.Z` oder in Gitea unter *Tags*.

`testlabels/` ist nicht im Repository (persönliche Daten, fremde Dateien) – Herkunft siehe
[testlabels/QUELLEN.md](testlabels/QUELLEN.md). Vor jedem Commit mindestens `test_service.py` und `run_samples.py`
laufen lassen; neue Versionen in `CHANGELOG.md` und `etikettomat/__init__.py` eintragen.

**Aufbau**

```
Etikettomat.pyw          Startdatei (pythonw, ohne Konsole)
etikettomat/
  detect.py              Etikett auf der Seite finden, Art erkennen (DHL, Internetmarke, Amazon, …)
  render.py              Rolle/Drehung/Maßstab wählen, 1-Bit-Druckbild in Rollengröße
  barcodes.py            Strichcodes punktgenau neu setzen
  verify.py              Codes im Original und im Druckbild lesen und vergleichen (zxing-cpp)
  dedupe.py              Doppeldruck-Schutz: gedruckte Etiketten an ihren Codes wiedererkennen
  pipeline.py            PDF → geprüfte Druckbilder
  printer.py             GDI-Druck über den Windows-Treiber mit dessen Papierformat
  printticket.py         Schneide-Einstellungen pro Auftrag (Windows-PrintTicket)
  service.py             Liste, Rollen, Druckablauf, Verlauf, Einstellungen (ohne Oberfläche, testbar)
  webui.py + ui/         Oberfläche (WebView2 über pywebview) + Symbol im Infobereich
  common.py              Ordnerüberwachung, Einzelinstanz, Symbol
  app.py                 einfache Notfall-Oberfläche (Tk)
  config.py              Einstellungen (Standardwerte + config.json)
docs/ARCHITEKTUR.md      Entscheidungen, Druckerdetails, Fallstricke
tests/                   Tests und Diagnose-Werkzeuge
```
