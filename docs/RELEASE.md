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
`https://git.fastm.de/api/v1/repos/Max/etikettomat/releases/latest` ab (keine Entwürfe, keine Vorabversionen).
Ein Update wird nur angenommen, wenn

1. `update.json.sig` mit einem der in `etikettomat/updater.py` (`TRUSTED_KEYS`) eingebauten Schlüssel gemacht ist,
2. die Version in der (signierten) `update.json` **neuer** ist als die laufende – ältere werden nie installiert,
3. das geladene Setup exakt Größe und SHA-256 aus `update.json` hat.

Damit kann auch ein übernommenes Gitea-Konto oder ein fremder Server kein Setup unterschieben – dafür bräuchte es
den privaten Signaturschlüssel. Installiert wird still (`/VERYSILENT`), sobald das Fenster zu und die Liste leer ist
(oder sofort per „Jetzt installieren“). Das Setup wartet, bis Etikettomat beendet ist, und startet es wieder;
scheitert die Installation, startet es die bisherige Version erneut. Protokolle:
`%LOCALAPPDATA%\Etikettomat\etikettomat.log` und `%LOCALAPPDATA%\Etikettomat\updates\setup.log`.

## Einmalig einrichten (Build-PC)

```powershell
py -3.13 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.lock.txt -r requirements-build.txt
winget install --id JRSoftware.InnoSetup --scope user
```

**Signaturschlüssel:** `tools\build.py --sign` signiert mit dem Schlüssel, mit dem Git die Commits signiert
(`git config user.signingkey`, Programm aus `gpg.ssh.program`). Sein öffentlicher Teil steht in
`updater.TRUSTED_KEYS`. **Den privaten Schlüssel sichern** (z. B. im Passwortmanager): ohne ihn kann kein
installiertes Etikettomat mehr automatisch aktualisiert werden – die Nutzer müssten das nächste Setup von Hand
installieren.

**Schlüssel wechseln:** neuen öffentlichen Schlüssel zusätzlich in `TRUSTED_KEYS` und `allowed_signers` eintragen
(ein Test prüft, dass beide übereinstimmen), diese Version noch mit dem alten Schlüssel veröffentlichen, danach mit
dem neuen signieren und den alten aus beiden entfernen.

**Zugangstoken für Gitea** (nur für `tools\release.py`): in Gitea → Einstellungen → Anwendungen → „Token generieren“,
Berechtigung *repository: Lesen und Schreiben*, Zugriff auf *alle* Repositorys (ein Token nur für öffentliche
Repositorys sieht ein privates nicht – Gitea antwortet dann mit 404). Dann im eigenen Terminal speichern – `cmdkey`
fragt das Token ab, es landet nicht im Befehlsverlauf:

```powershell
cmdkey /generic:etikettomat-release /user:Max /pass
```

Das Skript liest es aus der Windows-Anmeldeinformationsverwaltung (oder aus `ETIKETTOMAT_RELEASE_TOKEN`) und gibt es
nie aus.

## Neue Version veröffentlichen

1. Version in `etikettomat/__init__.py` erhöhen ([SemVer](https://semver.org/lang/de/)), Abschnitt
   `## [X.Y.Z] – Datum` in `CHANGELOG.md` schreiben, committen (Zweig `main`).
2. `.venv\Scripts\python.exe tools\release.py --probe` – prüft, testet und baut, veröffentlicht nichts. Getestet
   wird mit `tests\run_all.py --streng`: Dafür muss `testlabels/` (echte Etiketten, nicht im Repository) auf dem
   PC liegen, sonst bricht das Release ab.
3. `.venv\Scripts\python.exe tools\release.py` – dasselbe, dann signierter Tag `vX.Y.Z` (Notes aus dem
   Changelog), Push, Gitea-Release als Entwurf, Dateien hochladen, veröffentlichen und zum Schluss anonym prüfen,
   ob ein Etikettomat das Update so findet und die Signatur gültig ist.

Ohne Token: `tools\build.py --sign`, Tag von Hand setzen und pushen, im Browser ein Release zum Tag anlegen und die
vier Dateien aus `dist\` anhängen.

`tools\build.py` baut die EXE (PyInstaller, Bauplan `packaging/etikettomat.spec`), schreibt Lizenz und
`THIRD-PARTY-NOTICES.txt` dazu, lässt die EXE ihren **Selbsttest** laufen (`Etikettomat.exe --selbsttest <Datei>`:
PDF, Barcodes, Verarbeitung, Signaturprüfung, WebView2, Tk, Drucker) und baut das Setup
(`packaging/etikettomat.iss`).

## Update-Test (vor größeren Änderungen am Update-Weg)

Ein Testbuild mit älterer Versionsnummer holt sich das echte, signierte Setup von einem lokalen Server:

```powershell
.venv\Scripts\python.exe tools\build.py --sign                     # echtes Release nach dist\
.venv\Scripts\python.exe tools\build.py --version 0.3.99 --first-check 5 --out dist-test `
    --update-url http://127.0.0.1:8765/api/v1/repos/Max/etikettomat/releases/latest
.venv\Scripts\python.exe tools\update_testserver.py dist            # eigenes Fenster
dist-test\Etikettomat-Setup-0.3.99.exe                              # installieren, Etikettomat im Infobereich lassen
```

Erwartet im Protokoll: `Update-Suche: Version X gefunden` → `geladen und geprüft` → `Setup gestartet` →
`Start X` → `aktualisiert von 0.3.99 auf X`. Danach ist das echte Setup installiert.

## Bekannte Grenzen

- **SmartScreen:** Setup und EXE tragen keine (kostenpflichtige) Authenticode-Signatur. Beim ersten Herunterladen
  warnt Windows; Updates lädt Etikettomat selbst, ohne Herkunftsmarke – dort erscheint keine Warnung.
  Mit „Intelligenter App-Steuerung“ (Smart App Control) im Modus *Ein* blockiert Windows unsignierte Programme ganz.
- **Virenscanner** melden mit PyInstaller gebaute Programme gelegentlich fälschlich. Die Ordner-Variante (keine
  einzelne, sich selbst entpackende EXE) macht das seltener.
- Scheitert ein Update mitten im Kopieren (z. B. Datei gesperrt), kann die Installation unvollständig sein; dann das
  Setup von der Release-Seite von Hand ausführen.
