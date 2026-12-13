# Bauen, veröffentlichen, Updates

Wie aus dem Quellcode ein Setup wird, wie eine neue Version zu den Nutzern kommt und warum das sicher ist.

## Was ein Release enthält

| Datei | Wozu |
|---|---|
| `Etikettomat-Setup-X.Y.Z.exe` | Installation pro Benutzer nach `%LOCALAPPDATA%\Programs\Etikettomat`, ohne Administratorrechte (Inno Setup) |
| `Etikettomat-Setup-X.Y.Z.exe.sig` | SSH-Signatur über das Setup (Namensraum `file`) – zum Nachprüfen von Hand, siehe README „Echtheit prüfen“ |
| `update.json` | Version, Dateiname, Größe und SHA-256 des Setups |
| `update.json.sig` | SSH-Signatur über `update.json` (Namensraum `etikettomat-update`) |

Das installierte Etikettomat fragt kurz nach dem Start und dann alle 6 Stunden
`https://git.fastm.de/api/v1/repos/Max/Labeldrop/releases/latest` ab (keine Entwürfe, keine Vorabversionen).
Ein Update wird nur angenommen, wenn

1. `update.json.sig` mit einem der in `etikettomat/updater.py` (`TRUSTED_KEYS`) eingebauten Schlüssel gemacht ist,
2. die Version in der (signierten) `update.json` **neuer** ist als die laufende – ältere werden nie installiert,
3. das geladene Setup exakt Größe und SHA-256 aus `update.json` hat.

Damit kann auch ein übernommenes Gitea-Konto oder ein fremder Server kein Setup unterschieben – dafür bräuchte es
einen privaten Signaturschlüssel. Installiert wird still (`/VERYSILENT`), sobald das Fenster zu und die Liste leer ist
(oder sofort per „Jetzt installieren“). Das Setup wartet, bis Etikettomat beendet ist, und startet es wieder;
scheitert die Installation, startet es die bisherige Version erneut. Protokolle:
`%LOCALAPPDATA%\Etikettomat\etikettomat.log` und `%LOCALAPPDATA%\Etikettomat\updates\setup.log`.

## Wie ein Release entsteht

```
Entwicklungs-PC       tools\release.py: prüfen, testen, signierten Tag vX.Y.Z pushen
       │
       ▼
git.fastm.de ── Push-Spiegel ──►  GitHub-Spiegel (nur Windows-Builder, ohne Secrets)
       │                          build.yml: Tests, EXE + Selbsttest, Setup, Herkunftsnachweis,
       │                          Installationstest auf Windows Server 2022 und 2025
       │                                  │
       ▼                                  ▼ Build-Ergebnis
Runner im Home-Lab    release.yml: Tests mit echten Etiketten, Build laden und prüfen, signieren
                      (Release-Schlüssel, liegt nur hier), Release anlegen, prüfen wie ein Etikettomat
```

1. **Entwicklungs-PC** – `tools\release.py`: Zweig `main`, Arbeitsbaum sauber, Tag neu, Abschnitt im Changelog;
   Tests (`run_all.py --streng`); signierter Tag `vX.Y.Z` mit den Notes; Push. Danach wartet es auf das Release und
   prüft es wie ein installiertes Etikettomat.
2. **git.fastm.de** gibt jeden Push (Zweige und Tags) sofort an den GitHub-Spiegel weiter.
3. **GitHub Actions** (`.github/workflows/build.yml`) auf einem frischen Windows Server 2025: Tests ohne die echten
   Etiketten, `tools\build.py` (PyInstaller, Selbsttest der EXE, Inno Setup, `update.json`), bei Tags Abgleich mit dem
   Tag (`tools/ci_release.py pruefe-build`) und Herkunftsnachweis (Build-Attestierung). Danach installiert
   `packaging/installtest.ps1` das Setup auf Windows Server 2022 und 2025 still mit allen Optionen, prüft Dateien,
   Verknüpfungen, Eintrag unter „Apps“, WebView2, Drucker und den Selbsttest der installierten EXE, spielt es als
   Update darüber (die App muss neu starten) und deinstalliert es – es darf nichts übrig bleiben.
