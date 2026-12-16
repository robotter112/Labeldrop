"""PDF -> erkannte Etiketten -> gerenderte, gepruefte Druckbilder."""
from dataclasses import dataclass, field

from . import config, detect, render, verify
from .i18n import note, t


@dataclass
class Job:
    source: str
    label: detect.Label
    plan: render.Plan
    image: object                        # PIL '1'
    check: object = None                 # verify.Check
    warnings: list = field(default_factory=list)
    info: list = field(default_factory=list)

    @property
    def summary(self):
        w, h = self.label.size_mm
        turned = ", gedreht" if self.plan.rotate % 180 != self.label.upright % 180 else ""
        return (f"S.{self.label.page + 1}: {self.label.title} ({w:.0f}x{h:.0f} mm) -> {self.plan.media.name}, "
                f"{self.plan.scale:.0%}{turned}")


def _dhl_check_ok(digits):
    """Pruefziffer DHL Ident-/Leitcode (Gewichte 4/9 von links)."""
    s = sum(int(d) * (4 if i % 2 == 0 else 9) for i, d in enumerate(digits[:-1]))
    return (10 - s % 10) % 10 == int(digits[-1])


def carrier_from_codes(codes):
    """Versanddienst aus Barcode-Inhalten ableiten (fuer Seiten ohne lesbaren Text)."""
    for fmt, text in codes:
        t = text.replace(" ", "")
        if t.startswith("JJD") or t.startswith("(00)340434") or t.startswith("00340434"):
            return "dhl_paket", "DHL"
        if t.upper().startswith("1Z") and len(t) == 18:
            return "ups", "UPS"
    for fmt, text in codes:      # Ident-/Leitcode-artig (DHL, aber auch andere nutzen ITF)
        t = text.replace(" ", "")
        if fmt.startswith("ITF") and t.isdigit() and len(t) in (12, 14) and _dhl_check_ok(t):
            return "paket", "Paketetikett"
    return None


def process(path_or_bytes, cfg=None, forced_media=None, source_name=None, check_barcodes=True):
    cfg = cfg or config.load()
    media = config.media_list(cfg)
    doc, labels = detect.analyze(path_or_bytes, trim_footer=cfg.get("trim_dhl_footer", True))
    jobs = []
    up = float(cfg.get("max_upscale", 1.5))
    stamp = float(cfg.get("stamp_scale", 1.0))
    for lab in labels:
        lab.title = t(lab.title)                 # „Unbekanntes Etikett“, „Amazon-Rücksendung“; Marken bleiben
        p = render.plan(lab, media, forced_media, up, stamp)
        img, notes = render.render(doc, lab, p, dpi=cfg["dpi"], threshold=cfg["threshold"])
        extra = [note("info", "Fußzeile „{text}“ weggelassen – mehr Platz fürs Etikett", text=lab.trimmed)] \
            if lab.trimmed else []
        job = Job(source_name or str(path_or_bytes)[:200], lab, p, img, None, lab.notes + extra + p.warnings, notes)
        if check_barcodes:
            job.check = verify.check(doc, lab, img)
            if not job.check.ok and notes:
                # Neuaufbau hat geschadet? Dann Variante ohne Neuaufbau nehmen, falls die besser ist.
                img2, _ = render.render(doc, lab, p, dpi=cfg["dpi"], threshold=cfg["threshold"],
                                        rebuild_barcodes=False)
                c2 = verify.check(doc, lab, img2)
                if len(c2.missing) < len(job.check.missing):
                    job.image, job.check, job.info = img2, c2, [t("Barcode-Neuaufbau verworfen (schlechter lesbar)")]
            if not job.check.ok:
                job.warnings.append(note("bad", "Barcode-Prüfung: {summary}", summary=job.check.summary()))
            if lab.kind == "unbekannt":
                guess = carrier_from_codes(job.check.source)
                if guess:
                    lab.kind, lab.title = guess[0], t("{title} (an Barcodes erkannt)", title=t(guess[1]))
                    lab.category = "paket"
                    p2 = render.plan(lab, media, forced_media, up, stamp)
                    if abs(p2.scale - p.scale) > 0.01 or p2.media is not p.media:
                        img2, notes2 = render.render(doc, lab, p2, dpi=cfg["dpi"], threshold=cfg["threshold"])
                        c2 = verify.check(doc, lab, img2)
                        if len(c2.missing) <= len(job.check.missing):
                            job.plan, job.image, job.check, job.info = p2, img2, c2, notes2
                            job.warnings = lab.notes + p2.warnings + (
                                [] if c2.ok else [note("bad", "Barcode-Prüfung: {summary}", summary=c2.summary())])
        job.image.info["dpi_target"] = cfg["dpi"]
        jobs.append(job)
    return jobs
