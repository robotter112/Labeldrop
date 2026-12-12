# Etikettomat

Schneidet Versandetiketten aus den PDFs von DHL, Deutsche Post (Internetmarke), Amazon & Co. aus und druckt sie
direkt auf den **Brother TD-4210D** – ohne Snipping-Tool, ohne P-touch Editor.

- Erkennt das Etikett auf der Seite (A4-Vorlagen, Browser-Ausdrucke, Markenbögen, ganzseitige Scans)
- wählt die Rolle (Paket 102×152 / Brief 100×50), dreht, skaliert und rendert pixelgenau in der Auflösung des
  Druckers (TD-4210D: 203 dpi)
- setzt Strichcodes punktgenau neu und **liest jeden Code im fertigen Druckbild gegen**
- steuert das **Schneidemesser pro Druck** (jedes Etikett / Bogen / alle N / nie)
- Sammelfenster mit Vorschau, Sortieren, Rollenwechsel-Dialog, Verlauf & Nachdruck
- **Doppeldruck-Schutz an den Codes**: erkennt schon gedruckte Etiketten an Sendungsnummer und Barcodes – egal,
  wie die Datei heißt
- **Setup mit Auto-Update**: installiert sich ohne Administratorrechte und hält sich selbst aktuell
  (signierte Updates aus diesem Repository)

