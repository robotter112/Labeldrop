# Architektur, Entscheidungen, Fallstricke

Stand 0.2.0. Gedacht für „in einem Jahr wieder reinkommen“: warum etwas so ist, wie es ist.

## Grundsätze

1. **Etiketten nie umbauen.** Zuschneiden, drehen, gleichmäßig skalieren – ja. Elemente verschieben, Leerraum
   herausschneiden, Teile weglassen – nein (Ausnahme: reine Herkunftsvermerke am Rand, s. u.). Scanner und
   Mitarbeiter der Versanddienste erwarten das Original-Layout.
2. **Briefmarken (Internetmarke) ab Werk 1:1, nie verkleinert.** AGB der Deutschen Post (Stand 08.08.2025):
   veränderte Marken sind vertragswidrig, die Druck-FAQ verlangt „Tatsächliche Größe“; Mindestauflösung laut
   AGB § 5 (3) 300 dpi – der TD-4210D hat 203 dpi (bekannte Grenze). Seit 0.3.0 lässt sich in den Einstellungen
   bewusst vergrößern (`stamp_scale`, 100–115 %, gleichmäßig, begrenzt durch die Rolle – 100×50: Einzelmarke
   ca. 117 %, Einschreiben-Bogenmarke ca. 107 %). Der DataMatrix (26×26 Module à 0,42 mm, im PDF ein
   129-px-Rasterbild) hat bei 100 % 3,4 und bei 110 % 3,7 Druckpunkte je Modul; ganzzahlig (4) erst bei 118 %.
   Kein Neuaufbau der Codes bei Marken – der Gegencheck muss grün sein.
3. **Jeder gedruckte Code wird gegengelesen** (Original hochaufgelöst ↔ fertiges 1-Bit-Druckbild). Rot in der
   Oberfläche = nicht blind drucken.
4. **Nichts geht ins Netz.** Alles läuft lokal; die Oberfläche lädt keine externen Schriften/Skripte.

## Ablauf

`detect.analyze()` → `Label` (Seite, Ausschnitt oder eingebettetes Bild, Art, Kategorie, Leserichtung)
→ `render.plan()` (Rolle, Drehung, Maßstab) → `render.render()` (1-Bit-Bild in Rollengröße, 203 dpi, ohne
Kantenglättung) → `barcodes.rebuild()` → `verify.check()` → `printer.print_images()`.

