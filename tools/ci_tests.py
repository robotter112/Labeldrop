"""Tests auf einem CI-Runner: holt die echten Test-Etiketten, wenn ein Zugang da ist, und startet tests/run_all.py
streng – nur was in dieser Umgebung nicht gehen kann, darf übersprungen werden.

  Gitea (Home-Lab, Linux):  Secret TESTLABELS_TOKEN -> echte Etiketten aus Max/etikettomat-testlabels,
                            Windows-Tests dürfen fehlen
  GitHub (Windows):         kein Zugang – die echten Etiketten verlassen das Home-Lab nie –, deren Tests dürfen fehlen

Beide Protokolle sind öffentlich: Von Tests, die echte Etiketten lesen könnten, erscheint nur das Ergebnis
(run_all.py --oeffentlich). Lokal genügt tests/run_all.py.
"""
import base64
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TESTLABELS = os.path.join(ROOT, "testlabels")
TESTLABELS_URL = "https://git.fastm.de/Max/etikettomat-testlabels.git"
TOKEN_USER = "x-access-token"         # Benutzername zum Nur-Lese-Zugang (Gitea prüft nur das Token)


def fetch_testlabels(token):
    if os.path.isdir(TESTLABELS) and os.listdir(TESTLABELS):
        raise SystemExit(f"{TESTLABELS} ist nicht leer – auf dem Runner sollte es den Ordner noch nicht geben")
    # Die base64-Form nie ausgeben – auch nicht als ::add-mask:: (ob der Runner die Zeile verschluckt, ist nicht
    # garantiert). Das Token selbst maskiert der Runner als Secret; Fehlermeldungen schwärzen unten beides.
    auth = base64.b64encode(f"{TOKEN_USER}:{token}".encode()).decode()
    # Zugang per Umgebung statt Kommandozeile (nicht in der Prozessliste); kein Credential-Helper, keine Rückfrage
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_CONFIG_COUNT="2",
               GIT_CONFIG_KEY_0="credential.helper", GIT_CONFIG_VALUE_0="",
               GIT_CONFIG_KEY_1="http.extraHeader", GIT_CONFIG_VALUE_1=f"Authorization: Basic {auth}")
    r = subprocess.run(["git", "clone", "--quiet", "--depth", "1", TESTLABELS_URL, TESTLABELS], env=env,
                       capture_output=True, text=True, timeout=600)
    if r.returncode:
        err = (r.stderr or "").replace(token, "***").replace(auth, "***").strip()
        raise SystemExit(f"Echte Test-Etiketten nicht geladen ({TESTLABELS_URL}): {err[-400:]}")
    files = sum(len(f) for d, _, f in os.walk(TESTLABELS) if ".git" not in d.split(os.sep))
    print(f"Echte Test-Etiketten geladen: {files} Dateien (Inhalt bleibt im Runner)", flush=True)


def main():
    allowed = []
    if sys.platform != "win32":
        allowed.append("windows")
    token = os.environ.get("TESTLABELS_TOKEN", "").strip()
    if token:
        fetch_testlabels(token)
    elif not os.path.isdir(os.path.join(TESTLABELS, "eigene")):
        allowed.append("testlabels")
        print("Ohne echte Test-Etiketten (kein Zugang in dieser Umgebung) – die Tests damit werden übersprungen",
              flush=True)
    # Öffentliches Protokoll: Ausgaben der Tests mit echten Etiketten nur zeigen, wenn hier keine liegen
    labels = os.path.isdir(TESTLABELS) and bool(os.listdir(TESTLABELS))
    cmd = [sys.executable, os.path.join(ROOT, "tests", "run_all.py"), "--streng",
           *(["--oeffentlich"] if labels else []), *sys.argv[1:]]
    if allowed:
        cmd += ["--erlaube", ",".join(allowed)]
    print("$", " ".join(os.path.relpath(c, ROOT) if os.path.isabs(c) and c.startswith(ROOT) else c for c in cmd[1:]),
          flush=True)
    sys.exit(subprocess.run(cmd, cwd=ROOT, env=dict(os.environ, PYTHONIOENCODING="utf-8")).returncode)


if __name__ == "__main__":
    main()