4. **Runner im Home-Lab** (`.gitea/workflows/release.yml`, nur bei Tags): Tests mit den echten Etiketten, dann
   `tools/ci_release.py veroeffentlichen vX.Y.Z` – wartet auf den erfolgreichen GitHub-Lauf genau dieses Tags und
   Commits, lädt dessen Build-Ergebnis (Prüfsumme), prüft Name, Version, Größe und SHA-256, signiert Setup und
   `update.json` mit dem Release-Schlüssel, prüft die Signaturen gegen `TRUSTED_KEYS`, legt das Release an, lädt die
   vier Dateien hoch, veröffentlicht und prüft es wie ein installiertes Etikettomat.

Dauer etwa 15–20 Minuten. Fortschritt: git.fastm.de → Max/Labeldrop → Actions, und Actions im GitHub-Spiegel.

## Einmalig einrichten

### Home-Lab (git.fastm.de)

Max/Labeldrop → Einstellungen → Actions → *Secrets* bzw. *Variablen*:

| Name | Art | Inhalt |
|---|---|---|
| `RELEASE_SIGNING_KEY` | Secret | privater Release-Schlüssel (Ed25519, ohne Passwort) als **eine Zeile**: der OpenSSH-Text base64-kodiert – direkt ins Secret erzeugt, liegt sonst nirgends. Nicht sichern: Geht er verloren, kommt ein neuer (unten, „Schlüssel“). |
| `SPIEGEL_TOKEN` | Secret | GitHub-Token (unten) – liest die Build-Ergebnisse |
| `TESTLABELS_TOKEN` | Secret | Nur-Lese-Zugang (Deploy-Token) zu `Max/etikettomat-testlabels`, siehe [TESTETIKETTEN.md](TESTETIKETTEN.md) |
| `SPIEGEL_REPO` | Variable | der GitHub-Spiegel, `robotter112/Labeldrop` |

**Nie ein mehrzeiliges Secret:** Der Gitea-Runner schreibt die Umgebung jedes Schritts ins Protokoll und schwärzt
Secrets nur, wenn der Wert genau so dasteht – ein mehrzeiliger Wert erscheint dort mit `\n` und bleibt lesbar, bei
einem öffentlichen Repository für jeden. So ist am 13.12.2026 der erste Release-Schlüssel offengelegt worden (unten,
„Schlüssel“). `tools/ci_release.py` lehnt ein mehrzeiliges Secret deshalb ab.

`GITEA_TOKEN` stellt Gitea selbst; damit legt der Runner das Release an. Den öffentlichen Teil des
Release-Schlüssels in `allowed_signers` (Kennung `labeldrop-release`, Namensräume `file,etikettomat-update`) und in
`TRUSTED_KEYS` (`etikettomat/updater.py`) eintragen – ein Test prüft, dass beide zusammenpassen.

### GitHub-Spiegel

1. GitHub-Konto mit Zwei-Faktor-Anmeldung, darin ein leeres, öffentliches Repository `etikettomat` (ohne README).
   Öffentlich, weil die Windows-Runner nur dort kostenlos sind.
2. Token: GitHub → Settings → Developer settings → Fine-grained tokens → nur Repository `etikettomat`; Rechte
   *Contents* und *Workflows* Lesen und Schreiben (der Spiegel überträgt auch `.github/workflows/`), *Actions* Lesen.
   Ablaufdatum notieren.
3. git.fastm.de → Max/Labeldrop → Einstellungen → Repository → *Push-Spiegel hinzufügen*:
   `https://github.com/robotter112/Labeldrop.git`, Benutzername `robotter112`, Passwort = Token,
   „Synchronisieren, wenn Commits gepusht werden“ an.
4. Dasselbe Token als Secret `SPIEGEL_TOKEN` (oben).
5. Empfohlen: im GitHub-Repository Settings → Actions → General → „Allow actions created by GitHub“ – mehr braucht der
   Build nicht.

Läuft das Token ab, bleibt der Spiegel stehen und das Release scheitert mit einem Hinweis auf `SPIEGEL_TOKEN`: neues
Token an beiden Stellen eintragen.

**Probe ohne Veröffentlichung:** git.fastm.de → Actions → Release → *Workflow ausführen* auf `main`: lädt den
neuesten Windows-Build von `main`, prüft und signiert ihn, veröffentlicht nichts.

### Entwicklungs-PC

