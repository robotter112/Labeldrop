"""Testlauf ueber alle Muster-PDFs: Vorschaubilder + Uebersicht. Druckt nichts.

  .venv\\Scripts\\python.exe tests\\run_samples.py [Ausgabeordner]
"""
import glob
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from etikettomat import config, detect, pipeline, render, verify  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP_WORDS = ("spec", "leitfaden", "infoblatt", "factsheet", "object_streams")


def sample_files():
    files = []
    own = os.path.join(ROOT, "testlabels", "eigene")
    files += sorted(glob.glob(os.path.join(own, "*.pdf")))
    for f in sorted(glob.glob(os.path.join(ROOT, "testlabels", "**", "*.*"), recursive=True)):
        if f.startswith(own) or not f.lower().endswith((".pdf", ".png", ".jpg", ".gif")):
            continue
        name = os.path.basename(f).lower()
        if not name.startswith("extrahiert_") and any(w in name for w in SKIP_WORDS):
            continue
        files.append(f)
    return files


def main():
    if not os.path.isdir(os.path.join(ROOT, "testlabels", "dhl")):
        print("UEBERSPRUNGEN: testlabels/ fehlt (echte Etiketten, nicht im Repository)")
        sys.exit(77)
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "testlauf")
    os.makedirs(out, exist_ok=True)
    cfg = config.load()
    lines = []
    for f in sample_files():
        rel = os.path.relpath(f, os.path.join(ROOT, "testlabels"))
        base = rel.replace(os.sep, "__").rsplit(".", 1)[0]
        t = time.perf_counter()
        try:
            jobs = pipeline.process(f, cfg, source_name=f)
        except Exception as e:
            lines.append(f"FEHLER  {rel}: {type(e).__name__}: {e}")
            continue
        ms = (time.perf_counter() - t) * 1000
        if not jobs:
            lines.append(f"LEER    {rel}")
        for n, j in enumerate(jobs):
            render.preview(j.image, j.plan.media).save(os.path.join(out, f"{base}_s{j.label.page + 1}_{n}.png"))
            warn = f"  !! {'; '.join(w for w in j.warnings if not w.startswith('Barcode-'))}" if j.warnings else ""
            flag = "OK    " if j.check.ok else "CODE!!"
            lines.append(f"{flag}  {rel}: {j.summary} [{ms:.0f} ms] | Barcodes: {j.check.summary()}{warn}")
            for i in j.info:
                lines.append(f"            {i}")
    report = "\n".join(lines)
    print(report)
    with open(os.path.join(out, "_uebersicht.txt"), "w", encoding="utf-8") as fh:
        fh.write(report + "\n")
    errors = sum(ln.startswith("FEHLER") for ln in lines)
    if errors:
        sys.exit(f"{errors} Datei(en) mit Fehler beim Verarbeiten")
    print("ALLE PRUEFUNGEN OK")


if __name__ == "__main__":
    main()
