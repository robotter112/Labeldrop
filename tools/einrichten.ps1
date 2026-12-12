<#
  Entwicklungsumgebung auf einem neuen PC einrichten – einmal ausführen, beliebig oft wiederholbar.

    winget install --id Git.Git -e          # danach ein neues Terminal öffnen
    git clone https://git.fastm.de/Max/etikettomat.git
    cd etikettomat
    powershell -ExecutionPolicy Bypass -File tools\einrichten.ps1

  Richtet ein: Python 3.13 (winget, nur für diesen Benutzer), .venv mit den festen Paketversionen, Git-Einstellungen
  dieses Repositorys (Name, öffentliche noreply-Adresse, SSH-Signatur für Commits und Tags), die echten
  Test-Etiketten (privates Repository, nach testlabels\) und lässt die Tests laufen.
  -MitBuild: zusätzlich Inno Setup und PyInstaller – nur für den Notweg „lokal bauen“ (tools\release.py --lokal);
  normal bauen die Runner.

  Vorher aus dem Passwortmanager wiederherstellen: den SSH-Schlüssel als %USERPROFILE%\.ssh\id_ed25519_gitfastm
  (+ .pub) – damit werden Commits und Tags signiert. Andere Mitwirkende geben -Name, -Email und -Schluessel an.
#>
param(
    [string]$Name = "Max Berndt",
    [string]$Email = "max@noreply.fastm.de",
    [string]$Schluessel = (Join-Path $env:USERPROFILE ".ssh\id_ed25519_gitfastm"),
    [switch]$MitBuild,
    [switch]$OhneTests
)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
$offen = New-Object System.Collections.Generic.List[string]

function Schritt([string]$Text) { Write-Host "`n== $Text" -ForegroundColor Cyan }
function Hinweis([string]$Text) { Write-Host "   $Text" -ForegroundColor Yellow; $offen.Add($Text) }
function Ok([string]$Text) { Write-Host "   ok: $Text" -ForegroundColor Green }

function Winget-Installieren([string]$Id, [string]$Was) {
    if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
        throw "winget fehlt (App-Installer aus dem Microsoft Store) – $Was bitte von Hand installieren"
    }
    winget install --id $Id -e --scope user --silent --accept-package-agreements --accept-source-agreements
    $env:Path = [Environment]::GetEnvironmentVariable("Path", "User") + ";" + [Environment]::GetEnvironmentVariable("Path", "Machine")
}

# ------------------------------------------------------------------ Python
Schritt "Python 3.13"
$py = $null
if (Get-Command py -ErrorAction SilentlyContinue) {
    & py -3.13 -c "import sys" 2>$null
    if ($LASTEXITCODE -eq 0) { $py = "py" }
}
if (-not $py) {
    Winget-Installieren "Python.Python.3.13" "Python 3.13"
    $py = "py"
    & $py -3.13 -c "import sys" 2>$null
    if ($LASTEXITCODE -ne 0) { throw "Python 3.13 nach der Installation nicht gefunden – neues Terminal öffnen und noch einmal starten" }
}
Ok (& $py -3.13 --version)

# ------------------------------------------------------------------ .venv
Schritt "Virtuelle Umgebung .venv (feste Paketversionen)"
$venvPy = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $venvPy)) { & $py -3.13 -m venv (Join-Path $Root ".venv") }
$req = @("-r", "requirements.lock.txt")
if ($MitBuild) { $req += @("-r", "requirements-build.txt") }
& $venvPy -m pip install --disable-pip-version-check --quiet --upgrade pip
& $venvPy -m pip install --disable-pip-version-check --quiet @req
if ($LASTEXITCODE -ne 0) { throw "pip install ist gescheitert" }
Ok "Pakete installiert"

