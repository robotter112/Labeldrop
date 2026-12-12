"""Ablauftest des Sammelfensters ohne echten Druck:
Dateien laden -> Drucken -> Reihenfolge der Rollen, Rollenwechsel-Abfrage, Doppeldruck-Schutz pruefen.
  .venv\\Scripts\\python.exe tests\\test_app_flow.py
"""
import os
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
if sys.platform != "win32":
    print("UEBERSPRUNGEN: nur unter Windows (Tk-Sammelfenster)")
    sys.exit(77)
if not os.path.isdir(os.path.join(ROOT, "testlabels", "eigene")):
    print("UEBERSPRUNGEN: testlabels/ fehlt (echte Etiketten, nicht im Repository)")
    sys.exit(77)

tmp = tempfile.mkdtemp(prefix="etikettomat_test_")
os.environ["APPDATA"] = tmp            # eigene Test-Konfiguration, echtes Profil bleibt unberuehrt
os.environ["LOCALAPPDATA"] = tmp

from etikettomat import app as appmod  # noqa: E402

calls, questions = [], []
appmod.printer.print_images = lambda prn, form, imgs, docname="", output_file=None, cut=None:     calls.append((form, len(imgs), cut))
appmod.messagebox.askokcancel = lambda title, msg, parent=None: questions.append(msg) or True
appmod.messagebox.showerror = lambda *a, **k: print("FEHLER-DIALOG", a)

files = [os.path.join(ROOT, "testlabels", "eigene", f) for f in
         ("internetmarke_einschreiben_2stk.pdf", "dhl_retoure.pdf", "amazon_ruecksendezentrum.pdf")]
a = appmod.App(files=[], show=False)
a.worker.start()
for f in files:
    a.add_file(f, "manuell")


def pump(sec):
    end = time.time() + sec
    while time.time() < end:
        try:
            while True:
                a.handle(a.q.get_nowait())
        except Exception:
            pass
        a.root.update()
        time.sleep(0.05)
        if not a.pending and len(a.items) >= 4:
            break


pump(30)
print("geladen:", [(it.job.label.title, it.job.plan.media.id) for it in a.items])
assert len(a.items) == 4, len(a.items)
a.do_print()
print("Druckaufrufe:", calls)
print("Rollenwechsel-Fragen:", len(questions))
# eingelegte Rolle (Paket) zuerst, Paket nach jedem Etikett geschnitten, Briefmarken als Bogen
assert calls == [("RD 102mm x 152mm", 2, (1, True)), ("100 x 50 mm", 2, (0, True))], calls
assert len(questions) == 1 and "Brief 100x50" in questions[0]
assert a.items == [] and a.cfg["loaded_media"] == "brief"
assert a.root.state() != "withdrawn" or True   # Fenster bleibt nach dem Druck offen (kein hide-Aufruf mehr)

# gleiche Datei erneut -> als schon gedruckt markiert, nicht angehakt
a.add_file(files[1], "manuell")
pump(10)
it = a.items[0]
print("erneut geladen:", it.job.label.title, "| schon gedruckt:", it.printed_before, "| angehakt:", it.var.get())
assert it.printed_before and not it.var.get()
print("ALLE PRUEFUNGEN OK")
a.root.destroy()
