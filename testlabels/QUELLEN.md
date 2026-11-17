# Muster-Etiketten (nicht im Repository)

Der Ordner `testlabels/` wird von `tests/run_samples.py` benutzt, liegt aber **nicht** in Git:

- `eigene/` enthält echte Etiketten mit persönlichen Adressen.
- Die übrigen Dateien stammen von Dritten (Lizenz unklar), ein GLS-Handbuchauszug ist als vertraulich markiert.

Zum Wiederherstellen auf einem neuen PC den Ordner vom alten PC kopieren oder die Quellen neu laden:

| Ordner | Quelle |
|---|---|
| `dhl/` | github.com/manfred-mueller/DHLabel (Testlabel-Privat/-Business/-Retoure.pdf); dhl.de → Geschäftskunden → Leitcodierung (Muster-Labels „Max Mustermann“); github.com/typingbeaver/snake-label (`samples/`) |
| `deutsche_post/` | github.com/janheinrichmerker/latex-postage (sample-stamps.pdf, MUSTER-Vorschau); github.com/momu/xetex-briefvorlage-internetmarke; Seiten aus Post-Handbüchern (Einschreiben, International) |
| `dpd/` | api.dpd.ro/api/docs/examples (A4/A6-Beispiele); DPD Parcel Label Specification 2.4.1 (Beispielseiten) |
| `hermes/` | de-api-int.hermesworld.com/docs/downloads/factsheets (Customer Returns, FlexReturn, Parcel BC14/BC20) |
| `gls/` | GLS ShipIT Benutzerhandbuch (S. 155/156) – vertraulich, nur lokal |
| `ups/`, `usps/` | Pirate Ship Testetiketten (support.pirateship.com → „Can I print a test label“) |
| `amazon/` | developer-docs.amazon.com/amazon-shipping (Test Label Guide) |
| `zpl/`, `fedex/`, `ebay/`, `generic/`, `dhl_ecommerce_us/`, `dhl_global_forwarding/` | BinaryKits.Zpl, Shopify active_shipping, ebay-shipping-label-cropper, quarter-label, developer.dhl.com |
| `eigene/` | eigene Dateien (DHL-Retoure, Amazon-Rücksendung, Internetmarke Einschreiben) |