### Erkennung (`detect.py`)
- Seite ≤ ca. 110×215 mm → ganze Seite ist das Etikett (Weißrand weg).
- Dominantes eingebettetes Bild → Browser-Ausdruck (Amazon: 1800×1200 px = 4×6" @ 300 dpi).
- Ganzseitiges Bild → Bildzerlegung (Zusammenhangskomponenten, Strichcode-Zeilen-Test, Beileger mit weniger
  Codes fallen weg).
- Internetmarke auf großem Bogen → je DataMatrix eine Marke.
- Sonst Vektor: Bereiche aus Schnittlinien (auch gestrichelt), Bewertung über Barcodes/Schlüsselwörter
  (Anleitungstexte zählen negativ), sonst Inhalts-Cluster.
- DHL-Fußzeile: Textblöcke, die nur aus Vermerken wie `Retoure@…`, `…@DHL…`, `Common Label…`, `A4` bestehen und
  am unteren Rand (Leserichtung) stehen, zählen nicht zur Etikettgröße.
- Internetmarke wird an `creator = Deutsche Post AG` erkannt (gilt auch für Vorschau-/MUSTER-PDFs).

### Barcode-Neuaufbau (`barcodes.py`)
Beim Verkleinern bzw. 300→203 dpi landen Strichkanten zwischen Druckpunkten (2 oder 3 Punkte …) – für Scanner
kritisch (Amazon-Identcode war ohne Neuaufbau unlesbar). Jeder lineare Code wird im 4-fach-Bild vermessen
(Strich/Lücke klassifiziert: ITF schmal/breit, Code 128 Module 1–4) und mit ganzzahligen Punktbreiten neu
gezeichnet. Größte Breite zuerst, höchstens Originalbreite, nur wenn er im Etikett ±1,5 mm bleibt und 10 Module
Ruhezone frei sind; notfalls um wenige mm verschoben. Ergebnis wird von `verify` geprüft; ist der Neuaufbau
schlechter lesbar, wird er verworfen. 2D-Codes werden nicht angefasst.

## Doppeldruck-Schutz (`dedupe.py`)

Fingerabdruck eines Etiketts = die Codes, die `verify.py` **im Original** liest ([(Format, Text)]). Bis 0.2.0 war es
der SHA-1 der Datei. Das schlug fehl, sobald derselbe Schein mit anderen Bytes kam (erneuter Download, virtueller
Drucker). Den Dateinamen haben wir nie verglichen, er taugt auch nicht dafür (eBay: immer `document.pdf`).

Regeln, neues Etikett A gegen jedes gedruckte B (neueste zuerst, bester Treffer gewinnt):

| Regel | Beispiel | Ergebnis |
|---|---|---|
| gemeinsame Sendungsnummer | eBay-Schein erneut geladen: Identcode + Leitcode gleich, Matrixcode-Signatur neu | schon gedruckt |
| beide haben Sendungsnummern, keine gemeinsam | zwei Amazon-Retouren: Leitcode (= Lager) gleich; zwei Retouren an denselben Händler: 2 von 4 Codes gleich | **neu** |
| alle Codes gleich | Internetmarke (ein Matrixcode je Marke), DPD | schon gedruckt |
| Teilmenge, ≥ 2 gemeinsam, keiner widerspricht | Amazon über den virtuellen Drucker (Identcode fehlt) | schon gedruckt |
| keine Codes | Beileger, Formulare | gleiche Datei (SHA-1) + gleiche Position |

Sendungsnummern (`shipment_ids`): ITF **12-stellig** mit DHL-Prüfziffer (Identcode; der 14-stellige Leitcode
kodiert nur die Zieladresse), Feld 2 des DHL-Matrixcodes `DHL1001#…`, `JJD…`, SSCC `(00)340434…`, UPS `1Z…`.
Bekannte Grenze: Fehlt bei einem neuen Etikett die Sendungsnummer (unlesbar) und bleiben nur Routing-Codes,
die zufällig mit einem früheren Etikett übereinstimmen (≥ 2), meldet es fälschlich „schon gedruckt“. Das ist
harmlos, denn das Etikett wird nur nicht angehakt.

Speicher `gedruckt.json`, Format 2: `{"version": 2, "etiketten": [{zeit, titel, datei, hash, nr, codes}],
"dateien": {sha1: zeit}}`, höchstens 5000 Etiketten. `dateien` = Altbestand bis 0.2.0. Beim Umstieg werden die
Codes aus den Druckbildern im Archiv nachgelesen (`verlauf.json` → `pngs`). Beide Oberflächen (Web und Tk) nutzen
dieselbe Klasse.

## Drucker (Brother TD-4210D)

- 203 dpi, nicht bedruckbarer Rand laut Treiber 1,5 mm seitlich / 3 mm oben-unten (`printer.device_info`).
- Papierformate im Treiber (RawKind): „RD 102mm x 152mm“ = 420, „100 x 50 mm“ = 518 (benutzerdefiniert,
  kann auf anderen PCs anders sein → über den Namen aufgelöst).
- Druck per GDI: Bild 1:1 in Gerätepunkten, um den physischen Rand verschoben.
- **Schneiden:** Print Schema des Treibers bietet `brpsk:JobRollCutSheet` + Parameter `brpsk:JobCutSheetCount`
  („Schnitt nach jedem N.“) und `psk:JobRollCutAtEndOfJob`. `printticket.py` baut ein PrintTicket, lässt es von
  `prntvpt.dll` in eine DEVMODE umwandeln und übernimmt deren Treiberteil. Verifiziert an den Treiberdaten
  (Trockenlauf): `ESC i M` (Auto-Schnitt an/aus), `ESC i A n` (alle n), `ESC i K` Bit 3 (Schnitt am Ende).
- Trockenlauf: `StartDoc` mit Ausgabedatei → der Treiber schreibt seine Druckdaten in eine Datei.
- Virtueller Drucker = „Microsoft Print To PDF“ auf einem lokalen Datei-Port
  `%LOCALAPPDATA%\Etikettomat\spool\drucker.pdf` (Anlegen geht ohne Adminrechte, der Ordner muss existieren).

## Oberfläche

- `webui.py` startet pywebview (WebView2/EdgeChromium, pythonnet). `Api` = alle Funktionen, die `ui/app.js`
  aufrufen darf. Python meldet Änderungen per `evaluate_js("etk.refresh()")`.
- Dateien ins Fenster ziehen: pywebview-DOM-Ereignis `drop` liefert `pywebviewFullPath`.
- Schließen versteckt das Fenster (Ereignis `closing` → `False`), Beenden nur über das Infobereich-Menü.
- Einzelinstanz über Mutex `Local\Etikettomat-SingleInstance`; ein zweiter Start legt Dateien bzw. eine
  Markierung in `spool\eingang`, die laufende Instanz übernimmt sie.

## Fallstricke

- Brother-Treiber-Anzeigenamen im Print Schema sind teils vertauscht („Aus“/„Ein“) – nur die Optionsnamen zählen.
- **Downloads und Herkunftsmarke:** Browser schreiben nach dem Download den NTFS-Datenstrom `Zone.Identifier`. Das
  setzt das Änderungsdatum der Datei neu, der Inhalt bleibt gleich. Die Überwachung (`common.Watcher`) merkt sich
  deshalb je Pfad den Inhalt (SHA-1) und meldet nur bei neuem Inhalt erneut (bis 0.2.0: doppelte Meldung).
- `pymupdf.TOOLS.set_aa_level(0)` ist global: für Messbilder (Barcode-Vermessung) kurz auf 8 und zurück.
