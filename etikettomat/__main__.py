"""Kommandozeile:
  python -m etikettomat preview <pdf...> [--out ORDNER]     Vorschaubilder erzeugen (druckt nichts)
  python -m etikettomat print <pdf> [--media paket|brief] [--dry-run DATEI]
  python -m etikettomat printer                              Treiberformate und Status anzeigen
"""
import argparse
import os
import sys

from . import config, pipeline, printer, render


def cmd_preview(a):
    cfg = config.load()
    os.makedirs(a.out, exist_ok=True)
    for path in a.pdf:
        base = os.path.splitext(os.path.basename(path))[0]
        try:
            jobs = pipeline.process(path, cfg, a.media, source_name=path)
        except Exception as e:
            print(f"FEHLER {base}: {e}")
            continue
        if not jobs:
            print(f"{base}: kein Etikett gefunden")
        for j in jobs:
            out = os.path.join(a.out, f"{base}_s{j.label.page + 1}_{jobs.index(j) + 1}.png")
            render.preview(j.image, j.plan.media).save(out)
            warn = f"  !! {'; '.join(j.warnings)}" if j.warnings else ""
            print(f"{base}: {j.summary}{warn}")


def cmd_print(a):
    cfg = config.load()
    jobs = pipeline.process(a.pdf, cfg, a.media, source_name=a.pdf)
    if not jobs:
        sys.exit("kein Etikett gefunden")
    by_media = {}
    for j in jobs:
        print(j.summary, *(f"\n  !! {w}" for w in j.warnings))
        by_media.setdefault(j.plan.media.form, []).append(j.image)
    for form, imgs in by_media.items():
        printer.print_images(cfg["printer"], form, imgs, docname=os.path.basename(a.pdf), output_file=a.dry_run)
        print(f"-> {len(imgs)} Etikett(en) auf '{form}' {'in Datei ' + a.dry_run if a.dry_run else 'gedruckt'}")


def cmd_printer(a):
    cfg = config.load()
    print("Status:", printer.status(cfg["printer"]))
    fm = printer.forms(cfg["printer"])
    for m in config.media_list(cfg):
        ok = m.form in fm
        print(f"Rolle {m.id:6} '{m.form}': {'OK, RawKind ' + str(fm[m.form][0]) if ok else 'FEHLT im Treiber'}")
        if ok:
            print("   ", printer.device_info(cfg["printer"], m.form))


def main():
    ap = argparse.ArgumentParser(prog="etikettomat")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("preview"); p.add_argument("pdf", nargs="+"); p.add_argument("--out", default="vorschau")
    p.add_argument("--media", default=None)
    p.set_defaults(fn=cmd_preview)
    p = sub.add_parser("print"); p.add_argument("pdf"); p.add_argument("--media", default=None)
    p.add_argument("--dry-run", default=None, help="Treiberdaten in diese Datei statt an den Drucker")
    p.set_defaults(fn=cmd_print)
    p = sub.add_parser("printer"); p.set_defaults(fn=cmd_printer)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
