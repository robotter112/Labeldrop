"""Virtueller Drucker: packaging/drucker.ps1 mit Attrappen statt echter Drucker (tests/drucker_attrappe.ps1).
  .venv\\Scripts\\python.exe tests\\test_drucker.py

Prüft das Entfernen des alten Druckers und seines Anschlusses: der Spooler hält den Anschluss noch fest (Windows
Server 2025), nur Datei-Anschlüsse, nie den eines anderen Druckers; ein dauerhaft belegter Anschluss lässt Einrichten
und Entfernen nicht scheitern, sondern wird im Hintergrund weiter freigegeben und in drucker.log vermerkt.
Fasst keinen echten Drucker an. Ohne Windows: übersprungen (Rückgabe 77).
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

if sys.platform != "win32":
    print("übersprungen: nur unter Windows")
    sys.exit(77)

# Windows PowerShell mit seinen eigenen Modulen – aus PowerShell 7 heraus (GitHub-Runner) fände es sonst dessen Fassungen
env = dict(os.environ, PSModulePath=os.path.join(os.environ.get("SystemRoot", r"C:\Windows"),
                                                 r"System32\WindowsPowerShell\v1.0\Modules"))
r = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File",
                    os.path.join(ROOT, "tests", "drucker_attrappe.ps1"),
                    "-Skript", os.path.join(ROOT, "packaging", "drucker.ps1")],
                   capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=300)
out = r.stdout.strip().splitlines()
for line in out:
    print(line)
if r.stderr.strip():
    print(r.stderr.strip())
if r.returncode != 0 or not out or out[-1] != "0 Fehler" or not any(ln.startswith("ok") for ln in out):
    print(f"FEHLER: drucker_attrappe.ps1 (Rückgabe {r.returncode})")
    sys.exit(1)
print("ALLE PRUEFUNGEN OK")
