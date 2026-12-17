# Änderungen

Format: [Keep a Changelog](https://keepachangelog.com/de/), Versionen nach [SemVer](https://semver.org/lang/de/).

## [0.5.1] – 2026-12-17

### Behoben
- **Lange, flache Strichcodes auf verkleinerten Etiketten:** Quer liegende Retourenscheine aus Händlerportalen
  (DHL Retoure, 180 × 101 mm) tragen die Kundenreferenz als langen Code 128 fast über die ganze Breite. Auf der
  Paketrolle wird so ein Etikett auf gut 80 % verkleinert; die Striche wären dann nur 1,6 Druckpunkte breit und
  ungleichmäßig, Labeldrop meldete „Code NICHT lesbar“. Passt ein Code innerhalb des Etiketts in keiner ganzen
  Punktbreite, darf er jetzt in den freien weißen Rand der Rolle hinausragen und wird dort in voller Größe gedruckt.
  Etiketten, deren Codes schon passten, bleiben unverändert.

### Entwicklung
- `tests/synth.py` baut einen solchen Retourenschein mit erfundenen Daten nach; `tests/test_synth.py` prüft, dass
  alle vier Codes im Druckbild lesbar sind.

## [0.5.0] – 2026-12-17

Etikettomat heißt jetzt **Labeldrop**.

### Neu
- **Umzug beim Update:** Labeldrop übernimmt von Etikettomat Einstellungen, Archiv, Verlauf, Doppeldruck-Schutz und
  Protokoll und passt gespeicherte Pfade an – „Zuletzt gedruckt“ zeigt weiter auf die archivierten Etiketten. Das
  Programm zieht nach `%LOCALAPPDATA%\Programs\Labeldrop` um (ein selbst gewählter Ordner bleibt), Startmenü,
  Desktop-Symbol, Autostart und „Senden an“ heißen danach Labeldrop. Der erste Start meldet „Etikettomat heißt
  jetzt Labeldrop“.
- **Der alte Drucker druckt weiter:** „Versandetikett (Etikettomat)“ funktioniert nach dem Update wie bisher.
  Umbenennen in „Versandetikett (Labeldrop)“ braucht Administratorrechte, deshalb nicht beim stillen Update, sondern
  per Klick in den Einstellungen – oder gleich im Setup, wenn man es von Hand startet.
- **Neues Setup:** Willkommensseite mit Logo, Lizenz zum Lesen (GNU AGPL – zum Benutzen muss man nichts
  akzeptieren), Zielordner wählbar und immer sichtbar, Deutsch oder Englisch je nach Windows-Sprache, hell oder
  dunkel wie Windows (mit Logo in beiden), knappe Zusammenfassung vor der Installation, Abschlussseite mit
  „Labeldrop starten“.
- **Updates im Setup wählbar:** „Automatisch nach Updates suchen und sie installieren“ mit kurzem
  Datenschutzhinweis – was dabei übertragen wird (nur IP-Adresse und Programmversion). Die Wahl landet in den
  Einstellungen.
- **Deutsch und Englisch:** Labeldrop spricht jetzt auch Englisch – Fenster, Meldungen, Infobereich-Menü und
  Notfall-Oberfläche. Voreingestellt ist die Anzeigesprache von Windows: jedes Deutsch (Deutschland, Österreich,
  Schweiz …) ergibt Deutsch, jede andere Sprache Englisch. Umschalten unter *Einstellungen → Darstellung → Sprache*,
  sofort und ohne Neustart. Wer das Setup bewusst in der anderen Sprache durchklickt, bekommt Labeldrop in dieser.
- **„Zuletzt gedruckt“ als Mosaik:** kleine Bilder der gedruckten Etiketten statt Zeilen wie „1 × Internetmarke ·
  Bogen“. Ein Klick zeigt den Druck groß mit allen Etiketten und ihren Titeln; mit den Pfeiltasten durch die
  Drucke blättern, von dort nachdrucken. Fehlt ein Archivbild (Aufbewahrungsfrist), steht das dabei.
- **Fenster passend zum Bildschirm:** Labeldrop öffnet sich höchstens so groß wie 94 % des Arbeitsbereichs auf dem
  Monitor mit dem Mauszeiger und mittig darauf – auch bei 125 oder 150 % Skalierung und auf kleinen
  Notebook-Bildschirmen. Bisher stellte Windows das Fenster gestaffelt hin, auf kleinen Bildschirmen ragte es dann
  rechts und unten hinaus. Bei wenig Höhe werden Kopf- und Fußleiste kompakter.

### Geändert
- „Senden an“ heißt jetzt einfach „Labeldrop“.
- „Briefmarke passt nicht 1:1 auf die Rolle“ erscheint als Warnung (gelb) statt als grauer Hinweis.
- Ein Update ersetzt den Ordner `_internal` vollständig – keine Reste alter Bibliotheken mehr.

### Hinweis
- Ein an die Taskleiste angeheftetes Etikettomat-Symbol zeigt nach dem Update ins Leere – Labeldrop einfach neu
  anheften.

### Entwicklung
- Der Installationstest auf GitHub spielt zusätzlich Labeldrop über das veröffentlichte Etikettomat – unter Windows
  Server 2025 über 0.4.1, unter 2022 über 0.4.0 –, so wie es das Auto-Update tut: Umzug der Daten, Druckauftrag
  auf den alten Drucker, Umbenennen, Deinstallation.
- Neuer Test `tests/test_migrate.py` (Umzug, belegte Dateien, nichts überschreiben, Druckerabgleich, Setup-Wahl).
- Neuer Test `tests/test_i18n.py`: Jeder Text aus Code und Oberfläche hat eine englische Fassung mit denselben
  Platzhaltern, der Katalog enthält nichts Unbenutztes; dazu Spracherkennung, Setup-Sprache (auch bei einer
  Neuinstallation, nach der die alte `config.json` noch da ist), Datum und Prozent. Der Installationstest
  installiert auf Deutsch auf einem englischen Windows und prüft, dass Labeldrop Deutsch bleibt.
- Neuer Test `tests/test_fenster.py`: Fenstergröße zum Arbeitsbereich und Lage mittig darauf, auch mit einem
  echten (unsichtbaren) Fenster. Die Setup-Bilder prüfen, dass das Programmfenster ganz im Arbeitsbereich liegt.
- Installationstest: Hält Windows Server 2025 den Anschluss des alten Druckers nach einem Druckauftrag länger fest,
  ist das eine Warnung statt eines Fehlers – nur wenn `drucker.ps1` es versucht hat, kein Drucker ihn benutzt und
  ein Neustart der Warteschlange ihn freigibt.
- Jeder Windows-Build klickt den Setup-Assistenten einmal auf Deutsch (hell) und auf Englisch (dunkel) durch und
  fotografiert jede Seite (`packaging/setupbilder.ps1`); die Release-Probe bringt die Bilder mit.
- `drucker.ps1` entfernt den Anschluss des alten Druckers auch dann, wenn `Remove-PrinterPort` scheitert (gleich
  nach dem Löschen des Druckers oft, unter Windows Server 2025 auch minutenlang): direkt beim Anschlussmonitor, wie
  „Anschluss löschen“ in den Druckereigenschaften. Hält der Spooler
  ihn noch fest, räumt es im Hintergrund weiter auf (bis 5 Minuten). Einrichten und Entfernen scheitern daran nicht
  mehr; was nicht klappt, steht samt Fehlercodes in `%LOCALAPPDATA%\Labeldrop\drucker.log`. Neuer Test
  `tests/test_drucker.py` (Attrappen, fasst keinen echten Drucker an).
- Neue Bildschirmfotos im README (mit Mosaik und englischer Oberfläche). `tests/webui_snapshot.py` erzeugt genau
  diese Bilder, fotografiert das Fenster auch verdeckt und übernimmt nichts aus dem Download-Ordner.

## [0.4.1] – 2026-12-16

Etikettomat heißt künftig **Labeldrop** – der Name funktioniert auch außerhalb Deutschlands. Diese Version ist der
Übergang: Sie holt ihre Updates schon von der neuen Adresse (git.fastm.de/Max/Labeldrop, die alte leitet weiter) und
nimmt Updates unter beiden Namen an. Umbenannt wird das Programm selbst mit 0.5.0.

### Neu
- **Gebaut und getestet auf frischem Windows:** Jede Version entsteht auf GitHub Actions unter Windows Server 2025
  und wird auf Windows Server 2022 und 2025 wirklich installiert, als Update darübergespielt und deinstalliert –
  Desktop-Symbol, Autostart, „Senden an“, Drucker, WebView2 und Selbsttest der installierten EXE inklusive. Jedes
  Setup hat einen öffentlich prüfbaren Herkunftsnachweis (`gh attestation verify`), die Release-Seite verlinkt das
  Build-Protokoll.
- **Signiert im Home-Lab:** Setup und `update.json` signiert der Release-Runner auf git.fastm.de mit einem eigenen
  Release-Schlüssel (`labeldrop-release`, steht in `allowed_signers`), der nur dort liegt. Etikettomat vertraut
  ab dieser Version beiden Schlüsseln; dieses eine Update ist zusätzlich mit dem bisherigen Schlüssel
  gegengezeichnet, damit 0.4.0 es annimmt.

### Behoben
- **Setup aus PowerShell 7 oder winget gestartet:** Windows PowerShell erbte dann den Modulpfad von PowerShell 7 und
  konnte dessen Module nicht laden – die Signaturprüfung des WebView2-Installers meldete „nicht von Microsoft“, das
  Beenden einer laufenden Fassung und das Einrichten des Druckers konnten scheitern. Setup, Deinstallation und
  „Drucker einrichten“ starten PowerShell jetzt nur mit den Windows-eigenen Modulen.

### Entwicklung
- Neuer Entwicklungs-PC in einem Schritt: `tools\einrichten.ps1` (Python, Pakete, Git mit Signatur, Test-Etiketten,
  Tests). Bauen muss der PC nicht mehr; `tools\release.py` prüft, testet, setzt den Tag und wartet auf die Runner.
  Notweg ohne Runner: `--lokal`.
- Die echten Test-Etiketten liegen in einem privaten Repository; der Home-Lab-Runner testet bei jedem Push damit,
  das öffentliche Protokoll zeigt von diesen Tests nur das Ergebnis.

## [0.4.0] – 2026-12-12

### Neu
- **Setup** (`Etikettomat-Setup-0.4.0.exe`): installiert pro Benutzer ohne Administratorrechte nach
  `%LOCALAPPDATA%\Programs\Etikettomat` – ohne Python, Git oder Kommandozeile. Wählbar: Desktop-Symbol, Start im
  Hintergrund beim Anmelden, Drucker „Versandetikett (Etikettomat)“. Startmenü und „Senden an“ kommen immer dazu.
  Deinstallieren über die Windows-Einstellungen, auf Wunsch samt Einstellungen und Archiv. Fehlt die Microsoft
  Edge WebView2 Runtime (manche Windows-10-PCs), lädt das Setup Microsofts Installer, prüft dessen Signatur und
  richtet sie mit ein.
- **Setup signiert:** Neben dem Setup liegt eine SSH-Signatur (`.sig`) – derselbe Schlüssel wie bei Commits, Tags
  und Updates, öffentlicher Teil in `allowed_signers`. Prüfbar mit dem `ssh-keygen` von Windows (README,
  „Echtheit prüfen“).
- **Andere Etikettendrucker:** Die Auflösung kommt aus dem Treiber (z. B. 300 dpi statt fest 203 dpi) und steht in
  den Einstellungen. Beim Druckerwechsel übernehmen Rollen, deren Format der neue Treiber nicht kennt, sein gleich
  großes Format (z. B. „4.00x6.00in“ für 102×152 mm); zurück beim vorigen Drucker gelten wieder dessen Formate.
- **Automatische Updates:** Etikettomat fragt kurz nach dem Start und dann alle 6 Stunden bei git.fastm.de nach
  einer neuen Version, lädt sie im Hintergrund und installiert sie still, sobald das Fenster geschlossen und die
  Liste leer ist (oder sofort per „Jetzt installieren“). Danach startet es von selbst neu und meldet „Aktualisiert
  auf …“. Updates sind mit dem SSH-Schlüssel des Herausgebers signiert; Etikettomat prüft Signatur, Version (nie
  älter) und Prüfsumme, bevor es etwas ausführt. Einstellungen → Updates: Automatisch / Nur melden / Aus,
  „Jetzt suchen“; im Infobereich-Menü „Nach Updates suchen“.
- Hinweisbalken über der Liste, wenn ein Update bereitliegt („Was ist neu?“, „Jetzt installieren“).
- **Freie Software** unter der GNU AGPL 3.0. In den Einstellungen: Lizenz, Quellcode, Fehler melden. Das Setup legt
  die Lizenztexte aller mitgelieferten Bibliotheken bei (`THIRD-PARTY-NOTICES.txt`).
- „Jetzt einrichten“ in den Einstellungen, wenn der Drucker „Versandetikett (Etikettomat)“ fehlt.
- Selbsttest der fertigen EXE (`Etikettomat.exe --selbsttest <Datei>`), läuft bei jedem Build.
- Werkzeuge zum Bauen und Veröffentlichen: `tools/build.py`, `tools/release.py`, `tools/update_testserver.py`;
  Ablauf in `docs/RELEASE.md`.
- **Tests bei jedem Push** (Gitea Actions, Linux): synthetische Etiketten (`tests/synth.py`) prüfen Erkennung,
  Druckbild und Ablauf ohne persönliche Daten. `tests/run_all.py` startet alle Tests; vor jedem Release mit
  `--streng`, dann laufen auch die Tests mit echten Etiketten.

### Geändert
- README für Nutzer neu gegliedert: Herunterladen und Installieren zuerst, Entwicklung danach.
- Der Autostart startet im Setup-Betrieb `Etikettomat.exe --tray` statt `pythonw.exe Etikettomat.pyw`.

### Behoben
- Liefen zwei pywebview-Programme gleichzeitig (z. B. zwei Etikettomat-Fassungen), konnte ein Fenster die
  Oberfläche des anderen zeigen: Beide nutzten Port 42001. Jetzt bekommt jedes Fenster einen freien Port.
- Neu aufgebaute Strichcodes: Über oder unter dem Code blieb manchmal eine gestrichelte Linie aus Resten der alten
  Striche stehen (eine Druckzeile, mitten in der Ruhezone). Betraf u. a. DHL-, DPD- und CN22-Etiketten.
- Signierte Versions-Tags verloren die Zwischenüberschriften der Release-Notes („### Neu“).

### Hinweise
- Wer bisher aus dem Quellordner (`install.ps1`) arbeitet, kann das weiter tun; dort meldet Etikettomat neue
  Versionen nur. Das Setup übernimmt eine solche Einrichtung: Es beendet die laufende Fassung und ersetzt ihre
  Verknüpfungen; Einstellungen, Archiv und Drucker bleiben.
- SmartScreen warnt beim ersten Herunterladen des Setups (keine kostenpflichtige Code-Signatur):
  „Weitere Informationen“ → „Trotzdem ausführen“.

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
