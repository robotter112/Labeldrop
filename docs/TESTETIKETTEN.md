# Echte Test-Etiketten (privat, nicht in diesem Repository)

`tests/run_samples.py`, `test_service.py`, `test_app_flow.py` und `test_dedupe.py` prüfen mit echten Etiketten im
Ordner `testlabels/`. Der liegt **nicht** in diesem, öffentlichen Repository:

- `eigene/` enthält echte Etiketten mit persönlichen Adressen.
- Die übrigen Dateien stammen von Dritten (Lizenz unklar), ein GLS-Handbuchauszug ist als vertraulich markiert.

Sie liegen im privaten Repository `Max/etikettomat-testlabels` auf git.fastm.de. `tools\einrichten.ps1` klont es
nach `testlabels/` (dort per `.gitignore` ausgenommen); von Hand:

```powershell
git clone https://git.fastm.de/Max/etikettomat-testlabels.git testlabels
```

Der Test-Runner im Home-Lab liest es mit einem Nur-Lese-Zugang, der nur für dieses eine Repository gilt (Secret
`TESTLABELS_TOKEN`). Weil sein Protokoll öffentlich ist, zeigt er von diesen Tests nur das Ergebnis
(`tests/run_all.py --oeffentlich`). Der Windows-Build auf GitHub bekommt die Etiketten nie.

Wer Etikettomat ohne Zugang zum privaten Repository testen will, kann Muster aus diesen Quellen laden:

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
