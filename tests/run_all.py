"""Alle Tests nacheinander, jeder in einem eigenen Prozess (eigene Test-Konfiguration, keine Wechselwirkungen).

  .venv\\Scripts\\python.exe tests\\run_all.py                # Tests, die etwas Fehlendes brauchen, überspringen
  .venv\\Scripts\\python.exe tests\\run_all.py --streng       # Übersprungenes zählt als Fehler (vor jedem Release)
  .venv\\Scripts\\python.exe tests\\run_all.py test_synth     # nur diese Tests
  python tests/run_all.py --streng --erlaube windows --oeffentlich    # CI-Runner (tools/ci_tests.py)

Ein Test hat bestanden, wenn er mit Exit-Code 0 endet und „ALLE PRUEFUNGEN OK“ meldet. Exit-Code 77 heißt
übersprungen: Die echten Etiketten (testlabels/) liegen nicht im Repository, und manches geht nur unter Windows.
Auf den CI-Runnern (tools/ci_tests.py) laufen sie verteilt: unter Linux mit den echten Etiketten aus dem privaten
Repository, unter Windows (GitHub) ohne sie. --erlaube nennt, was dort fehlen darf; alles andere muss laufen.
--oeffentlich: Das Protokoll ist öffentlich – von Tests, die echte Etiketten lesen könnten, erscheint nur das Ergebnis.
"""
import argparse
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP = 77
TESTS = ["test_synth.py", "test_i18n.py", "test_dedupe.py", "test_updater.py", "test_watcher.py",     # überall
         "test_migrate.py",
         "test_service.py", "test_app_flow.py", "test_restart.py", "run_samples.py",  # brauchen testlabels/ bzw. Windows
         "test_webview2.py", "test_drucker.py", "test_fenster.py",                    # Inno Setup bzw. Windows
         "test_ci_release.py"]                                                        # Release-Runner (offline)
# Diese Tests lesen keine echten Etiketten – nur ihre Ausgabe darf in ein öffentliches Protokoll (--oeffentlich).
# Neue Tests gehören erst hierher, wenn sicher ist, dass sie nichts aus testlabels/ ausgeben.
OHNE_ECHTE_DATEN = {"test_synth.py", "test_i18n.py", "test_updater.py", "test_watcher.py", "test_migrate.py",
                    "test_restart.py", "test_webview2.py", "test_drucker.py", "test_fenster.py",
                    "test_ci_release.py"}
# Woran ein übersprungener Test erkennbar ist (Text der Meldung) – für --erlaube
GRUND = {"testlabels": "testlabels/", "windows": "nur unter Windows", "inno": "Inno Setup"}


def category(lines):
    text = " ".join(lines[-2:])
    return next((k for k, needle in GRUND.items() if needle in text), "sonstiges")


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


def annotate(title, lines):
    """GitHub Actions: Fehler zusätzlich als Annotation – auf der Lauf-Seite und über die API auch ohne Anmeldung
    lesbar (die Protokolle selbst zeigt GitHub nur angemeldet)."""
    if os.environ.get("GITHUB_ACTIONS") != "true" or os.environ.get("GITEA_ACTIONS") == "true":
        return

    def esc(text):
        return text.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    title = esc(title).replace(":", "%3A").replace(",", "%2C")
    print(f"::error title={title}::{esc(chr(10).join(lines[-25:]) or '-')}", flush=True)


def main():
    ap = argparse.ArgumentParser(description="Labeldrop: alle Tests")
    ap.add_argument("tests", nargs="*", help="nur diese Tests (Name mit oder ohne .py)")
    ap.add_argument("--streng", action="store_true", help="übersprungene Tests zählen als Fehler")
    ap.add_argument("--ausfuehrlich", "-v", action="store_true", help="Ausgabe jedes Tests zeigen")
    ap.add_argument("--zeitlimit", type=int, default=900, help="Sekunden je Test (Standard 900)")
    ap.add_argument("--erlaube", default="", metavar="GRUENDE",
                    help=f"mit --streng: dürfen fehlen, durch Komma getrennt ({', '.join(GRUND)})")
    ap.add_argument("--oeffentlich", action="store_true",
                    help="öffentliches Protokoll: keine Ausgaben von Tests, die echte Etiketten lesen könnten")
    args = ap.parse_args()
    allowed = {a.strip() for a in args.erlaube.split(",") if a.strip()}
    if allowed - set(GRUND):
        raise SystemExit(f"--erlaube: unbekannt {', '.join(sorted(allowed - set(GRUND)))} "
                         f"(bekannt: {', '.join(GRUND)})")
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8", errors="replace")
    names = [n if n.endswith(".py") else n + ".py" for n in args.tests] or TESTS
    unknown = [n for n in names if not os.path.exists(os.path.join(ROOT, "tests", n))]
    if unknown:
        raise SystemExit(f"unbekannte Tests: {', '.join(unknown)}")

    count = {"ok": 0, "skip": 0, "fehler": 0}
    strict_skips = []
    for n in names:
        res, sec, lines = run(n, args.zeitlimit)
        count[res] += 1
        if res == "ok":
            print(f"OK            {n} ({sec:.0f} s)", flush=True)
        elif res == "skip":
            why = lines[-1].split(":", 1)[-1].strip() if lines else ""
            cat = category(lines)
            if cat not in allowed:
                strict_skips.append(f"{n} ({why})")
            print(f"ÜBERSPRUNGEN  {n}: {why}" + ("" if cat in allowed else "  (nicht erlaubt)" * args.streng),
                  flush=True)
        else:
            print(f"FEHLER        {n} ({sec:.0f} s)", flush=True)
        hidden = args.oeffentlich and n not in OHNE_ECHTE_DATEN
        if res == "fehler":
            annotate(f"{n} fehlgeschlagen", ["Ausgabe nicht gezeigt (echte Etiketten)"] if hidden else lines)
        if args.ausfuehrlich or res == "fehler":
            if hidden:
                if res == "fehler":
                    print("    | (Ausgabe nicht gezeigt: Test mit echten Etiketten, Protokoll öffentlich – lokal "
                          f"ausführen: tests\\{n})")
                continue
            for ln in (lines if args.ausfuehrlich else lines[-40:]):
                print(f"    | {ln}")
    print(f"\n{count['ok']} bestanden, {count['skip']} übersprungen, {count['fehler']} fehlgeschlagen")
    if count["fehler"] or (args.streng and strict_skips):
        if args.streng and strict_skips:
            print(f"--streng: übersprungen, aber nicht erlaubt: {', '.join(strict_skips)}")
            annotate("--streng: übersprungen, aber nicht erlaubt", strict_skips)
        sys.exit(1)


if __name__ == "__main__":
    main()
