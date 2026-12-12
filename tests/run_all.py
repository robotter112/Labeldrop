"""Alle Tests nacheinander, jeder in einem eigenen Prozess (eigene Test-Konfiguration, keine Wechselwirkungen).

  .venv\\Scripts\\python.exe tests\\run_all.py                # Tests, die etwas Fehlendes brauchen, überspringen
  .venv\\Scripts\\python.exe tests\\run_all.py --streng       # Übersprungenes zählt als Fehler (vor jedem Release)
  .venv\\Scripts\\python.exe tests\\run_all.py test_synth     # nur diese Tests

Ein Test hat bestanden, wenn er mit Exit-Code 0 endet und „ALLE PRUEFUNGEN OK“ meldet. Exit-Code 77 heißt
übersprungen: Die echten Etiketten (testlabels/) liegen nicht im Repository, und manches geht nur unter Windows.
Auf dem CI-Runner laufen deshalb die Tests mit synthetischen Etiketten (test_synth.py) und alles ohne Drucker.
"""
import argparse
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP = 77
TESTS = ["test_synth.py", "test_dedupe.py", "test_updater.py", "test_watcher.py",   # laufen überall
         "test_service.py", "test_app_flow.py", "test_restart.py", "run_samples.py",  # brauchen testlabels/ bzw. Windows
         "test_webview2.py"]                                                          # braucht Inno Setup


def run(name, timeout):
    """-> (Ergebnis, Sekunden, Ausgabezeilen); Ergebnis: ok, skip oder fehler."""
    t = time.monotonic()
    try:
        r = subprocess.run([sys.executable, os.path.join(ROOT, "tests", name)], cwd=ROOT, capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=timeout,
                           env=dict(os.environ, PYTHONIOENCODING="utf-8"))
    except subprocess.TimeoutExpired as e:
        out = (e.stdout or "") + (e.stderr or "")
        out = out.decode("utf-8", "replace") if isinstance(out, bytes) else out
        return "fehler", time.monotonic() - t, out.splitlines() + [f"Zeitlimit {timeout} s überschritten"]
    out = r.stdout.strip().splitlines()
    lines = out + r.stderr.strip().splitlines()          # Protokollmeldungen (stderr) hinter der Ausgabe
    if r.returncode == SKIP:
        return "skip", time.monotonic() - t, out or lines
    ok = r.returncode == 0 and any("ALLE PRUEFUNGEN OK" in ln for ln in out[-3:])
    return ("ok" if ok else "fehler"), time.monotonic() - t, lines + ([] if r.returncode else ["(Erfolgsmeldung fehlt)"])


def main():
    ap = argparse.ArgumentParser(description="Etikettomat: alle Tests")
    ap.add_argument("tests", nargs="*", help="nur diese Tests (Name mit oder ohne .py)")
    ap.add_argument("--streng", action="store_true", help="übersprungene Tests zählen als Fehler")
    ap.add_argument("--ausfuehrlich", "-v", action="store_true", help="Ausgabe jedes Tests zeigen")
    ap.add_argument("--zeitlimit", type=int, default=900, help="Sekunden je Test (Standard 900)")
    args = ap.parse_args()
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8", errors="replace")
    names = [n if n.endswith(".py") else n + ".py" for n in args.tests] or TESTS
    unknown = [n for n in names if not os.path.exists(os.path.join(ROOT, "tests", n))]
    if unknown:
        raise SystemExit(f"unbekannte Tests: {', '.join(unknown)}")

    count = {"ok": 0, "skip": 0, "fehler": 0}
    for n in names:
        res, sec, lines = run(n, args.zeitlimit)
        count[res] += 1
        if res == "ok":
            print(f"OK            {n} ({sec:.0f} s)", flush=True)
        elif res == "skip":
            why = lines[-1].split(":", 1)[-1].strip() if lines else ""
            print(f"ÜBERSPRUNGEN  {n}: {why}", flush=True)
        else:
            print(f"FEHLER        {n} ({sec:.0f} s)", flush=True)
        if args.ausfuehrlich or res == "fehler":
            for ln in (lines if args.ausfuehrlich else lines[-40:]):
                print(f"    | {ln}")
    print(f"\n{count['ok']} bestanden, {count['skip']} übersprungen, {count['fehler']} fehlgeschlagen")
    if count["fehler"] or (args.streng and count["skip"]):
        if not count["fehler"]:
            print("--streng: übersprungene Tests zählen als Fehler")
        sys.exit(1)


if __name__ == "__main__":
    main()
