# Labeldrop

> Bis Version 0.4.x hieß Labeldrop **Etikettomat** – das Update zieht alles um (siehe „Installation“).
> Repository: [git.fastm.de/Max/Labeldrop](https://git.fastm.de/Max/Labeldrop), Spiegel: [github.com/robotter112/Labeldrop](https://github.com/robotter112/Labeldrop).

Schneidet Versandetiketten aus den PDFs von DHL, Deutsche Post (Internetmarke), Amazon & Co. aus und druckt sie
direkt auf den **Brother TD-4210D** – ohne Snipping-Tool, ohne P-touch Editor.

- Erkennt das Etikett auf der Seite (A4-Vorlagen, Browser-Ausdrucke, Markenbögen, ganzseitige Scans)
- wählt die Rolle (Paket 102×152 / Brief 100×50), dreht, skaliert und rendert pixelgenau in der Auflösung des
  Druckers (TD-4210D: 203 dpi)
- setzt Strichcodes punktgenau neu und **liest jeden Code im fertigen Druckbild gegen**
- steuert das **Schneidemesser pro Druck** (jedes Etikett / Bogen / alle N / nie)
- Sammelfenster mit Vorschau, Sortieren, Rollenwechsel-Dialog, „Zuletzt gedruckt“ als Bildermosaik & Nachdruck
- Deutsch oder Englisch – voreingestellt nach der Windows-Sprache, jederzeit umschaltbar
- **Doppeldruck-Schutz an den Codes**: erkennt schon gedruckte Etiketten an Sendungsnummer und Barcodes – egal,
  wie die Datei heißt
- **Setup mit Auto-Update**: installiert sich ohne Administratorrechte und hält sich selbst aktuell
  (signierte Updates aus diesem Repository)

**[⬇ Herunterladen: neueste Version](https://git.fastm.de/Max/Labeldrop/releases/latest)** ·
Freie Software unter der [GNU AGPL 3.0](LICENSE) · Änderungen: [CHANGELOG.md](CHANGELOG.md) ·
Technik und Entscheidungen: [docs/ARCHITEKTUR.md](docs/ARCHITEKTUR.md)

![Labeldrop – Liste mit Schnittvorschau](docs/screenshots/liste-dunkel.png)

| Lupe mit Barcode-Prüfung | Rollenwechsel beim Drucken |
|---|---|
| ![Lupe](docs/screenshots/lupe.png) | ![Rollenwechsel](docs/screenshots/rollenwechsel.png) |
| **„Zuletzt gedruckt“ als Mosaik** | **Ein Druck groß, zum Nachdrucken** |
| ![Zuletzt gedruckt](docs/screenshots/zuletzt-gedruckt.png) | ![Druck ansehen](docs/screenshots/zuletzt-gedruckt-gross.png) |
| **Einstellungen** | **Helles Design** |
| ![Einstellungen](docs/screenshots/einstellungen.png) | ![Hell](docs/screenshots/liste-hell.png) |
| **Auf Englisch** | |
| ![Englisch](docs/screenshots/englisch.png) | |

<sub>Bildschirmfotos mit öffentlichen Muster-Etiketten (DPD-API-Beispiele, DHL-Musterlabel, Internetmarke-Vorschau).</sub>

---

## Bedienung

**Desktop-Symbol „Labeldrop“** öffnet das Fenster (das Programm läuft ab Windows-Start im Hintergrund,
Symbol im Infobereich). Schließen versteckt nur das Fenster.

1. PDFs **ins Fenster oder aufs Desktop-Symbol ziehen** (auch viele auf einmal oder einen Ordner) –
   oder „Dateien hinzufügen“, Rechtsklick → Senden an → Labeldrop, Download, Drucker „Versandetikett (Labeldrop)“.
2. Die Etiketten erscheinen **nach Rolle gruppiert** (Paket / Brief) – genau so, wie sie gedruckt werden.
   **Lupe** = groß ansehen inkl. Barcode-Prüfung, **Mülleimer** = entfernen (mit Rückgängig),
   **Ziehen oder Pfeile** = Reihenfolge ändern (die Nummer ist die Druckreihenfolge auf dem Streifen).
3. Pro Rolle **Schneiden** wählen: *Jedes* · *Bogen* (am Stück, ein Schnitt am Ende) · *Alle 5* · *Alle 10* · *Nie*.
   Die **Schnittvorschau** zeigt, wo das Messer schneidet. Der Modus wird je Rolle gemerkt und überschreibt
   bei jedem Druck die Voreinstellung im Brother-Treiber (der Treiber selbst bleibt unverändert).
4. **Drucken (n)** – erst alles für die oben gewählte *eingelegte Rolle*, dann fragt er nach dem Rollenwechsel.
   Gedrucktes wandert nach **„Zuletzt gedruckt“** – kleine Bilder je Druck; anklicken zeigt ihn groß, mit
   **Nochmal drucken** aus dem Archiv. Das Fenster bleibt offen.

Die **Version** steht oben neben dem Namen. Neue Versionen installiert Labeldrop selbst (siehe *Updates*);
ein Hinweisbalken zeigt an, wenn eine bereitliegt.

**Einstellungen** (Schieberegler-Symbol oben rechts): Drucker, Rollen (Treiberformat, Schneide-Standard,
**Schnitttest** mit 2 Testetiketten), Automatik (Downloads, virtueller Drucker, Autostart, Fenster offen lassen,
Doppeldruck-Schutz), DHL-Fußzeile weglassen, Vergrößern bis 150 %, Briefmarken-Größe, Sprache
(Automatisch/Deutsch/English), Hell/Dunkel/Wie Windows, Archiv, Updates.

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
- **Archiv:** jedes gedruckte Etikett (PDF + Druckbild) in `%LOCALAPPDATA%\Labeldrop\archiv` (Aufbewahrung einstellbar).

---

## Installation

**Voraussetzungen:** Windows 10 (ab 1809) oder 11, 64 bit, und ein Etikettendrucker mit Windows-Treiber – entwickelt
und getestet mit dem **Brother TD-4210D**. Im Treiber die Papierformate anlegen: **„RD 102mm x 152mm“** und
**„100 x 50 mm“** (Treiber → Druckeinstellungen → Papierformat-Einstellungen). Die WebView2-Laufzeit ist bei
Windows 11 dabei; fehlt sie, richtet das Setup sie mit ein (Download von Microsoft).

**Anderer Etikettendrucker** (z. B. 4×6-Zoll-Modelle von Zebra, Brother, Rollo): in den Einstellungen wählen. Rollen,
deren Format der neue Treiber nicht kennt, übernehmen dessen gleich großes Format (z. B. „4.00x6.00in“ für
102×152 mm); die Auflösung (203 oder 300 dpi) liest Labeldrop aus dem Treiber. Zurück beim vorigen Drucker sind
auch dessen Formate wieder da. Was nicht passt, zeigen die Einstellungen an – dort lässt sich jedes Treiberformat
zuordnen und eine weitere Rolle anlegen.

1. Auf der [Release-Seite](https://git.fastm.de/Max/Labeldrop/releases/latest) **Labeldrop-Setup-X.Y.Z.exe**
   herunterladen und ausführen. Installiert wird nur für den angemeldeten Benutzer, ohne Administratorrechte –
   vorgeschlagen nach `%LOCALAPPDATA%\Programs\Labeldrop`, der Ordner ist wählbar. Setup und Programm sprechen
   Deutsch oder Englisch, je nach Sprache von Windows (jedes Deutsch → Deutsch, sonst Englisch); umstellen lässt
   es sich in den Einstellungen.
2. Windows SmartScreen warnt evtl. („Der Computer wurde durch Windows geschützt“), weil das Setup keine
   kostenpflichtige Code-Signatur trägt: **Weitere Informationen → Trotzdem ausführen**. Updates laufen ohne diese
   Warnung. Ist unter Windows 11 die *Intelligente App-Steuerung* eingeschaltet, blockiert Windows Programme ohne
   solche Signatur, die es noch nicht kennt, ganz – auf so einem PC lässt sich Labeldrop nur nutzen, wenn man sie
   ausschaltet.
3. Im Setup wählbar: Desktop-Symbol, Start im Hintergrund beim Anmelden (empfohlen), der Drucker
   „Versandetikett (Labeldrop)“ – dafür fragt Windows evtl. einmal nach Administratorrechten – und ob Labeldrop
   automatisch nach Updates sucht.

**Von Etikettomat (bis 0.4.x):** Das Update auf Labeldrop übernimmt Einstellungen, Archiv, Verlauf,
Doppeldruck-Schutz und Verknüpfungen; das Programm zieht nach `%LOCALAPPDATA%\Programs\Labeldrop` um (ein selbst
gewählter Ordner bleibt). Der Drucker „Versandetikett (Etikettomat)“ druckt weiter – umbenennen lässt er sich in den
Einstellungen (Windows fragt dafür nach Administratorrechten). Ein an die Taskleiste angeheftetes Etikettomat-Symbol
bitte neu anheften.

**Updates** kommen automatisch: Labeldrop fragt kurz nach dem Start und dann alle 6 Stunden bei `git.fastm.de`
nach einer neuen Version – übertragen werden dabei nur IP-Adresse und Programmversion. Ein Update wird nur
installiert, wenn seine Signatur vom Herausgeber stammt, und zwar still, sobald das Fenster geschlossen und die
Liste leer ist; danach startet das Programm von selbst neu. Einstellungen → Updates: *Automatisch installieren*,
*Nur melden* oder *Aus*, dazu „Jetzt suchen“ – abschalten lässt sich die Suche auch schon im Setup. Technik:
[docs/RELEASE.md](docs/RELEASE.md).

**Echtheit prüfen:** Setup und `update.json` sind SSH-signiert – ab 0.4.1 vom Release-Schlüssel der Build-Runner
(`labeldrop-release`), Commits und Release-Tags vom Schlüssel des Entwicklers (`max@noreply.fastm.de`). Beide
öffentlichen Schlüssel stehen in [`allowed_signers`](allowed_signers); Updates prüft Labeldrop selbst. Von Hand
geht es mit dem `ssh-keygen`, das in Windows eingebaut ist – in PowerShell, im Ordner mit Setup, `.sig`-Datei vom
Release und `allowed_signers` (die genaue Zeile steht auf jeder Release-Seite):

```powershell
cmd /c "ssh-keygen -Y verify -f allowed_signers -I labeldrop-release -n file -s Labeldrop-Setup-X.Y.Z.exe.sig < Labeldrop-Setup-X.Y.Z.exe"
```

Erwartet: `Good "file" signature for labeldrop-release`. Jedes Setup ab 0.4.1 ist außerdem auf GitHub Actions
gebaut und trägt einen Herkunftsnachweis: `gh attestation verify Labeldrop-Setup-X.Y.Z.exe --repo <Spiegel>`
(Spiegel und Build-Protokoll: Release-Seite). Im Quellcode: `git -c gpg.ssh.allowedSignersFile=allowed_signers
verify-tag vX.Y.Z` (bzw. `verify-commit`).

**Entfernen:** Windows-Einstellungen → Apps → Labeldrop → Deinstallieren. Auf Wunsch werden dabei auch
Einstellungen, Archiv und Protokoll gelöscht.

Persönliche Daten bleiben auf dem PC: Einstellungen in `%APPDATA%\Labeldrop\config.json`,
Archiv/Verlauf/Protokoll in `%LOCALAPPDATA%\Labeldrop\`. Für einen Umzug diese beiden Ordner mitkopieren.

---

## Entwicklung

**Neuer Entwicklungs-PC** – ein Skript richtet alles ein (Python 3.13 per winget, `.venv` mit festen Versionen,
Git-Einstellungen mit SSH-Signatur, die echten Test-Etiketten) und lässt die Tests laufen; beliebig oft
wiederholbar. Vorher den SSH-Schlüssel aus dem Passwortmanager nach `%USERPROFILE%\.ssh\id_ed25519_gitfastm`
(+ `.pub`) zurücklegen:

```powershell
winget install --id Git.Git -e          # danach ein neues Terminal öffnen
git clone https://git.fastm.de/Max/Labeldrop.git
cd Labeldrop
powershell -ExecutionPolicy Bypass -File tools\einrichten.ps1
```

Bauen muss der PC nicht mehr – das erledigen die Runner (siehe unten); `-MitBuild` holt Inno Setup und PyInstaller
für den Notweg.

**Aus dem Quellcode starten und installieren wie früher** (Python **3.13**, 64 bit, und Git):

```powershell
git clone https://git.fastm.de/Max/Labeldrop.git
cd Labeldrop
powershell -ExecutionPolicy Bypass -File install.ps1
```

`install.ps1` legt die Python-Umgebung `.venv` an (exakte Versionen aus `requirements.lock.txt`), erzeugt das Symbol,
die Verknüpfungen (Desktop, Startmenü, Autostart, „Senden an“) und den Drucker „Versandetikett (Labeldrop)“ und
startet das Programm aus dem Quellordner. Entfernen: `uninstall.ps1`. Nicht zusätzlich zur Setup-Installation
benutzen – beide teilen sich Verknüpfungen, Einstellungen und die Einzelinstanz-Sperre. Aus dem Quellordner gestartet
meldet Labeldrop neue Versionen nur (holen mit `git pull`, übernehmen mit „Neu starten“).

```powershell
.venv\Scripts\python.exe -m labeldrop preview <pdf...> --out vorschau   # nur Vorschaubilder, druckt nichts
.venv\Scripts\python.exe -m labeldrop print <pdf> --dry-run x.prn      # Treiberdaten in Datei statt Drucker
.venv\Scripts\python.exe -m labeldrop printer                          # Formate/Ränder aus dem Treiber
.venv\Scripts\pythonw.exe Labeldrop.pyw --tk                           # einfache Notfall-Oberfläche
$env:LABELDROP_DEBUG = "1"                                              # WebView-Entwicklertools (F12)
```

**Tests** (drucken nie wirklich – der Drucker wird abgefangen bzw. nur Vorschaubilder erzeugt). Alle auf einmal:

```powershell
.venv\Scripts\python.exe tests\run_all.py            # was etwas Fehlendes braucht (testlabels/, Windows), wird übersprungen
.venv\Scripts\python.exe tests\run_all.py --streng   # vor einem Release: nichts darf übersprungen werden
```

Bei jedem Push laufen die Tests zweimal automatisch (`tools/ci_tests.py`, streng – übersprungen werden darf nur, was
in der Umgebung nicht gehen kann):

- **Gitea Actions** im Home-Lab (`.gitea/workflows/tests.yml`): unter Linux, *mit* den echten Etiketten aus dem
  privaten Repository (Nur-Lese-Zugang). Das Protokoll ist öffentlich – von diesen Tests zeigt es nur das Ergebnis.
- **GitHub Actions** im Spiegel (`.github/workflows/build.yml`): auf Windows Server 2025, *ohne* echte Etiketten,
  dazu Build der EXE mit Selbsttest und eine echte Installation, Aktualisierung und Deinstallation des Setups auf
  Windows Server 2022 und 2025 (`packaging/installtest.ps1`).

| Test | Prüft |
|---|---|
| `tests/test_synth.py` | mit synthetischen Etiketten (`tests/synth.py`, nur Musteradressen) – läuft überall: Erkennung, Zuschnitt, Rolle, Maßstab, Codes im Druckbild lesbar, Strichcode-Neuaufbau ohne Reste, Ablauf vom Laden bis zum Nachdruck, Mosaik „Zuletzt gedruckt“ (auch mit gelöschtem Archivbild), Sprachwechsel, Doppeldruck-Schutz, anderer Drucker (300 dpi, Rollenformate nach Größe) |
| `tests/test_i18n.py` | Zweisprachigkeit: jeder Text aus Python, `app.js` und `index.html` hat eine englische Fassung mit denselben Platzhaltern, keine überzähligen; Spracherkennung, Sprache aus dem Setup, Einzahl/Mehrzahl, Datum, Prozent, Rollennamen (`--liste` zeigt fehlende Texte) |
| `tests/test_service.py` | Logik mit echten Etiketten aus `testlabels/`: Laden, Sortieren, Rückgängig, Rollenwechsel, Schneide-Modi, Nachdruck, Doppeldruck-Schutz (gleicher Name / andere Bytes / virtueller Drucker), Einstellungen |
| `tests/test_dedupe.py` | Doppeldruck-Regeln (Sendungsnummer, Leitcode, Teilmenge), Speichern, Umstieg vom alten `gedruckt.json` |
| `tests/test_fenster.py` | Programmfenster: Größe passend zum Arbeitsbereich, mittig darauf – auch auf einem zweiten Bildschirm oder mit Taskleiste oben; Probe mit einem echten, unsichtbaren Fenster (braucht Windows) |
| `tests/test_restart.py` | Versionsanzeige, Hinweis auf neuere Version, Neustart wartet auf die alte Instanz, Update-Einstellung |
| `tests/test_updater.py` | Updates: Versionsvergleich, Signaturprüfung, Suchen/Laden gegen einen lokalen Server, Ablehnung von Herabstufung, fremdem Schlüssel, falscher Prüfsumme und fremden Servern, Installationsregeln; `allowed_signers` passt zum Updater; Signieren ohne `ssh-keygen` (Release-Runner) Byte für Byte wie `ssh-keygen` |
| `tests/test_ci_release.py` | Release-Runner ohne Netz: Build passt zum Tag, Archiv nur innerhalb des Zielordners, nur der Windows-Build dieses Tags und Commits, GitHub-Token nicht beim Download-Speicherort, signiert nur mit einem Schlüssel aus `TRUSTED_KEYS`, Schlüsselwechsel → Entwurf, Bildschirmfotos der Probe nur als PNG; Workflow-Dateien gültig, Actions per Commit-SHA gepinnt |
| `tests/test_webview2.py` | Setup-Skript, übersetzt mit Inno Setup: WebView2-Erkennung wie in der Registry, Prüfung der Microsoft-Signatur (auch mit Apostroph im Pfad), ganzes Setup-Skript samt Bildern und beiden Sprachen fehlerfrei, gekürzte Aufgaben in der Zusammenfassung vor der Installation (braucht Windows + Inno Setup) |
| `tests/test_drucker.py` | Virtueller Drucker (`packaging/drucker.ps1`) mit Attrappen statt echter Drucker: alten Drucker samt Anschluss entfernen, auch wenn der Spooler den Anschluss noch festhält oder `Remove-PrinterPort` scheitert (dann über den Anschlussmonitor); nie den eines anderen Druckers, auch nicht eines gleich wieder angelegten; dauerhaft belegt → Aufräumen im Hintergrund, Vermerk in `drucker.log` (braucht Windows) |
| `tests/test_migrate.py` | Umzug von Etikettomat: Ordner zusammenführen, nichts überschreiben, Belegtes beim nächsten Start nachholen, Pfade umschreiben, alter virtueller Drucker druckt weiter, Wahl aus dem Setup erst nach dem Umzug übernehmen |
| `tests/test_watcher.py` | Download-Überwachung meldet jede Datei einmal (auch wenn der Browser danach die Herkunftsmarke schreibt), Marken „Fenster zeigen“/„Beenden“ |
| `tests/test_app_flow.py` | dasselbe für die Notfall-Oberfläche |
| `tests/run_samples.py` | alle Muster in `testlabels/` → `testlauf/` + Übersicht inkl. Barcode-Gegencheck |
| `tests/webui_snapshot.py <ordner> <pdf…>` | klickt die Web-Oberfläche durch und speichert die Bildschirmfotos für `docs/screenshots` (nur Muster-Etiketten) |
| `tests/contact_sheet.py testlauf` | Kontaktbogen aller Vorschaubilder |

**Git:** Repository `https://git.fastm.de/Max/Labeldrop` (Push per HTTPS + Gitea-Zugangstoken).
Commits und Tags werden mit dem SSH-Schlüssel des jeweiligen PCs signiert (`gpg.format=ssh`, Schlüssel im
Gitea-Konto verifiziert). Commit-Nachrichten auf Deutsch: kurze Betreffzeile, darunter *was* und *warum*.

**Bauen und veröffentlichen:** `tools\release.py` prüft, testet, setzt den signierten Tag (Notes aus
`CHANGELOG.md`) und pusht – den Rest machen die Runner: GitHub baut und testet auf frischem Windows, der Runner im
Home-Lab prüft den Build, signiert ihn mit dem Release-Schlüssel (liegt nur dort, als Secret) und veröffentlicht ihn.
Ablauf, Einrichtung, Schlüssel und Notweg ohne Runner: [docs/RELEASE.md](docs/RELEASE.md).

`testlabels/` ist ein eigenes, privates Repository (persönliche Daten, fremde Dateien) – siehe
[docs/TESTETIKETTEN.md](docs/TESTETIKETTEN.md). Vor jedem Commit `tests\run_all.py` laufen lassen; neue Versionen
in `CHANGELOG.md` und `labeldrop/__init__.py` eintragen.

**Aufbau**

```
Labeldrop.pyw          Startdatei (pythonw, ohne Konsole; im Setup: Labeldrop.exe)
labeldrop/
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
  updater.py             Updates: Release suchen, laden, Signatur prüfen, Setup still starten
  sshsig.py              SSH-Signaturen (Ed25519): Prüfung für die Updates, Signieren auf dem Release-Runner
  selftest.py            Selbsttest der fertigen EXE (Build-Prüfung)
  app.py                 einfache Notfall-Oberfläche (Tk)
  config.py              Einstellungen (Standardwerte + config.json)
  i18n.py, lang_en.py    Sprache: Texte im Code auf Deutsch, englischer Katalog; t()/tn() für Python und Oberfläche
  migrate.py             Umzug von Etikettomat (bis 0.4.x): Ordner, gespeicherte Pfade, virtueller Drucker
packaging/               Bauplan der EXE (PyInstaller), Setup (Inno Setup, WebView2-Prüfung), Drucker-Einrichtung,
                         Installationstest (installtest.ps1), Bildschirmfotos des Setups (setupbilder.ps1)
allowed_signers          öffentliche Signaturschlüssel (Release-Runner: Setups, Updates; Entwickler: dazu Commits, Tags)
tools/                   einrichten.ps1 (neuer PC), release.py, ci_tests.py + ci_release.py (Runner), build.py,
                         update_testserver.py
docs/ARCHITEKTUR.md      Entscheidungen, Druckerdetails, Fallstricke
docs/RELEASE.md          Bauen, veröffentlichen, Updates
docs/TESTETIKETTEN.md    die echten Test-Etiketten (privates Repository) und ihre Quellen
tests/                   Tests (run_all.py, synthetische Etiketten in synth.py) und Diagnose-Werkzeuge
.gitea/workflows/        Home-Lab: Tests bei jedem Push, Release bei jedem Tag (Gitea Actions)
.github/workflows/       GitHub-Spiegel: Windows-Build, Tests und Installationstest (GitHub Actions)
```

---

## Lizenz

Copyright © 2026 Max Berndt.

Labeldrop ist freie Software: Du darfst es unter den Bedingungen der **GNU Affero General Public License,
Version 3** nutzen, weitergeben und verändern – veränderte Fassungen müssen ebenfalls unter dieser Lizenz und mit
Quellcode weitergegeben werden. Es wird **ohne jede Gewähr** bereitgestellt. Volltext: [LICENSE](LICENSE).

Die AGPL ergibt sich aus PyMuPDF/MuPDF (Artifex, AGPL-3.0), auf dem die PDF-Verarbeitung aufbaut. Die übrigen
Bibliotheken (u. a. zxing-cpp, pywebview, pythonnet, Pillow, NumPy, pywin32, pystray, cryptography) stehen unter
freien Lizenzen; das Setup legt ihre Lizenztexte als `THIRD-PARTY-NOTICES.txt` ins Programmverzeichnis.

Labeldrop ist kein Produkt von Brother, DHL, Deutsche Post, Amazon oder anderen genannten Unternehmen; deren Namen
dienen nur zur Beschreibung, mit welchen Etiketten das Programm umgehen kann.
