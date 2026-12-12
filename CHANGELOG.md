# Änderungen

Format: [Keep a Changelog](https://keepachangelog.com/de/), Versionen nach [SemVer](https://semver.org/lang/de/).

## [0.3.1] – 2026-12-12

### Neu
- Die laufende Version steht in der Kopfzeile, in den Einstellungen („Über Etikettomat“ mit Programm-,
  Einstellungs- und Datenordner) und im Menü des Infobereich-Symbols.
- „Neu starten“ in den Einstellungen und im Infobereich-Menü. Die neue Instanz wartet, bis die alte beendet ist.
- Liegt eine neuere Version auf der Platte als die laufende (z. B. nach `git pull`), erscheint ein Hinweis mit
  „Jetzt neu starten“. Ein Klick aufs Desktop-Symbol startet dann direkt die neue Version, wenn die Liste leer ist.

### Behoben
- Nach einem Update lief unbemerkt die alte Version weiter: Das Fenster zu schließen versteckt es nur, ein erneuter
  Klick aufs Desktop-Symbol holte das alte Fenster zurück.

## [0.3.0] – 2026-12-12

### Neu
- Doppeldruck-Schutz erkennt Etiketten **an ihren Codes**, nicht mehr nur an der Datei. Der Dateiname spielt
  keine Rolle (eBay- und Retourenscheine heißen oft einfach „Dokument.pdf“). Schon gedruckt ist ein Etikett bei
  gleicher Sendungsnummer (DHL-Identcode, DHL-Matrixcode, JJD/SSCC, UPS 1Z), wenn alle Codes gleich sind, oder
  wenn die Codes des einen in denen des anderen enthalten sind (mindestens 2 gemeinsam, z. B. Amazon über den
  virtuellen Drucker). So wird auch ein erneut heruntergeladener Schein erkannt, dessen Datei sich unterscheidet
  (eBay-Matrixcodes bekommen bei jedem Download eine neue Signatur).
  Ein gleicher Leitcode allein heißt nur „gleiche Zieladresse“ (alle Amazon-Retouren gehen an dasselbe Lager)
  und gilt nicht als doppelt.
- Der Hinweis auf der Karte nennt Datum, Grund und das frühere Etikett, z. B. „Schon gedruckt am 11.12.2026
  21:46 – gleiche Sendungsnummer … („DHL Paket“, document.pdf)“.
- „Schon in der Liste“ wird ebenfalls je Etikett an den Codes erkannt.
- Briefmarken (Internetmarke) lassen sich in den Einstellungen bewusst vergrößern (100–115 %, gleichmäßig,
  begrenzt durch die Rolle), damit der Platz auf 100×50 genutzt wird. Ab Werk bleibt es bei Originalgröße, wie
  es die Post verlangt; vergrößerte Marken tragen einen Hinweis auf der Karte. Der Matrixcode wird weiterhin bei
  jedem Druck gegengelesen (alle vorhandenen Marken bei 105/110/115 % lesbar).

### Geändert
- `gedruckt.json` hat jetzt Format 2 (je Etikett: Codes, Titel, Datei, Zeit). Beim ersten Start werden die Codes
  der archivierten Druckbilder nachgelesen, damit auch früher Gedrucktes erkannt wird; die alten Datei-Hashes
  bleiben als Rückfall erhalten.

### Behoben
- Downloads kamen doppelt an („Schon in der Liste: document.pdf“): Der Browser schreibt nach dem Download die
  Herkunftsmarke (Zone.Identifier) an die Datei, das ändert ihr Änderungsdatum. Die Überwachung meldet eine
  Datei jetzt nur erneut, wenn sich ihr Inhalt geändert hat.
- War die Quelldatei beim Drucken schon gelöscht (z. B. Download-Ordner aufgeräumt), fehlte im Archiv auch das
  Druckbild – Nachdruck druckte dann zu wenig. Das Druckbild wird jetzt immer gesichert.

## [0.2.0] – 2026-11-17

### Neu
- Web-Oberfläche (WebView2 über pywebview): Dark/Light, Gruppen je Rolle,
  Lupe mit Barcode-Details, Mülleimer mit Rückgängig, Sortieren per Ziehen/Pfeilen, Rollenwechsel-Dialog,
  „Zuletzt gedruckt“ mit Nachdruck aus dem Archiv, Einstellungsseite.
- Schneidemesser pro Druck steuerbar (Jedes / Bogen / Alle 5 / Alle 10 / Nie) über das Windows-PrintTicket;
  überschreibt die Treiber-Voreinstellung nur für den jeweiligen Auftrag. Schnitttest in den Einstellungen.
- DHL-Herkunftsvermerke am unteren Rand („Retoure@GKP · A4“, „Common Label …@DHL Business Portal“) werden
  weggelassen → DHL-Retoure 81 % statt 73 %.
- Strichcodes in verkleinerten Labels werden, wo Platz und Ruhezone reichen, in Originalbreite gesetzt.
- Logik als eigener Baustein `service.py` (testbar ohne Oberfläche), Verlauf `verlauf.json`.
- Etiketten ohne Versanddienst und ohne Barcodes (z. B. Beileger-Formulare) werden nicht automatisch angehakt.

### Geändert
- Fenster bleibt nach dem Drucken offen (einstellbar).
- Tk-Oberfläche bleibt als Notfall (`--tk`, automatischer Rückfall, wenn WebView2 nicht startet).

## [0.1.0] – 2026-11-17

### Neu
- Erkennung und Zuschnitt: DHL Paket/Retoure (A4), Amazon-Rücksendung (Browser-Ausdruck), Internetmarke
  (Einzelseiten und Markenbögen), DPD/GLS/Hermes/UPS-Muster, ganzseitige Scans mit mehreren Etiketten, Bilddateien.
- Rollenwahl (Paket 102×152 / Brief 100×50), Ränder aus dem Treiber, Vergrößern bis 150 %, Briefmarken immer 1:1.
- Barcode-Neuaufbau auf ganzzahlige Druckpunkte + Gegencheck aller Codes (zxing-cpp).
- Druck über den Brother-Treiber (GDI) mit Treiber-Papierformat, Trockenlauf in Datei.
- Hintergrundprogramm: Download-Ordner, virtueller Drucker „Versandetikett (Etikettomat)“, „Senden an“,
  Desktop-Symbol, Einzelinstanz, Doppeldruck-Schutz, Archiv.