**[⬇ Herunterladen: neueste Version](https://git.fastm.de/Max/etikettomat/releases/latest)** ·
Freie Software unter der [GNU AGPL 3.0](LICENSE) · Änderungen: [CHANGELOG.md](CHANGELOG.md) ·
Technik und Entscheidungen: [docs/ARCHITEKTUR.md](docs/ARCHITEKTUR.md)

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

Die **Version** steht oben neben dem Namen. Neue Versionen installiert Etikettomat selbst (siehe *Updates*);
ein Hinweisbalken zeigt an, wenn eine bereitliegt.

**Einstellungen** (Schieberegler-Symbol oben rechts): Drucker, Rollen (Treiberformat, Schneide-Standard,
**Schnitttest** mit 2 Testetiketten), Automatik (Downloads, virtueller Drucker, Autostart, Fenster offen lassen,
Doppeldruck-Schutz), DHL-Fußzeile weglassen, Vergrößern bis 150 %, Briefmarken-Größe, Hell/Dunkel/Wie Windows, Archiv,
Updates.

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

## Installation

**Voraussetzungen:** Windows 10 (ab 1809) oder 11, 64 bit, und ein Etikettendrucker mit Windows-Treiber – entwickelt
und getestet mit dem **Brother TD-4210D**. Im Treiber die Papierformate anlegen: **„RD 102mm x 152mm“** und
**„100 x 50 mm“** (Treiber → Druckeinstellungen → Papierformat-Einstellungen). Die WebView2-Laufzeit ist bei
Windows 11 dabei; fehlt sie, richtet das Setup sie mit ein (Download von Microsoft).

**Anderer Etikettendrucker** (z. B. 4×6-Zoll-Modelle von Zebra, Brother, Rollo): in den Einstellungen wählen. Rollen,
deren Format der neue Treiber nicht kennt, übernehmen dessen gleich großes Format (z. B. „4.00x6.00in“ für
102×152 mm); die Auflösung (203 oder 300 dpi) liest Etikettomat aus dem Treiber. Zurück beim vorigen Drucker sind
auch dessen Formate wieder da. Was nicht passt, zeigen die Einstellungen an – dort lässt sich jedes Treiberformat
zuordnen und eine weitere Rolle anlegen.

1. Auf der [Release-Seite](https://git.fastm.de/Max/etikettomat/releases/latest) **Etikettomat-Setup-X.Y.Z.exe**
   herunterladen und ausführen. Installiert wird nur für den angemeldeten Benutzer, ohne Administratorrechte, nach
   `%LOCALAPPDATA%\Programs\Etikettomat`.
2. Windows SmartScreen warnt evtl. („Der Computer wurde durch Windows geschützt“), weil das Setup keine
   kostenpflichtige Code-Signatur trägt: **Weitere Informationen → Trotzdem ausführen**. Updates laufen ohne diese
   Warnung. Ist unter Windows 11 die *Intelligente App-Steuerung* eingeschaltet, blockiert Windows Programme ohne
   solche Signatur, die es noch nicht kennt, ganz – auf so einem PC lässt sich Etikettomat nur nutzen, wenn man sie
   ausschaltet.
3. Im Setup wählbar: Desktop-Symbol, Start im Hintergrund beim Anmelden (empfohlen) und der Drucker
   „Versandetikett (Etikettomat)“ – dafür fragt Windows evtl. einmal nach Administratorrechten.

**Updates** kommen automatisch: Etikettomat fragt kurz nach dem Start und dann alle 6 Stunden bei `git.fastm.de`
nach einer neuen Version – übertragen werden dabei nur IP-Adresse und Programmversion. Ein Update wird nur
installiert, wenn seine Signatur vom Herausgeber stammt, und zwar still, sobald das Fenster geschlossen und die
Liste leer ist; danach startet das Programm von selbst neu. Einstellungen → Updates: *Automatisch installieren*,
*Nur melden* oder *Aus*, dazu „Jetzt suchen“. Technik: [docs/RELEASE.md](docs/RELEASE.md).

**Echtheit prüfen:** Setup, `update.json`, alle Commits und alle Release-Tags sind mit demselben SSH-Schlüssel
signiert; der öffentliche Teil steht in [`allowed_signers`](allowed_signers). Updates prüft Etikettomat selbst. Von
Hand geht es mit dem `ssh-keygen`, das in Windows eingebaut ist – in PowerShell, im Ordner mit Setup, `.sig`-Datei
vom Release und `allowed_signers`:

```powershell
cmd /c "ssh-keygen -Y verify -f allowed_signers -I max@noreply.fastm.de -n file -s Etikettomat-Setup-X.Y.Z.exe.sig < Etikettomat-Setup-X.Y.Z.exe"
```

Erwartet: `Good "file" signature for max@noreply.fastm.de`. Im Quellcode: `git -c
gpg.ssh.allowedSignersFile=allowed_signers verify-tag vX.Y.Z` (bzw. `verify-commit`).

**Entfernen:** Windows-Einstellungen → Apps → Etikettomat → Deinstallieren. Auf Wunsch werden dabei auch
Einstellungen, Archiv und Protokoll gelöscht.

Persönliche Daten bleiben auf dem PC: Einstellungen in `%APPDATA%\Etikettomat\config.json`,
Archiv/Verlauf/Protokoll in `%LOCALAPPDATA%\Etikettomat\`. Für einen Umzug diese beiden Ordner mitkopieren.

---

## Entwicklung

**Aus dem Quellcode starten** (Python **3.13**, 64 bit, und Git):

```powershell
git clone https://git.fastm.de/Max/etikettomat.git
cd etikettomat
powershell -ExecutionPolicy Bypass -File install.ps1
```

`install.ps1` legt die Python-Umgebung `.venv` an (exakte Versionen aus `requirements.lock.txt`), erzeugt das Symbol,
die Verknüpfungen (Desktop, Startmenü, Autostart, „Senden an“) und den Drucker „Versandetikett (Etikettomat)“ und
startet das Programm aus dem Quellordner. Entfernen: `uninstall.ps1`. Nicht zusätzlich zur Setup-Installation
benutzen – beide teilen sich Verknüpfungen, Einstellungen und die Einzelinstanz-Sperre. Aus dem Quellordner gestartet
meldet Etikettomat neue Versionen nur (holen mit `git pull`, übernehmen mit „Neu starten“).

```powershell
.venv\Scripts\python.exe -m etikettomat preview <pdf...> --out vorschau   # nur Vorschaubilder, druckt nichts
.venv\Scripts\python.exe -m etikettomat print <pdf> --dry-run x.prn      # Treiberdaten in Datei statt Drucker
.venv\Scripts\python.exe -m etikettomat printer                          # Formate/Ränder aus dem Treiber
.venv\Scripts\pythonw.exe Etikettomat.pyw --tk                           # einfache Notfall-Oberfläche
$env:ETIKETTOMAT_DEBUG = "1"                                              # WebView-Entwicklertools (F12)
```

**Tests** (drucken nie wirklich – der Drucker wird abgefangen bzw. nur Vorschaubilder erzeugt). Alle auf einmal:

```powershell
.venv\Scripts\python.exe tests\run_all.py            # was etwas Fehlendes braucht (testlabels/, Windows), wird übersprungen
.venv\Scripts\python.exe tests\run_all.py --streng   # vor einem Release: nichts darf übersprungen werden
```

Bei jedem Push läuft `tests/run_all.py` auch in Gitea Actions (`.gitea/workflows/tests.yml`): unter Linux, ohne
Drucker und ohne `testlabels/`, mit den Paketen aus `requirements-test.txt`.

| Test | Prüft |
|---|---|
| `tests/test_synth.py` | mit synthetischen Etiketten (`tests/synth.py`, nur Musteradressen) – läuft überall: Erkennung, Zuschnitt, Rolle, Maßstab, Codes im Druckbild lesbar, Strichcode-Neuaufbau ohne Reste, Ablauf vom Laden bis zum Nachdruck, Doppeldruck-Schutz, anderer Drucker (300 dpi, Rollenformate nach Größe) |
| `tests/test_service.py` | Logik mit echten Etiketten aus `testlabels/`: Laden, Sortieren, Rückgängig, Rollenwechsel, Schneide-Modi, Nachdruck, Doppeldruck-Schutz (gleicher Name / andere Bytes / virtueller Drucker), Einstellungen |
| `tests/test_dedupe.py` | Doppeldruck-Regeln (Sendungsnummer, Leitcode, Teilmenge), Speichern, Umstieg vom alten `gedruckt.json` |
| `tests/test_restart.py` | Versionsanzeige, Hinweis auf neuere Version, Neustart wartet auf die alte Instanz, Update-Einstellung |
| `tests/test_updater.py` | Updates: Versionsvergleich, Signaturprüfung, Suchen/Laden gegen einen lokalen Server, Ablehnung von Herabstufung, fremdem Schlüssel, falscher Prüfsumme und fremden Servern, Installationsregeln; `allowed_signers` passt zum Updater |
| `tests/test_webview2.py` | Setup-Skript, übersetzt mit Inno Setup: WebView2-Erkennung wie in der Registry, Prüfung der Microsoft-Signatur (auch mit Apostroph im Pfad), ganzes Setup-Skript fehlerfrei (braucht Windows + Inno Setup) |
| `tests/test_watcher.py` | Download-Überwachung meldet jede Datei einmal (auch wenn der Browser danach die Herkunftsmarke schreibt), Marken „Fenster zeigen“/„Beenden“ |
| `tests/test_app_flow.py` | dasselbe für die Notfall-Oberfläche |
| `tests/run_samples.py` | alle Muster in `testlabels/` → `testlauf/` + Übersicht inkl. Barcode-Gegencheck |
| `tests/webui_snapshot.py <ordner> <pdf…>` | klickt die Web-Oberfläche durch und speichert Bildschirmfotos |
| `tests/contact_sheet.py testlauf` | Kontaktbogen aller Vorschaubilder |

**Git:** Repository `https://git.fastm.de/Max/etikettomat` (Push per HTTPS + Gitea-Zugangstoken).
Commits und Tags werden mit dem SSH-Schlüssel des jeweiligen PCs signiert (`gpg.format=ssh`, Schlüssel im
Gitea-Konto verifiziert). Commit-Nachrichten auf Deutsch: kurze Betreffzeile, darunter *was* und *warum*.

**Bauen und veröffentlichen:** `tools\build.py` baut EXE + Setup und prüft die EXE mit ihrem Selbsttest;
`tools\release.py` macht daraus ein Release (Tests, signierter Tag mit den Notes aus `CHANGELOG.md`, Push,
Gitea-Release mit signiertem Setup und signierter `update.json`). Ablauf, Schlüssel, Token und Update-Test:
[docs/RELEASE.md](docs/RELEASE.md).

`testlabels/` ist nicht im Repository (persönliche Daten, fremde Dateien) – Herkunft siehe
[testlabels/QUELLEN.md](testlabels/QUELLEN.md). Vor jedem Commit `tests\run_all.py` laufen lassen; neue Versionen
in `CHANGELOG.md` und `etikettomat/__init__.py` eintragen.

**Aufbau**

```
Etikettomat.pyw          Startdatei (pythonw, ohne Konsole; im Setup: Etikettomat.exe)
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
  updater.py             Updates: Release suchen, laden, Signatur prüfen, Setup still starten
  sshsig.py              Prüfung von SSH-Signaturen (Ed25519) für die Updates
  selftest.py            Selbsttest der fertigen EXE (Build-Prüfung)
  app.py                 einfache Notfall-Oberfläche (Tk)
  config.py              Einstellungen (Standardwerte + config.json)
packaging/               Bauplan der EXE (PyInstaller), Setup (Inno Setup, WebView2-Prüfung), Drucker-Einrichtung
allowed_signers          öffentlicher Signaturschlüssel (Setups, Updates, Commits, Tags)
tools/                   build.py, release.py, update_testserver.py
docs/ARCHITEKTUR.md      Entscheidungen, Druckerdetails, Fallstricke
docs/RELEASE.md          Bauen, veröffentlichen, Updates
tests/                   Tests (run_all.py, synthetische Etiketten in synth.py) und Diagnose-Werkzeuge
.gitea/workflows/        Tests bei jedem Push (Gitea Actions)
```

---

## Lizenz

Copyright © 2026 Max Berndt.

Etikettomat ist freie Software: Du darfst es unter den Bedingungen der **GNU Affero General Public License,
Version 3** nutzen, weitergeben und verändern – veränderte Fassungen müssen ebenfalls unter dieser Lizenz und mit
Quellcode weitergegeben werden. Es wird **ohne jede Gewähr** bereitgestellt. Volltext: [LICENSE](LICENSE).

Die AGPL ergibt sich aus PyMuPDF/MuPDF (Artifex, AGPL-3.0), auf dem die PDF-Verarbeitung aufbaut. Die übrigen
Bibliotheken (u. a. zxing-cpp, pywebview, pythonnet, Pillow, NumPy, pywin32, pystray, cryptography) stehen unter
freien Lizenzen; das Setup legt ihre Lizenztexte als `THIRD-PARTY-NOTICES.txt` ins Programmverzeichnis.

Etikettomat ist kein Produkt von Brother, DHL, Deutsche Post, Amazon oder anderen genannten Unternehmen; deren Namen
dienen nur zur Beschreibung, mit welchen Etiketten das Programm umgehen kann.