if ($MitBuild) {
    Schritt "Inno Setup (nur für den Notweg: lokal bauen)"
    if (-not (Test-Path (Join-Path $env:LOCALAPPDATA "Programs\Inno Setup 6\ISCC.exe")) -and
        -not (Test-Path "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe")) {
        Winget-Installieren "JRSoftware.InnoSetup" "Inno Setup 6"
    }
    if (Test-Path (Join-Path $env:LOCALAPPDATA "Programs\Inno Setup 6\ISCC.exe")) { Ok "Inno Setup vorhanden" }
    else { Hinweis "Inno Setup nicht gefunden – winget install JRSoftware.InnoSetup" }
}

# ------------------------------------------------------------------ Git
Schritt "Git-Einstellungen dieses Repositorys"
git config --local user.name $Name
git config --local user.email $Email
git config --local gpg.format ssh
git config --local gpg.ssh.program "C:/Windows/System32/OpenSSH/ssh-keygen.exe"
git config --local gpg.ssh.allowedSignersFile ((Join-Path $Root "allowed_signers") -replace '\\', '/')
Ok "$Name <$Email>, Prüfung signierter Commits mit allowed_signers"
if (Test-Path $Schluessel) {
    # OpenSSH lehnt private Schlüssel ab, die andere lesen dürfen
    icacls $Schluessel /inheritance:r /grant:r "${env:USERNAME}:F" /grant:r "*S-1-5-18:F" | Out-Null
    git config --local user.signingkey ($Schluessel -replace '\\', '/')
    git config --local commit.gpgsign true
    git config --local tag.gpgsign true
    # Probe: einmal signieren (ssh-keygen meldet sich auf stderr – das ist hier kein Fehler)
    $ErrorActionPreference = "Continue"
    $sig = "etikettomat-signaturprobe" | & "C:/Windows/System32/OpenSSH/ssh-keygen.exe" -Y sign -f $Schluessel -n git 2>&1 | Out-String
    $rc = $LASTEXITCODE
    $ErrorActionPreference = "Stop"
    if ($rc -eq 0 -and $sig -match "BEGIN SSH SIGNATURE") { Ok "Commits und Tags werden signiert ($Schluessel)" }
    else { Hinweis "Signieren klappt nicht: $($sig.Trim()) – Schlüssel prüfen" }
} else {
    git config --local commit.gpgsign false
    Hinweis "SSH-Schlüssel fehlt: $Schluessel (+ .pub) aus dem Passwortmanager wiederherstellen und das Skript noch einmal starten – bis dahin werden Commits nicht signiert"
}

# ------------------------------------------------------------------ Test-Etiketten
Schritt "Echte Test-Etiketten (privates Repository)"
$labels = Join-Path $Root "testlabels"
if (Test-Path (Join-Path $labels ".git")) {
    git -C $labels pull --ff-only --quiet
    Ok "testlabels\ aktualisiert"
} elseif ((Test-Path $labels) -and (Get-ChildItem $labels -Force | Select-Object -First 1)) {
    Hinweis "testlabels\ gibt es schon, ist aber kein Git-Repository – nicht angefasst"
} else {
    git clone --quiet https://git.fastm.de/Max/etikettomat-testlabels.git $labels
    if ($LASTEXITCODE -eq 0) { Ok "nach testlabels\ geklont" }
    else { Hinweis "Kein Zugang zu Max/etikettomat-testlabels – die Tests mit echten Etiketten werden übersprungen" }
}

# ------------------------------------------------------------------ Tests
if (-not $OhneTests) {
    Schritt "Tests"
    & $venvPy (Join-Path $Root "tests\run_all.py")
    if ($LASTEXITCODE -ne 0) { Hinweis "Tests fehlgeschlagen – Ausgabe oben" } else { Ok "Tests bestanden" }
}

Schritt "Fertig"
if ($offen.Count) {
    Write-Host "Noch offen:" -ForegroundColor Yellow
    $offen | ForEach-Object { Write-Host "  - $_" -ForegroundColor Yellow }
} else {
    Write-Host "Alles eingerichtet. Starten: .venv\Scripts\pythonw.exe Etikettomat.pyw – Release: siehe docs\RELEASE.md" -ForegroundColor Green
}
