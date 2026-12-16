"""Englische Texte. Schlüssel ist der deutsche Text aus dem Code (t("…"), tn(…), note(…), app.js t('…')), Wert die
Übersetzung mit denselben {Platzhaltern}. tests/test_i18n.py prüft, dass jeder benutzte Text hier steht, keiner
übrig ist und die Platzhalter passen. Marken- und Produktnamen (Internetmarke, DHL Paket, UPS …) bleiben, wie sie
sind, und stehen nicht hier; ebenso der Druckername „Versandetikett (Labeldrop)“.

Typografie: “…” statt gerader Anführungszeichen (die brächen HTML-Attribute), ’ als Apostroph, – und … wie im
Deutschen. Amerikanische Schreibweise.
"""

EN = {
    # ------------------------------------------------------------------ Infobereich, Fenster, Dateidialog
    "Labeldrop öffnen": "Open Labeldrop",
    "Einstellungen": "Settings",
    "Einstellungen (config.json)": "Settings (config.json)",
    "Archiv (gedruckte Etiketten)": "Archive (printed labels)",
    "Protokoll": "Log",
    "Nach Updates suchen": "Check for updates",
    "Labeldrop {v} neu starten": "Restart Labeldrop {v}",
    "Labeldrop {v} beenden": "Quit Labeldrop {v}",
    "Labeldrop {v} – Versandetiketten": "Labeldrop {v} – shipping labels",
    "Labeldrop – Versandetiketten": "Labeldrop – shipping labels",
    "Labeldrop im Hintergrund starten": "Start Labeldrop in the background",
    "Versandetiketten": "Shipping labels",
    "Versandetiketten wählen": "Choose shipping labels",
    "PDF / Bild": "PDF / image",
    "Alle Dateien": "All files",
    "Etikettomat heißt jetzt Labeldrop – aktualisiert auf {v}": "Etikettomat is now called Labeldrop – updated to {v}",
    "Labeldrop wurde auf {v} aktualisiert": "Labeldrop was updated to {v}",
    "{notice} (vorher {old}).": "{notice} (previously {old}).",
    "Drucker „{name}“ ist eingerichtet.": "Printer “{name}” is set up.",
    "Drucker nicht eingerichtet (Administratorrechte abgelehnt?) – Protokoll ansehen.":
        "Printer not set up (administrator rights declined?) – see the log.",

    # ------------------------------------------------------------------ Kopfzeile, Hinweise, Ablage
    "Laufende Version": "Running version",
    "Eingelegte Rolle": "Loaded roll",
    "Dateien hinzufügen": "Add files",
    "Helles Design": "Light theme",
    "Dunkles Design": "Dark theme",
    "Zurück zur Liste": "Back to the list",
    "<b>Version {v} ist installiert</b> – es läuft noch {running}. Ein Neustart übernimmt sie; die Liste bleibt "
    "dabei nicht erhalten.":
        "<b>Version {v} is installed</b> – {running} is still running. A restart switches to it; the list is not kept.",
    "Jetzt neu starten": "Restart now",
    "Was ist neu?": "What’s new?",
    "Jetzt installieren": "Install now",
    "Jetzt suchen": "Check now",
    "Versand-PDFs hierher ziehen": "Drag shipping PDFs here",
    "PDFs hierher ziehen": "Drag PDFs here",
    "oder aufs Desktop-Symbol · Rechtsklick → Senden an → Labeldrop · Download · Drucker „{printer}“":
        "or onto the desktop icon · right-click → Send to → Labeldrop · download · printer “{printer}”",
    "(oder auf das Desktop-Symbol ziehen, per Rechtsklick „Senden an → Labeldrop“,\nauf den Drucker „{printer}“ "
    "drucken, oder einfach herunterladen)":
        "(or drag them onto the desktop icon, right-click “Send to → Labeldrop”,\nprint to the printer “{printer}”, "
        "or simply download them)",
    "Dateien wählen …": "Choose files …",
    "Loslassen zum Hinzufügen": "Drop to add",
    "PDF, PNG, JPG oder GIF – auch mehrere oder ein ganzer Ordner":
        "PDF, PNG, JPG or GIF – several at once or a whole folder",
    "lese {n} Datei …": "reading {n} file …",
    "lese {n} Dateien …": "reading {n} files …",
    "{n} Etikett in der Liste": "{n} label in the list",
    "{n} Etiketten in der Liste": "{n} labels in the list",

    # ------------------------------------------------------------------ Etiketten in der Liste
    "{n} Code lesbar": "{n} code readable",
    "{n} Codes lesbar": "{n} codes readable",
    "{n} von {total} nicht lesbar": "{n} of {total} not readable",
    "keine Barcodes": "no barcodes",
    "{title}, Position {n}": "{title}, position {n}",
    "Ziehen zum Sortieren": "Drag to reorder",
    "{title} drucken": "Print {title}",
    "Etikett vergrößern": "Enlarge label",
    "Vergrößern": "Enlarge",
    "Seite {n}": "page {n}",
    ", S. {page}": ", p. {page}",
    "Nach vorne schieben": "Move forward",
    "Nach vorne": "Forward",
    "Nach hinten schieben": "Move back",
    "Nach hinten": "Back",
    "Etikett entfernen": "Remove label",
    "Entfernen": "Remove",
    "eingelegt": "loaded",
    "Rollenwechsel beim Drucken": "Roll change when printing",
    "{n} Etikett": "{n} label",
    "{n} Etiketten": "{n} labels",
    "{n} ausgewählt": "{n} selected",
    "nichts ausgewählt": "nothing selected",
    "Keine anhaken": "Untick all",
    "Alle anhaken": "Tick all",
    "Schneiden": "Cut",
    "Schneiden {roll}": "Cut {roll}",
    "Schnittvorschau": "Cut preview",
    "automatisch": "automatic",
    "automatisch (je Rolle)": "automatic (per roll)",
    "Nicht lesbar: {name}": "Cannot read: {name}",
    "Kein Etikett gefunden in {name}": "No label found in {name}",
    "Schon in der Liste: {name}": "Already in the list: {name}",
    "{n} von {total} Etiketten aus {name} waren schon in der Liste":
        "{n} of {total} labels from {name} were already in the list",
    "„{title}“ entfernt": "“{title}” removed",
    "„{title}“ auf {roll}": "“{title}” on {roll}",
    "Liste geleert": "List cleared",
    "Rückgängig": "Undo",
    "{text} – zum Nachdruck anhaken.": "{text} – tick it to print it again.",
    "Sieht nicht wie ein Versandetikett aus – kein Versanddienst, keine Barcodes. Mit der Lupe prüfen.":
        "Doesn’t look like a shipping label – no carrier, no barcodes. Check it with the magnifier.",
    "Sieht nicht wie ein Versandetikett aus (kein Versanddienst, keine Barcodes) – bitte mit der Lupe prüfen, ggf. "
    "anhaken":
        "Doesn’t look like a shipping label (no carrier, no barcodes) – please check it with the magnifier and tick "
        "it if needed",

    # ------------------------------------------------------------------ Großansicht eines Etiketts
    "Etikett groß ansehen": "View label enlarged",
    "Druckbild {title}": "Print image {title}",
    "Etikett {n} von {total}": "Label {n} of {total}",
    "Schließen": "Close",
    "Rolle": "Roll",
    "Rolle für dieses Etikett": "Roll for this label",
    "Maßstab": "Scale",
    "Barcode-Prüfung (im fertigen Druckbild gegengelesen)": "Barcode check (read back from the final print image)",
    "Keine maschinenlesbaren Codes im Original gefunden.": "No machine-readable codes found in the original.",
    "keine maschinenlesbaren Codes im Original": "no machine-readable codes in the original",
    "Barcodes OK: {summary}": "Barcodes OK: {summary}",
    "ACHTUNG: {summary}": "WARNING: {summary}",
    "Vorheriges": "Previous",
    "Nächstes": "Next",

    # ------------------------------------------------------------------ Drucken, Rollenwechsel
    "Drucken": "Print",
    "Drucken ({n})": "Print ({n})",
    "Drucke …": "Printing …",
    "Liste leeren": "Clear list",
    "Auswahl: {parts}": "Selected: {parts}",
    "Wird gedruckt: {parts}": "Will be printed: {parts}",
    "Nichts angehakt": "Nothing ticked",
    "Änderungen werden sofort gespeichert.": "Changes are saved immediately.",
    "Moment, es werden noch Dateien gelesen …": "One moment, files are still being read …",
    "Rolle wechseln": "Change roll",
    "Labeldrop – Rolle wechseln": "Labeldrop – change roll",
    "Als Nächstes: <b>{n} Etikett</b> auf der Rolle „{roll}“, {cut}.": "Next: <b>{n} label</b> on the roll “{roll}”, {cut}.",
    "Als Nächstes: <b>{n} Etiketten</b> auf der Rolle „{roll}“, {cut}.":
        "Next: <b>{n} labels</b> on the roll “{roll}”, {cut}.",
    "Als Nächstes: {n} Etikett auf der Rolle „{roll}“.": "Next: {n} label on the roll “{roll}”.",
    "Als Nächstes: {n} Etiketten auf der Rolle „{roll}“.": "Next: {n} labels on the roll “{roll}”.",
    "{n} Etikett auf der eingelegten Rolle ist schon gedruckt.": "{n} label on the loaded roll has already been printed.",
    "{n} Etiketten auf der eingelegten Rolle sind schon gedruckt.":
        "{n} labels on the loaded roll have already been printed.",
    "Bitte jetzt die Rolle {roll} einlegen.": "Please load the roll {roll} now.",
    "Bitte jetzt diese Rolle einlegen und dann OK klicken.\n(Abbrechen = diese Etiketten bleiben in der Liste.)":
        "Please load this roll now and click OK.\n(Cancel = these labels stay in the list.)",
    "Später": "Later",
    "Abbrechen": "Cancel",
    "Rolle ist eingelegt – drucken": "Roll is loaded – print",
    "drucke {n} Etikett auf {roll} …": "printing {n} label on {roll} …",
    "drucke {n} Etiketten auf {roll} …": "printing {n} labels on {roll} …",
    "Labeldrop ({n} Etikett)": "Labeldrop ({n} label)",
    "Labeldrop ({n} Etiketten)": "Labeldrop ({n} labels)",
    "Labeldrop (Nachdruck)": "Labeldrop (reprint)",
    "Labeldrop (Test)": "Labeldrop (test)",
    "Labeldrop – Druckfehler": "Labeldrop – print error",
    "{n} Etikett gedruckt": "{n} label printed",
    "{n} Etiketten gedruckt": "{n} labels printed",
    "{n} Etikett nachgedruckt": "{n} label printed again",
    "{n} Etiketten nachgedruckt": "{n} labels printed again",
    "Druckfehler: {error}": "Print error: {error}",
    "Gedruckt – aber die Schneide-Einstellung ließ sich nicht setzen (Treiber-Standard)":
        "Printed – but the cut setting could not be applied (driver default)",
    "Archivbilder fehlen – Nachdruck nicht möglich": "Archive images missing – cannot print again",
    "Der Nachdruck braucht <b>{n} Etikett</b> auf der Rolle „{roll}“. Bitte diese Rolle einlegen.":
        "The reprint needs <b>{n} label</b> on the roll “{roll}”. Please load this roll.",
    "Der Nachdruck braucht <b>{n} Etiketten</b> auf der Rolle „{roll}“. Bitte diese Rolle einlegen.":
        "The reprint needs <b>{n} labels</b> on the roll “{roll}”. Please load this roll.",

    # ------------------------------------------------------------------ Zuletzt gedruckt
    "Zuletzt gedruckt": "Recently printed",
    "Anklicken zum Ansehen – Nachdrucke aus dem Archiv": "Click to view – reprints come from the archive",
    "Druck von {time} ansehen: {text}": "View print from {time}: {text}",
    "Nochmal drucken": "Print again",
    "Noch nichts gedruckt. Rolle oben wählen, Etiketten anhaken, unten auf „Drucken“.":
        "Nothing printed yet. Choose the roll at the top, tick labels, then click “Print” at the bottom.",
    "Archivbild nicht mehr da": "Archive image gone",
    "Archivbild fehlt": "Archive image missing",
    "Druck {n} von {total}": "Print {n} of {total}",
    "Keine Archivbilder gespeichert.": "No archive images saved.",
    "Die Archivbilder sind nicht mehr da (Aufbewahrungsfrist) – Nachdruck nicht möglich.":
        "The archive images are gone (retention period) – cannot print again.",
    "{n} von {total} Archivbildern fehlen – nachgedruckt wird der Rest.":
        "{n} of {total} archive images are missing – the rest will be printed again.",
    "Neuerer": "Newer",
    "Älterer": "Older",

    # ------------------------------------------------------------------ Schneiden (Rollen, Schnitttest)
    "nach jedem Etikett schneiden": "cut after every label",
    "als Bogen (nur am Ende schneiden)": "as a sheet (cut only at the end)",
    "alle 5 Etiketten schneiden": "cut every 5 labels",
    "alle 10 Etiketten schneiden": "cut every 10 labels",
    "gar nicht schneiden": "don’t cut",
    "wie im Druckertreiber eingestellt": "as set in the printer driver",
    "Jedes": "Each",
    "Bogen": "Sheet",
    "Alle 5": "Every 5",
    "Alle 10": "Every 10",
    "Nie": "Never",
    "Treiber": "Driver",
    "jedes Etikett einzeln geschnitten": "each label cut separately",
    "als Bogen am Stück, ein Schnitt am Ende": "as one sheet, one cut at the end",
    "in Streifen à 5 geschnitten": "cut into strips of 5",
    "in Streifen à 10 geschnitten": "cut into strips of 10",
    "gar nicht geschnitten": "not cut at all",
    "Schnitttest": "Cut test",
    "2 Testetiketten mit dem eingestellten Schneide-Modus": "2 test labels with the selected cut mode",
    "2 Testetiketten auf der Rolle „{roll}“ drucken, Schneiden: <b>{cut}</b>. Ist diese Rolle eingelegt?":
        "Print 2 test labels on the roll “{roll}”, cut: <b>{cut}</b>. Is this roll loaded?",
    "2 Testetiketten drucken": "Print 2 test labels",
    "Labeldrop-Test {n}/{count}": "Labeldrop test {n}/{count}",
    "Schneiden: {mode}": "Cut: {mode}",
    "{n} Testetiketten auf {roll} gedruckt – Schneiden: {cut}": "{n} test labels printed on {roll} – cut: {cut}",
    "Testdruck: Schneide-Einstellung ließ sich nicht setzen": "Test print: the cut setting could not be applied",

    # ------------------------------------------------------------------ Standardrollen, Etikettenarten, Hinweise
    "Paket 102x152": "Parcel 102x152",
    "Brief 100x50": "Letter 100x50",
    "Amazon-Rücksendung": "Amazon return",
    "Unbekanntes Etikett": "Unknown label",
    "Paketetikett": "Parcel label",
    "{title} (an Barcodes erkannt)": "{title} (recognized by its barcodes)",
    "{n} Etiketten auf dieser Seite": "{n} labels on this page",
    "Seite ist ein Bild ohne erkennbares Etikett – ganze Seite": "Page is an image without a recognizable label – whole page",
    "Markenbogen: {n} Marken": "Stamp sheet: {n} stamps",
    "Etikett nicht eindeutig – bitte Vorschau prüfen": "Label detection uncertain – please check the preview",
    "Fußzeile „{text}“ weggelassen – mehr Platz fürs Etikett": "Footer “{text}” left out – more room for the label",
    "Barcode-Neuaufbau verworfen (schlechter lesbar)": "Barcode rebuild discarded (less readable)",
    "Barcode-Prüfung: {summary}": "Barcode check: {summary}",
    "Barcode-Prüfung nicht verfügbar": "barcode check not available",
    "keine Barcodes im Original gefunden": "no barcodes found in the original",
    "alle {n} Codes lesbar": "all {n} codes readable",
    "{n} von {total} Codes NICHT lesbar: {codes}": "{n} of {total} codes NOT readable: {codes}",
    "Briefmarke auf {pct} vergrößert – die Post verlangt Originalgröße (Einstellungen → Größe)":
        "Stamp enlarged to {pct} – Deutsche Post requires the original size (Settings → Size)",
    "Etikett auf {pct} vergrößert (füllt die Rolle)": "Label enlarged to {pct} (fills the roll)",
    "Briefmarke passt nicht 1:1 auf die Rolle – wird NICHT verkleinert gedruckt":
        "Stamp doesn’t fit the roll at 1:1 – it is NOT printed smaller",
    "Etikett wird auf {pct} verkleinert": "Label is scaled down to {pct}",

    # ------------------------------------------------------------------ Doppeldruck-Schutz
    " („{title}“, {file})": " (“{title}”, {file})",
    "Schon gedruckt am {when} – gleiche Sendungsnummer {number}{what}":
        "Already printed on {when} – same tracking number {number}{what}",
    "alle {n} Codes gleich": "all {n} codes identical",
    "gleicher Code": "same code",
    "Schon gedruckt am {when} – {same}{what}": "Already printed on {when} – {same}{what}",
    "Schon gedruckt am {when} – {shared} von {total} Codes gleich, keiner weicht ab{what}":
        "Already printed on {when} – {shared} of {total} codes identical, none differs{what}",
    "Diese Datei wurde schon am {when} gedruckt": "This file was already printed on {when}",

    # ------------------------------------------------------------------ Drucker
    "nicht gefunden": "not found",
    "angehalten": "paused",
    "Etiketten leer": "out of labels",
    "Fehler": "error",
    "bereit": "ready",
    "Papierformat „{form}“ gibt es im Treiber von „{printer}“ nicht.":
        "The driver of “{printer}” has no paper size “{form}”.",

    # ------------------------------------------------------------------ Einstellungen
    "Drucker": "Printer",
    "Etikettendrucker": "Label printer",
    "Status: {status} · {dpi} dpi": "Status: {status} · {dpi} dpi",
    "Etikettenrollen": "Label rolls",
    "Das Papierformat muss im Druckertreiber angelegt sein. Der Schneide-Modus gilt als Standard und lässt sich in "
    "der Liste pro Rolle umschalten. „Schnitttest“ druckt 2 Testetiketten mit genau diesem Modus.":
        "The paper size must exist in the printer driver. The cut mode is the default and can be switched per roll "
        "in the list. “Cut test” prints 2 test labels with exactly this mode.",
    "Name der Rolle": "Roll name",
    "Dieses Format fehlt im Treiber!": "This paper size is missing in the driver!",
    "Treiberformat": "Driver paper size",
    "Rolle entfernen": "Remove roll",
    "Weitere Rolle": "Another roll",
    "Format aus dem Treiber wählen": "Choose a paper size from the driver",
    "Neues Format": "New paper size",
    "Rolle hinzufügen": "Add roll",
    "Automatik": "Automation",
    "Download-Ordner beobachten": "Watch the Downloads folder",
    "Neue Versand-PDFs in „Downloads“ landen automatisch in der Liste. Rechnungen & Co. werden ignoriert.":
        "New shipping PDFs in “Downloads” land in the list automatically. Invoices and the like are ignored.",
    "Drucker „{name}“": "Printer “{name}”",
    "Aus Browser oder PDF-Viewer auf diesen Drucker drucken – z. B. die Amazon-Rücksendeseite.":
        "Print to this printer from a browser or PDF viewer – e.g. the Amazon return page.",
    "Heißt noch wie vor dem Umbenennen in Labeldrop und funktioniert weiter.":
        "Still has its name from before the rename to Labeldrop and keeps working.",
    "In „Versandetikett (Labeldrop)“ umbenennen": "Rename it to “Versandetikett (Labeldrop)”",
    "Windows fragt dafür nach Administratorrechten.": "Windows asks for administrator rights for this.",
    "Der Drucker ist nicht eingerichtet.": "The printer is not set up.",
    "Jetzt einrichten": "Set up now",
    "Wird eingerichtet …": "Setting up …",
    "Mit Windows starten": "Start with Windows",
    "Läuft unsichtbar im Infobereich, das Fenster öffnet sich bei Bedarf.":
        "Runs hidden in the notification area; the window opens when needed.",
    "Fenster nach dem Drucken offen lassen": "Keep the window open after printing",
    "Gedruckte Etiketten wandern nach „Zuletzt gedruckt“.": "Printed labels move to “Recently printed”.",
    "Doppeldruck-Schutz": "Duplicate protection",
    "Schon gedruckte Etiketten werden an ihren Codes erkannt (Sendungsnummer, Barcodes) – egal, wie die Datei heißt – "
    "markiert und nicht automatisch angehakt.":
        "Labels that were already printed are recognized by their codes (tracking number, barcodes) – whatever the "
        "file is called – marked and not ticked automatically.",
    "Virtueller Drucker ohne Vorschau": "Virtual printer without preview",
    "Druckaufträge auf „Versandetikett“ sofort drucken, wenn alle Barcodes geprüft sind und die Rolle passt.":
        "Print jobs sent to “Versandetikett” right away when all barcodes check out and the roll fits.",
    "Größe": "Size",
    "Paketetiketten vergrößern bis": "Enlarge parcel labels up to",
    "Kleinere Etiketten bekannter Versanddienste füllen die Rolle. DHL-A4-Labels werden ohnehin verkleinert.":
        "Smaller labels from known carriers fill the roll. DHL A4 labels are scaled down anyway.",
    "Vergrößern bis": "Enlarge up to",
    "DHL-Fußzeile weglassen": "Leave out the DHL footer",
    "Vermerke wie „Retoure@GKP · A4“ oder „Common Label …@DHL Business Portal“ am unteren Rand werden nicht "
    "mitgedruckt – das Etikett wird größer (z. B. 81 % statt 73 %). Gilt für neu hinzugefügte Etiketten.":
        "Notes like “Retoure@GKP · A4” or “Common Label …@DHL Business Portal” at the bottom edge are not printed – "
        "the label gets bigger (e.g. 81% instead of 73%). Applies to newly added labels.",
    "Briefmarken (Internetmarke)": "Stamps (Internetmarke)",
    "Die Post verlangt Originalgröße (AGB, Druck-FAQ) – größer auf eigenes Risiko. Nie verkleinert, "
    "Seitenverhältnis bleibt, der Matrixcode wird bei jedem Druck gegengelesen. Gilt für neu hinzugefügte Marken.":
        "Deutsche Post requires the original size (terms, printing FAQ) – larger at your own risk. Never scaled "
        "down, aspect ratio kept, the matrix code is read back on every print. Applies to newly added stamps.",
    "Briefmarken vergrößern": "Enlarge stamps",
    "Strichcodes in verkleinerten Paketetiketten werden – wo Platz ist – in Originalgröße gesetzt.":
        "Barcodes in scaled-down parcel labels are set at their original size where there is room.",
    "Darstellung": "Appearance",
    "Sprache": "Language",
    "Automatisch: wie die Anzeigesprache von Windows – Deutsch bei deutschem Windows, sonst Englisch.":
        "Automatic: follows the Windows display language – German for German Windows, otherwise English.",
    "Automatisch ({lang})": "Automatic ({lang})",
    "Design": "Theme",
    "Hell, Dunkel oder wie in Windows eingestellt": "Light, dark or as set in Windows",
    "Hell": "Light",
    "Dunkel": "Dark",
    "Wie Windows": "Same as Windows",
    "Archiv": "Archive",
    "Gedruckte Etiketten aufbewahren": "Keep printed labels",
    "Aufbewahren": "Keep",
    "30 Tage": "30 days",
    "90 Tage": "90 days",
    "1 Jahr": "1 year",
    "für immer": "forever",
    "Archiv öffnen": "Open archive",
    "Neue Versionen": "New versions",
    "Automatisch installieren": "Install automatically",
    "Melden": "Notify",
    "Nur melden": "Notify only",
    "Aus": "Off",
    "Labeldrop fragt alle 6 Stunden bei git.fastm.de nach einer neuen Version – übertragen werden nur IP-Adresse und "
    "Programmversion. Updates sind signiert und werden vor der Installation geprüft; automatisch installiert wird nur, "
    "wenn das Fenster zu und die Liste leer ist.":
        "Every 6 hours Labeldrop asks git.fastm.de for a new version – only the IP address and program version are "
        "sent. Updates are signed and verified before installation; they are installed automatically only when the "
        "window is closed and the list is empty.",
    "Aus dem Quellordner gestartet: neue Versionen werden nur gemeldet (holen mit „git pull“).":
        "Started from the source folder: new versions are only reported (get them with “git pull”).",
    "Update installieren": "Install update",
    "Trotzdem installieren": "Install anyway",
    "Labeldrop startet dafür neu – das <b>{n} Etikett</b> in der Liste wird dabei verworfen.":
        "Labeldrop restarts for this – the <b>{n} label</b> in the list will be discarded.",
    "Labeldrop startet dafür neu – die <b>{n} Etiketten</b> in der Liste werden dabei verworfen.":
        "Labeldrop restarts for this – the <b>{n} labels</b> in the list will be discarded.",
    "Über Labeldrop": "About Labeldrop",
    "Version {v}": "Version {v}",
    "Programm: {dir}": "Program: {dir}",
    "Einstellungen: {settings} · Archiv und Protokoll: {data}": "Settings: {settings} · archive and log: {data}",
    "Programm beenden und neu starten (z. B. nach einem Update)": "Quit and restart the program (e.g. after an update)",
    "Neu starten": "Restart",
    "Freie Software": "Free software",
    "© 2026 Max Berndt · GNU Affero General Public License 3.0 (AGPL-3.0): nutzen, weitergeben und verändern "
    "erlaubt, Änderungen müssen offen bleiben. Ohne Gewähr.":
        "© 2026 Max Berndt · GNU Affero General Public License 3.0 (AGPL-3.0): you may use, share and modify it; "
        "changes must stay open. No warranty.",
    "Lizenz": "License",
    "Quellcode": "Source code",
    "Fehler melden": "Report a bug",
    "Labeldrop {v} · Einstellungen werden sofort gespeichert": "Labeldrop {v} · settings are saved immediately",

    # ------------------------------------------------------------------ Updates: Status
    "heute {time}": "today {time}",
    "Die Suche nach Updates ist ausgeschaltet.": "Checking for updates is turned off.",
    "Suche nach Updates …": "Checking for updates …",
    "Labeldrop ist aktuell – zuletzt gesucht {when}.": "Labeldrop is up to date – last checked {when}.",
    "Noch nicht gesucht – das passiert kurz nach dem Start.": "Not checked yet – this happens shortly after startup.",
    "Version {v} ist verfügbar ({size}).": "Version {v} is available ({size}).",
    "Version {v} ist verfügbar.": "Version {v} is available.",
    "Version {v} ist veröffentlicht – im Quellordner mit „git pull“ holen.":
        "Version {v} is released – get it with “git pull” in the source folder.",
    "Lade Version {v} … {pct}": "Downloading version {v} … {pct}",
    "Version {v} wird geladen … {pct}": "Downloading version {v} … {pct}",
    "Version {v} ist geladen und geprüft – wird installiert, sobald das Fenster geschlossen und die Liste leer ist.":
        "Version {v} is downloaded and verified – it will be installed once the window is closed and the list is "
        "empty.",
    "Version {v} ist geladen und geprüft.": "Version {v} is downloaded and verified.",
    "Version {v} ist bereit und wird installiert, sobald du das Fenster schließt.":
        "Version {v} is ready and will be installed when you close the window.",
    "Version {v} ist bereit.": "Version {v} is ready.",
    "Installiere Version {v} – Labeldrop startet gleich neu.": "Installing version {v} – Labeldrop will restart shortly.",
    "{error} (zuletzt versucht {when})": "{error} (last tried {when})",

    # ------------------------------------------------------------------ Updates: Fehler
    "unerwartete Adresse im Release: {url}": "Unexpected address in the release: {url}",
    "Update-Server antwortet mit Fehler {code}": "Update server responded with error {code}",
    "Update-Server nicht erreichbar": "Update server not reachable",
    "Antwort des Update-Servers zu groß": "Update server response too large",
    "Antwort des Update-Servers nicht lesbar": "Update server response unreadable",
    "Download-Adresse nicht bestimmbar": "Download address could not be determined",
    "Update-Daten im Release fehlen": "Update data missing from the release",
    "Update {tag} nicht vertrauenswürdig: {reason}": "Update {tag} not trustworthy: {reason}",
    "Update-Daten unvollständig": "Update data incomplete",
    "Update-Daten ungültig": "Update data invalid",
    "Setup für {v} fehlt im Release": "Setup for {v} missing from the release",
    "unerwartete Download-Adresse": "Unexpected download address",
    "Download größer als angekündigt": "Download larger than announced",
    "Download beschädigt (Prüfsumme falsch) – wird später neu geladen":
        "Download damaged (wrong checksum) – it will be downloaded again later",
    "Download abgebrochen – wird später wiederholt": "Download interrupted – it will be retried later",
    "Setup ließ sich nicht starten ({reason})": "Setup could not be started ({reason})",
    # Signaturprüfung (Grund hinter „nicht vertrauenswürdig: …“)
    "Signatur abgeschnitten": "signature truncated",
    "nur ssh-ed25519-Schlüssel werden unterstützt": "only ssh-ed25519 keys are supported",
    "kein gültiger Ed25519-Schlüssel": "not a valid Ed25519 key",
    "keine SSH-Signatur": "not an SSH signature",
    "Signatur nicht lesbar": "signature unreadable",
    "keine SSHSIG-Signatur": "not an SSHSIG signature",
    "unbekannte SSHSIG-Version": "unknown SSHSIG version",
    "Daten hinter der Signatur": "data after the signature",
    "falscher Namensraum ({ns})": "wrong namespace ({ns})",
    "unbekanntes Hashverfahren": "unknown hash algorithm",
    "Signatur stammt nicht vom Herausgeber (unbekannter Schlüssel)": "signature is not from the publisher (unknown key)",
    "keine Ed25519-Signatur": "not an Ed25519 signature",
    "Signatur ungültig – Datei verändert?": "signature invalid – file modified?",
}
