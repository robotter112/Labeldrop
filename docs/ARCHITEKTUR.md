# Architektur, Entscheidungen, Fallstricke

Stand 0.5.0. Gedacht für „in einem Jahr wieder reinkommen“: warum etwas so ist, wie es ist.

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
→ `render.plan()` (Rolle, Drehung, Maßstab) → `render.render()` (1-Bit-Bild in Rollengröße und Druckerauflösung,
ohne Kantenglättung) → `barcodes.rebuild()` → `verify.check()` → `printer.print_images()`.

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
Gelöscht werden die alten Striche in ihrer tatsächlichen Ausdehnung im Druckbild – Breite *und* Höhe: Durch die
Rundung beim Verkleinern ragen sie oft eine Druckzeile über die vermessene Höhe hinaus. Vor 0.4.0 blieb diese
Zeile als gestrichelte Linie in der Ruhezone stehen (`tests/test_synth.py` prüft das).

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
  `%LOCALAPPDATA%\Labeldrop\spool\drucker.pdf` (Anlegen geht ohne Adminrechte, der Ordner muss existieren).
- **Andere Drucker:** `config.media_list` liest Rand und Auflösung je (Drucker, Format) aus dem Treiber und setzt
  `cfg["dpi"]` – gerendert wird in der Auflösung des Druckers (z. B. 300 dpi), ohne Treiber (anderer PC, CI) bleibt
  der eingestellte Wert. `print_images` bricht ab, wenn Bild und Drucker verschiedene Auflösungen haben, statt in
  falscher Größe zu drucken. Beim Druckerwechsel merkt sich `Service._match_forms` die Formate je Drucker
  (`roll_forms` in der config) und gibt jeder Rolle, deren Formatname der neue Treiber nicht kennt, das gemerkte
  oder das gleich große Treiberformat (±2 mm, gleiche Ausrichtung). Echte Treiber haben oft mehrere gleich große
  Formate (TD-4210D: „RD 102mm x 152mm“, „RD 102mm“ = Endlos, „Benutzerdefinierte Größe“) – Namen mit zwei Maßen
  gewinnen. Getestet nur mit dem TD-4210D; andere Modelle mit vorgetäuschten Treiberdaten (`test_synth.py`).

## Oberfläche

- `webui.py` startet pywebview (WebView2/EdgeChromium, pythonnet). `Api` = alle Funktionen, die `ui/app.js`
  aufrufen darf. Python meldet Änderungen per `evaluate_js("etk.refresh()")`.
- Dateien ins Fenster ziehen: pywebview-DOM-Ereignis `drop` liefert `pywebviewFullPath`.
- Schließen versteckt das Fenster (Ereignis `closing` → `False`), Beenden nur über das Infobereich-Menü.
- Einzelinstanz über Mutex `Local\Labeldrop-SingleInstance` (bis 0.4.x `Local\Etikettomat-SingleInstance`, das Setup
  prüft beide); ein zweiter Start legt Dateien bzw. eine
  Markierung in `spool\eingang`, die laufende Instanz übernimmt sie (`__fenster_zeigen__`, `__beenden__`).
- Jedes Fenster bekommt einen freien Port für pywebviews eingebauten Webserver (`free_port()`). Mit dem
  Standard 42001 zeigte ein zweites pywebview-Programm die Oberfläche des ersten: Windows lässt beide denselben
  Port öffnen.
- **Fenstergröße** (`work_area`, `fit_window`): pywebview 6.2 nimmt Breite, Höhe und Mindestgröße in logischen
  Pixeln und skaliert selbst – fragt man Windows im DPI-unbewussten Python-Prozess, bekommt man je nach Monitor
  schon skalierte oder physische Werte. Deshalb misst `work_area` selbst: Thread kurz auf
  Per-Monitor-DPI-bewusst (`SetThreadDpiAwarenessContext(-4)`), Monitor unter dem Mauszeiger, dessen Arbeitsbereich
  (ohne Taskleiste) geteilt durch seine DPI/96. `fit_window` nimmt davon höchstens 94 %, die Mindestgröße schrumpft
  mit. Kleine Höhen fängt `app.css` mit `@media (max-height: 760px)` ab.