`tools\einrichten.ps1` (README, „Neuer Entwicklungs-PC“). Zurücklegen muss man nur den eigenen SSH-Schlüssel aus dem
Passwortmanager: Er signiert Commits und Tags und ist der Vertrauensanker in `TRUSTED_KEYS` – **gut sichern**. Bei
git.fastm.de meldet der Git Credential Manager beim ersten Push im Browser an. Bauen muss der PC nichts.

## Neue Version veröffentlichen

1. Version in `etikettomat/__init__.py` erhöhen ([SemVer](https://semver.org/lang/de/)), Abschnitt
   `## [X.Y.Z] – Datum` in `CHANGELOG.md` schreiben, committen (Zweig `main`).
2. `.venv\Scripts\python.exe tools\release.py` – fertig, wenn es „veröffentlicht“ meldet. Ohne die echten Etiketten
   auf dem PC: `--ohne-tests` (die Runner testen ohnehin). `--nicht-warten` hört nach dem Push auf.

Scheitert ein Runner, bleibt höchstens ein Entwurf. Ursache im Protokoll beheben, dann den Release-Lauf des Tags neu
starten (git.fastm.de → Actions → Lauf → *Erneut ausführen*) – oder Version erhöhen und neu veröffentlichen.

## Schlüssel

| Schlüssel | Liegt | Signiert |
|---|---|---|
| Entwickler, `max@noreply.fastm.de` | `%USERPROFILE%\.ssh\id_ed25519_gitfastm` + Passwortmanager | Commits, Tags; Gegenzeichnen |
| Release, `labeldrop-release` (SHA256:RkCGkJ9a7th2698XQYY46sIHFrhMXlESG6ZSANr3ehE) | nur im Secret `RELEASE_SIGNING_KEY` | Setup und `update.json` – in `allowed_signers` ohne `git`, kann also keine Commits oder Tags beglaubigen |

Beide stehen in `TRUSTED_KEYS`. Ein installiertes Etikettomat nimmt aber nur Updates an, die ein Schlüssel aus
**seinem** `TRUSTED_KEYS` signiert hat. Kennt die Vorversion den Release-Schlüssel noch nicht, bleibt das Release ein
**Entwurf** mit allen vier Dateien; `tools\release.py` wartet darauf, zeichnet `update.json` mit dem
Entwickler-Schlüssel gegen (dem die Vorversion vertraut) und veröffentlicht. Von Hand: `tools\release.py
--gegenzeichnen` (braucht das Gitea-Token, unten).

- **0.4.0 → 0.4.1:** 0.4.0 kennt nur den Entwickler-Schlüssel, 0.4.1 wird deshalb gegengezeichnet; ab 0.4.2 signieren
  nur noch die Runner. Ein PC, der bei 0.4.2 noch auf 0.4.0 steht, lehnt das Update ab (Etikettomat sieht nur das
  neueste Release) – dort das Setup einmal von Hand installieren. Deshalb 0.4.2 erst, wenn alle PCs 0.4.1 haben.
- **Release-Schlüssel verloren oder in falschen Händen:** Protokolle, in denen er steht, löschen; neuen erzeugen
  (Secret überschreiben, eine base64-Zeile), in `allowed_signers` und `TRUSTED_KEYS` den alten durch den neuen
  ersetzen, neue Version veröffentlichen – sie wird automatisch gegengezeichnet.
- **13.12.2026:** Der erste Release-Schlüssel (`etikettomat-release`, SHA256:HwTJS3MWeFfk90mX4eOOivWwtyUfHoTX5+6J3dxns+s)
  stand ungeschwärzt im öffentlichen Protokoll eines Probelaufs (mehrzeiliges Secret, siehe oben). Er ist
  zurückgezogen; keine veröffentlichte Version hat ihm je vertraut (0.4.0 kennt nur den Entwickler-Schlüssel), mit
  ihm ist nichts veröffentlicht worden. Ersetzt durch `labeldrop-release`
  (SHA256:RkCGkJ9a7th2698XQYY46sIHFrhMXlESG6ZSANr3ehE), als eine base64-Zeile im Secret.
- **Entwickler-Schlüssel ersetzen:** neuen öffentlichen Schlüssel in `allowed_signers` (Namensräume
  `git,file,etikettomat-update`) und `TRUSTED_KEYS` eintragen, alten entfernen, im Gitea-Konto hinterlegen, Version
  veröffentlichen – die signiert noch der Release-Schlüssel.

## Notweg ohne Runner

`tools\release.py --lokal` baut, signiert und veröffentlicht vom PC aus, wie bis 0.4.0: mit Inno Setup und PyInstaller
(`tools\einrichten.ps1 -MitBuild`), dem Entwickler-Schlüssel und einem Gitea-Zugangstoken. `--probe`: nur prüfen,
testen und lokal bauen.

**Gitea-Zugangstoken** (nur für `--lokal` und `--gegenzeichnen`): Gitea → Einstellungen → Anwendungen → „Token
generieren“, Berechtigung *repository: Lesen und Schreiben*. Dann im eigenen Terminal speichern – `cmdkey` fragt das
Token ab, es landet nicht im Befehlsverlauf:

```powershell
cmdkey /generic:etikettomat-release /user:Max /pass
```

Das Skript liest es aus der Windows-Anmeldeinformationsverwaltung (oder aus `ETIKETTOMAT_RELEASE_TOKEN`) und gibt es
nie aus.

`tools\build.py` baut die EXE (PyInstaller, Bauplan `packaging/etikettomat.spec`), schreibt Lizenz und
`THIRD-PARTY-NOTICES.txt` dazu, lässt die EXE ihren **Selbsttest** laufen (`Etikettomat.exe --selbsttest <Datei>`:
PDF, Barcodes, Verarbeitung, Signaturprüfung, WebView2, Tk, Drucker) und baut das Setup
(`packaging/etikettomat.iss`). Mit `--sign` signiert es mit dem Schlüssel, mit dem Git signiert
(`git config user.signingkey`).

## Update-Test (vor größeren Änderungen am Update-Weg)

Ein Testbuild mit älterer Versionsnummer holt sich das echte, signierte Setup von einem lokalen Server:

```powershell
.venv\Scripts\python.exe tools\build.py --sign                     # echtes Release nach dist\
.venv\Scripts\python.exe tools\build.py --version 0.3.99 --first-check 5 --out dist-test `
    --update-url http://127.0.0.1:8765/api/v1/repos/Max/Labeldrop/releases/latest
.venv\Scripts\python.exe tools\update_testserver.py dist            # eigenes Fenster
dist-test\Etikettomat-Setup-0.3.99.exe                              # installieren, Etikettomat im Infobereich lassen
```

Erwartet im Protokoll: `Update-Suche: Version X gefunden` → `geladen und geprüft` → `Setup gestartet` →
`Start X` → `aktualisiert von 0.3.99 auf X`. Danach ist das echte Setup installiert.

## Bekannte Grenzen

- **SmartScreen:** Setup und EXE tragen keine Authenticode-Signatur. Beim ersten Herunterladen warnt Windows; Updates
  lädt Etikettomat selbst, ohne Herkunftsmarke – dort erscheint keine Warnung. Mit „Intelligenter App-Steuerung“
  (Smart App Control) im Modus *Ein* blockiert Windows unsignierte Programme ganz. Kostenlos ginge Authenticode nur
  über die SignPath Foundation (Antrag; verlangt u. a. eine nachweisbare Verbreitung, eine Datenschutzerklärung im
  Setup samt Schalter für die Update-Abfrage und einen Build auf GitHub-Runnern – den gibt es jetzt).
- **Virenscanner** melden mit PyInstaller gebaute Programme gelegentlich fälschlich. Die Ordner-Variante (keine
  einzelne, sich selbst entpackende EXE) macht das seltener.
- Scheitert ein Update mitten im Kopieren (z. B. Datei gesperrt), kann die Installation unvollständig sein; dann das
  Setup von der Release-Seite von Hand ausführen.
- **Vertrauen in GitHub:** Der Runner signiert nur, was GitHub Actions aus genau dem Commit des Tags gebaut hat;
  GitHub selbst hat keinen Schlüssel und kann nichts veröffentlichen. Jeder kann den Herkunftsnachweis eines Setups
  prüfen: `gh attestation verify Etikettomat-Setup-X.Y.Z.exe --repo robotter112/Labeldrop`. Ist GitHub nicht
  erreichbar: `--lokal`.
- GitHub hebt Build-Ergebnisse 30 Tage auf – der Release-Lauf holt sie sofort.
