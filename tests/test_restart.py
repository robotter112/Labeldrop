"""Version und Neustart: Versionsanzeige, Hinweis auf neuere Version auf der Platte, Einzelinstanz-Sperre.
  .venv\\Scripts\\python.exe tests\\test_restart.py
"""
import os
import sys
import tempfile
import threading
import time
import uuid

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
if sys.platform != "win32":
    print("UEBERSPRUNGEN: nur unter Windows (Einzelinstanz-Sperre per Mutex)")
    sys.exit(77)
tmp = tempfile.mkdtemp(prefix="etikettomat_restart_")
os.environ["APPDATA"] = tmp
os.environ["LOCALAPPDATA"] = tmp

from etikettomat import __version__, common, config, service  # noqa: E402

# Version auf der Platte = laufende Version -> kein Hinweis
assert service.disk_version() == __version__, (service.disk_version(), __version__)
svc = service.Service(config.load())
st = svc.state()
assert st["version"] == __version__ and st["restart"] is None, st["restart"]
assert svc.settings()["version"] == __version__ and svc.settings()["program_dir"] == ROOT
assert svc.is_idle()

# Update-Einstellung: ohne Update-Baustein kein Status, Modus wird gespeichert
st = svc.settings()
assert st["installed"] is False and st["update"] is None and svc.state()["update"] is None
assert config.load()["updates"] == "auto"
svc.update_settings({"updates": "melden"})
assert config.load()["updates"] == "melden"
svc.update_settings({"updates": "irgendwas"})
assert config.load()["updates"] == "melden", "ungueltiger Modus uebernommen"
print("Update-Einstellung ok")

# neuere Version auf der Platte (z. B. git pull) -> Hinweis mit beiden Versionen
service.disk_version = lambda: "9.9.9"
svc._disk = None
assert svc.state()["restart"] == {"running": __version__, "on_disk": "9.9.9"}
print("Versionshinweis ok:", svc.state()["restart"])

# Einzelinstanz: zweite Sperre ist belegt, mit Warten wird sie frei, sobald die erste weg ist
import win32api  # noqa: E402

name = "Local\\Etikettomat-Test-" + uuid.uuid4().hex[:8]
h1, free1 = common.single_instance(name)
assert free1
h2, free2 = common.single_instance(name)
assert not free2, "zweite Instanz muss die Sperre belegt finden"
win32api.CloseHandle(h2)
threading.Timer(1.0, lambda: win32api.CloseHandle(h1)).start()     # alte Instanz beendet sich nach 1 s
t = time.monotonic()
h3, free3 = common.single_instance(name, wait=10)
waited = time.monotonic() - t
assert free3 and 0.8 < waited < 5, (free3, waited)
print(f"Neustart wartet auf die alte Instanz: {waited:.1f} s")
h4, free4 = common.single_instance(name, wait=0.6)                 # belegt bleibt belegt -> nach Wartezeit aufgeben
assert not free4
print("ALLE PRUEFUNGEN OK")