- **Fensterlage** (`center_window`, aufgerufen aus `events.before_show`): pywebview setzt „Bildschirmmitte“
  (`CenterScreen`) erst, nachdem es das Fenster schon angelegt hat – dann wirkt es nicht mehr, und Windows stellt
  das Fenster gestaffelt hin (26, 52 … 156 px vom Rand). Auf dem 1024 × 768 großen Bildschirm des Runners ragte es
  so rechts und unten hinaus. `before_show` läuft im Fenster-Thread, nachdem das Fenster angelegt ist und bevor es
  erscheint (auch versteckt beim Start im Infobereich): Fensterrechteck, Arbeitsbereich des Bildschirms unter dem
  Mauszeiger und `SetWindowPos` stehen dort alle in denselben Koordinaten – keine DPI-Umrechnung nötig. Die
  Win32-Aufrufe gehen über eine eigene `ctypes.WinDLL("user32")`: pystray setzt auf `windll.user32.GetCursorPos`
  eine Fehlerprüfung, pywebview ruft `SetWindowPos` selbst auf – fremde `argtypes` sollen sich nicht treffen.
- **„Zuletzt gedruckt“:** `state()` liefert nur Text und Anzahl; die Bilder holt `app.js` je Eintrag nach
  (`history_preview`, klein, `history_details`, groß) – so bleibt `state()`, das bei jeder Änderung läuft, klein.
  Die Bilder sind Data-URLs aus dem Archiv, zwischengespeichert in `Service._hcache`; vorher prüft
  `_archive_image`, ob die Datei noch da ist, sonst zeigte das Mosaik nach der Aufbewahrungsfrist Bilder, die sich
  nicht mehr nachdrucken lassen.

## Sprache (`i18n.py`, `lang_en.py`)

- **Deutsch im Code, Deutsch als Schlüssel:** Jeder sichtbare Text steht auf Deutsch im Code und geht durch
  `t("…", name=wert)` bzw. `tn(n, "{n} Etikett", "{n} Etiketten")`. Der englische Katalog `EN` bildet den deutschen
  Text auf den englischen ab. Kein Schlüssel-Vokabular wie `print.button.label`: Der Code bleibt lesbar, und ein
  fehlender Eintrag fällt auf Deutsch zurück statt auf einen Schlüssel.
- **Ein Katalog für beide Seiten:** `app.js` holt ihn über `api().i18n()` (nur bei Englisch gefüllt) und hat ein
  gleich arbeitendes `t()`. `state()` meldet `lang`; ändert sie sich, übersetzt `app.js` auch die festen Texte aus
  `index.html` (`data-t`, `data-t-label`) neu.
- **`tests/test_i18n.py` sammelt die Texte selbst ein** (AST über `t`/`tn`/`note` in Python, Muster über `app.js` und
  `index.html`) und verlangt für jeden einen Eintrag mit denselben Platzhaltern – vergessene Übersetzungen fallen im
  Test auf, nicht beim Anwender. Darum stehen Texte immer als feste Zeichenkette im Aufruf, nie als f-String.
- **Parameter positionsgebunden** (`def t(text, /, **values)`): Platzhalter dürfen `{text}` heißen. Ohne `/` gab
  `note("info", "Fußzeile „{text}“ …", text=…)` einen TypeError.
- **Wann übersetzt wird:** Meldungen und Hinweise zu Etiketten beim Entstehen (sie leben nur in der Liste).
  Was gespeichert wird (Verlauf, Rollen in `config.json`), bleibt deutsch und wird erst beim Anzeigen übersetzt:
  Standardnamen der Rollen („Paket 102x152“) in `config.media_list`, Titel im Verlauf in `history_details`/`state`.
  Eigene Rollennamen bleiben, wie sie sind. Der virtuelle Drucker heißt immer „Versandetikett (Labeldrop)“ – ein
  Druckername, der sich mit der Sprache ändert, verwaiste beim Umschalten.
