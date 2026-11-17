# Änderungen

Format: [Keep a Changelog](https://keepachangelog.com/de/), Versionen nach [SemVer](https://semver.org/lang/de/).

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