- **Sprache wählen:** Einstellung `language` = `auto` | `de` | `en`. `auto` folgt `GetUserDefaultUILanguage`: jede
  deutsche Variante (Primärsprache 0x07) → Deutsch, alles andere → Englisch – wie das Setup
  (`LanguageDetectionMethod=uilanguage`, Englisch als erste Sprache). Das Setup schreibt seine Sprache in
  `installer.json`; `config.apply_installer_choice` hält sie nur fest, wenn sie von der Windows-Sprache abweicht
  (`/LANG=` oder Auswahl) – sonst setzt sie `auto`, und Labeldrop folgt Windows auch nach einem Sprachwechsel.
  „Setzt“, nicht „lässt“: `installer.json` gibt es nur bei einer neuen Installation, und nach Deinstallieren steht
  die alte `config.json` noch da – ein früheres `de` gälte sonst weiter (so geschehen bei den Setup-Bildern: der
  englische Durchlauf nach dem deutschen zeigte Labeldrop auf Deutsch).

## Setup und Updates

Ablauf für Herausgeber: [RELEASE.md](RELEASE.md). Hier das Warum.

- **PyInstaller, Ordner statt Einzel-EXE** (`packaging/labeldrop.spec`): startet schneller (kein Entpacken
  nach `%TEMP%` bei jedem Start), Virenscanner schlagen seltener an, das Setup komprimiert ohnehin.
  Ausgeschlossen werden u. a. `pymupdf/layout` (ONNX-Modelle, ~50 MB) und die MuPDF-Entwicklerdateien.
- **Visual-C++-Laufzeit aus System32:** PyInstaller nimmt `MSVCP140.dll` usw. vom ersten Fund im `PATH`. Auf dem
  Entwickler-PC lag dort eine Java-8-Laufzeit mit MSVCP140 **14.16** – zxing-cpp (gebaut mit neuerer Laufzeit)
  stürzte damit beim Erzeugen eines Barcodes ab (0xC0000005, nur in der EXE). Der Bauplan tauscht die Dateien gegen
  die aus System32, `build.py` bricht unter 14.40 ab. Der Selbsttest der EXE (`selftest.py`) hat das gefunden.
- **Inno Setup, pro Benutzer** (`PrivilegesRequired=lowest`, `{autopf}` = `%LOCALAPPDATA%\Programs`): keine
  UAC-Abfrage, und das Programm kann sich selbst aktualisieren, ohne Administratorrechte. Nur der virtuelle Drucker
  braucht evtl. Adminrechte (`drucker.ps1` versucht es erst ohne, dann mit UAC). Den Anschluss eines gelöschten
  Druckers löscht `drucker.ps1` mit `Remove-PrinterPort`, und wo das scheitert (gleich nach dem Löschen des Druckers
  oft mit 0x80070709 „server or printer name is invalid“, unter Windows Server 2025 auch minutenlang), direkt beim
  Anschlussmonitor „Local Port“ (`XcvData` „DeletePort“, wie „Anschluss löschen“ in den Druckereigenschaften). Hält der Spooler ihn noch fest, räumt es nach 5 s im
  Hintergrund weiter auf (bis 5 Minuten) – ein übrig gebliebener Anschluss stört nicht und lässt Einrichten/Entfernen
  nicht scheitern. Was nicht klappt, steht samt Fehlercodes in `%LOCALAPPDATA%\Labeldrop\drucker.log`.
- **Updates über Gitea-Releases** (`updater.py`): `GET /api/v1/repos/Max/Labeldrop/releases/latest` (anonym).
  Das Release trägt `update.json` (Version, Datei, Größe, SHA-256) und `update.json.sig`. Die Signatur ist eine
  SSHSIG-Signatur (`ssh-keygen -Y sign`, Namensraum `etikettomat-update`) mit dem Git-Signaturschlüssel; geprüft
  wird sie mit einem eigenen kleinen Prüfer (`sshsig.py`, Ed25519 über `cryptography`) gegen die in
  `updater.TRUSTED_KEYS` eingebauten Schlüssel. Kein GPG, kein zusätzlicher Schlüssel, kein Code-Signing-Zertifikat.
- **Was ein Angreifer nicht kann:** ein fremdes Setup unterschieben (Signatur), eine alte Version mit bekanntem
  Fehler zurückspielen (Version steht in der signierten Datei und muss neuer sein), das Setup nach dem Prüfen
  tauschen (Hash wird direkt vor dem Start erneut geprüft) oder auf einen fremden Server umleiten (Download-Adressen
  müssen zum Update-Server gehören).
- **Wann installiert wird:** nur bei geschlossenem Fenster und leerer Liste (`may_install`), oder auf Klick. Das
  Setup läuft mit `/VERYSILENT /AUTOUPDATE=1 /STARTARGS=…`: es wartet auf das Ende von Labeldrop (Mutex), notfalls
  per `__beenden__`-Marke und zuletzt `taskkill`, installiert und startet das Programm mit denselben Argumenten
  neu (`--tray` = unsichtbar). Scheitert es, startet `DeinitializeSetup` die alte Version wieder.
- Nach dem Start vergleicht Labeldrop `last_version` in der config mit der eigenen Version und meldet
  „Aktualisiert von … auf …“.
- **Aus dem Quellordner** (`install.ps1`, nicht „frozen“) meldet der Updater nur – die Installation übernimmt dort
  `git pull` plus „Neu starten“ (0.3.1).
- **WebView2 Runtime** (`packaging/webview2.iss`): geprüft wie von Microsoft beschrieben (`pv` unter
  `HKLM\SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-…}`, sonst HKCU). Fehlt sie, lädt das Setup
  den Evergreen-Bootstrapper von Microsoft, startet ihn nur mit gültiger Microsoft-Signatur
  (`Get-AuthenticodeSignature`) und installiert still pro Benutzer – im Schritt `ssInstall`, also vor jedem
  Programmstart aus `[Run]`. Klappt das nicht, startet Labeldrop mit der Tk-Oberfläche.
- **Signatur ohne Code-Signing-Zertifikat:** Authenticode-Zertifikate, denen SmartScreen und die Intelligente
  App-Steuerung vertrauen, kosten Geld (OV/EV; Azure Artifact Signing für Einzelpersonen nur in USA/Kanada).
  Kostenlos ist nur die SignPath Foundation für Open Source – mit Antrag, einem an SignPath angebundenen
  CI-Build und der Stiftung als Herausgeber. Ein selbst ausgestelltes Zertifikat nützt auf fremden PCs nichts.
  Deshalb SSHSIG: Setup (Namensraum `file`) und `update.json` signiert, `allowed_signers` im Repository, prüfbar mit
  dem `ssh-keygen` von Windows. Folge: SmartScreen warnt beim ersten Setup aus dem Browser; Updates lädt das
  Programm selbst (ohne „Mark of the Web“), dort warnt nichts. Ab 0.4.1 signiert ein eigener Release-Schlüssel auf
  dem Runner (unten).
- **Setup-Assistent** (Inno Setup 6.6, `WizardStyle=modern dynamic`): Willkommensseite mit Bild (erzeugt
  `build.py` aus dem Programmsymbol, mehrere Größen für die Bildschirmskalierung), Lizenz als Infoseite statt
  „Ich akzeptiere“ (AGPL Abschnitt 9: zum Ausführen muss niemand zustimmen), Zielordner immer sichtbar, Sprache nach
  Windows (Englisch, wenn weder Deutsch noch Englisch). Die Update-Wahl der Erstinstallation schreibt das Setup nach
  `%APPDATA%\Labeldrop\installer.json`; Labeldrop übernimmt sie beim Start in die config und löscht die Datei. Das
  Setup kann kein JSON zusammenführen, und die config gehört dem Programm.
- **Umbenennung Etikettomat → Labeldrop (0.5.0):** dieselbe AppId, also ein normales Update. Das Setup schlägt statt
  `…\Programs\Etikettomat` den Ordner `…\Programs\Labeldrop` vor (`DefaultDir`; ein selbst gewählter Ordner bleibt)
  und räumt danach die eigenen Dateien im alten Ordner weg. Verknüpfungen: die alten löschen, die neuen so anlegen,
  wie es sie vorher gab (`HadDesktop`, `HadStartup`). Die Daten zieht das Programm selbst um (`migrate.py`), nach dem
  Mutex und vor allem anderen: Das Setup läuft beim ersten Start noch aus dem alten Update-Ordner, belegte Dateien
  ziehen beim nächsten Start nach; vorhandene Dateien werden nie überschrieben; das WebView2-Profil wird nicht
  umgezogen (nur Zwischenspeicher, ein noch laufender WebView2-Prozess hielte Teile davon fest). Der Drucker
  „Versandetikett (Etikettomat)“ schreibt weiter in den alten Spool-Ordner: Der Watcher liest den Anschluss des
  eingestellten Druckers (`printer.port_file`), `sync_printer` stellt um, sobald der neue da ist. Neu einrichten
  braucht Administratorrechte, also nie im stillen Update. Unverändert bleiben bewusst: der Update-Namensraum
  `etikettomat-update` (0.4.x prüft damit), der signierte Selbsttest-Vektor und der Zugang `etikettomat-release`.
- **Selbsttest** (`Labeldrop.exe --selbsttest <Datei>`): PDF lesen/rendern, Barcode schreiben und lesen,
  Verarbeitung eines erzeugten Etiketts, Signaturprüfung, Oberflächen-Dateien, WebView2/pythonnet, Tk, Drucker,
  Infobereich. Schreibt schrittweise und mit `faulthandler`, damit auch ein harter Absturz eine Spur hinterlässt.

## Bauen und veröffentlichen (Runner)

- **Zwei Runner, klare Rollen:** Der Runner im Home-Lab (Gitea Actions, Linux) ist die Zentrale – Tests mit echten
  Etiketten, Release-Schlüssel, Releases, Updates. Windows hat er nicht: PyInstaller baut nur für das System, auf dem
  es läuft, und Setup, WebView2 und Drucker lassen sich nur unter Windows prüfen. Deshalb bekommt ein GitHub-Spiegel
  jeden Push und baut auf frischen Windows-VMs (für öffentliche Repositorys kostenlos); er bekommt keine Secrets und
  kann nichts veröffentlichen. Ein Windows-Runner im Home-Lab hieße: Windows-VM mit Lizenz und Pflege, und kein
  frisches System für den Installationstest.
- **Signieren ohne ssh-keygen:** `sshsig.sign` baut die SSHSIG-Signatur selbst (`cryptography`). Ed25519 ist
  deterministisch – das Ergebnis ist Byte für Byte das von `ssh-keygen -Y sign` (Test). Der Schlüssel geht vom Secret
  direkt in den Speicher: keine Datei, kein Agent.
- **Zwei Schlüssel:** Der Release-Schlüssel signiert nur Setups und Updates (`allowed_signers` ohne `git`), der
  Entwickler-Schlüssel bleibt Vertrauensanker in `TRUSTED_KEYS`. Kennt die Vorversion den Release-Schlüssel nicht,
  bleibt das Release ein Entwurf, bis `release.py` `update.json` mit dem Entwickler-Schlüssel gegenzeichnet – so
  übersteht auch ein Wechsel des Release-Schlüssels, ohne dass Nutzer etwas tun müssen.
- **Was der Release-Runner glaubt:** nur dem Push-Lauf von `build.yml` für genau diesen Tag und Commit. Das
  Build-Ergebnis kommt über die GitHub-API (Prüfsumme aus der API); das GitHub-Token geht nur an die API, nicht an
  den Speicherort, auf den sie umleitet. `update.json` muss zum Setup passen, die Version zum Tag.
- **Öffentliche Protokolle:** Beide Runner-Protokolle sind öffentlich. `run_all.py --oeffentlich` zeigt von Tests mit
  echten Etiketten nur das Ergebnis; das Token für die Etiketten wird maskiert und nur über die Umgebung an Git
  gegeben (`GIT_CONFIG_*`), nie in einer URL.
- **Streng, aber passend zur Umgebung:** `tools/ci_tests.py` ruft `run_all.py --streng --erlaube …` – übersprungen
  werden darf nur, was dort nicht gehen kann (Linux: Windows-Tests; GitHub: echte Etiketten).
- **Installationstest** (`packaging/installtest.ps1`): `Start-Process -Wait` wartet in PowerShell auch auf alle
  Kindprozesse – das Setup startet Labeldrop neu, das Skript würde hängen. Deshalb `-PassThru` + `WaitForExit`.
  Den Anschluss des alten Druckers hält Windows Server 2025 nach einem Druckauftrag manchmal länger als die
  5 Minuten fest, die `drucker.ps1` im Hintergrund aufräumt (etwa jeder dritte Lauf). Das ist dann eine Warnung, kein
  Fehler – aber nur, wenn `drucker.ps1` es laut `drucker.log` versucht hat, kein Drucker den Anschluss benutzt und er
  nach einem Neustart der Warteschlange sofort geht. Ein übriger Anschluss stört Labeldrop nicht, und das nächste
  Einrichten nimmt ihn mit.
- **Actions per Commit-SHA gepinnt** (Version als Kommentar). Gitea bleibt bei checkout v4 und setup-python v5
  (node20), die der act_runner sicher ausführt.

## Tests

- `testlabels/` (echte Etiketten) liegt in einem eigenen, privaten Repository: persönliche Daten und Dateien
  Dritter. Damit trotzdem überall geprüft wird, baut `tests/synth.py` Etiketten nach, die echten im Aufbau gleichen – Strich- und Matrixcodes als
  Vektorgrafik wie in den PDFs der Versanddienste, gültige DHL-Prüfziffern, Musteradressen. `tests/test_synth.py`
  prüft damit Erkennung, Druckbild und den ganzen Ablauf in `service.py`.
- Jeder Test läuft in einem eigenen Prozess mit eigener Test-Konfiguration (`APPDATA`/`LOCALAPPDATA` auf einen
  Temp-Ordner). Gedruckt wird nie: `printer.print_images` wird ersetzt. Erfolg = Exit-Code 0 plus
  „ALLE PRUEFUNGEN OK“; Exit-Code 77 = übersprungen (fehlende `testlabels/`, nur unter Windows).
- Gitea Actions (Linux) hat kein pywin32: `printer.py` lädt es nur, wenn vorhanden, und meldet sonst beim Drucken
  „Drucken geht nur unter Windows“. Alles andere (Erkennung, Rendern, Liste, Archiv, Updates) ist plattformneutral.
- Vor einem Release ist jeder Test mindestens einmal gelaufen: im Home-Lab mit echten Etiketten (Linux), auf
  GitHub unter Windows samt Inno-Setup-Tests und Installationstest, und auf dem PC mit `--streng` (`release.py`,
  außer mit `--ohne-tests`).
- Setup-Code (Pascal in `packaging/*.iss`) wird mitgetestet: `test_webview2.py` übersetzt ein Mini-Setup mit den
  Funktionen aus `webview2.iss`, startet es (es installiert nichts) und vergleicht mit der Registry; außerdem muss
  `labeldrop.iss` mit Platzhalter-Dateien übersetzen. Fallstrick: Eine Zeile, die mit `#` beginnt (z. B.
  `#13#10` am Zeilenanfang), hält der Präprozessor für eine Anweisung.

## Fallstricke

- Brother-Treiber-Anzeigenamen im Print Schema sind teils vertauscht („Aus“/„Ein“) – nur die Optionsnamen zählen.
- **Downloads und Herkunftsmarke:** Browser schreiben nach dem Download den NTFS-Datenstrom `Zone.Identifier`. Das
  setzt das Änderungsdatum der Datei neu, der Inhalt bleibt gleich. Die Überwachung (`common.Watcher`) merkt sich
  deshalb je Pfad den Inhalt (SHA-1) und meldet nur bei neuem Inhalt erneut (bis 0.2.0: doppelte Meldung).
- **Release-Schlüssel:** Geht der private Signaturschlüssel verloren, kann kein installiertes Labeldrop mehr
  automatisch aktualisiert werden (siehe RELEASE.md, Schlüssel wechseln).
- `pymupdf.TOOLS.set_aa_level(0)` ist global: für Messbilder (Barcode-Vermessung) kurz auf 8 und zurück.
