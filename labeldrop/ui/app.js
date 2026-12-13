/* Labeldrop – Oberfläche. Spricht über window.pywebview.api mit dem Python-Teil (service.py). */
'use strict';

const $ = (sel) => document.querySelector(sel);
const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const api = () => window.pywebview.api;

const I = {
  plus: '<path d="M12 5v14M5 12h14"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
  moon: '<path d="M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z"/>',
  sliders: '<path d="M4 6h9M17 6h3M4 12h3M11 12h9M4 18h11M19 18h1"/><circle cx="15" cy="6" r="2"/><circle cx="9" cy="12" r="2"/><circle cx="17" cy="18" r="2"/>',
  upload: '<path d="M12 15V4M7 9l5-5 5 5"/><path d="M4 15v4a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-4"/>',
  scissors: '<circle cx="6" cy="6" r="3"/><circle cx="6" cy="18" r="3"/><path d="M20 4L8.1 15.9M14.5 14.5L20 20M8.1 8.1L12 12"/>',
  zoom: '<circle cx="11" cy="11" r="6.5"/><path d="M20 20l-4.2-4.2M11 8.5v5M8.5 11h5"/>',
  trash: '<path d="M4 7h16M9 7V4.5h6V7M6.5 7l1 13h9l1-13M10 11v6M14 11v6"/>',
  left: '<path d="M15 6l-6 6 6 6"/>',
  right: '<path d="M9 6l6 6-6 6"/>',
  check: '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
  alert: '<path d="M12 3l9.5 17h-19z"/><path d="M12 10v4M12 17.5v.01"/>',
  x: '<path d="M6 6l12 12M18 6L6 18"/>',
  printer: '<path d="M7 9V3h10v6"/><rect x="3" y="9" width="18" height="8" rx="2"/><path d="M7 14h10v7H7z"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  roll: '<circle cx="9" cy="12" r="6"/><circle cx="9" cy="12" r="2"/><path d="M9 6h11v12H9"/>',
  lock: '<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>',
  folder: '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 7.5v.01"/>',
};
const ic = (name, size = 18, extra = '') => `<svg viewBox="0 0 24 24" width="${size}" height="${size}" aria-hidden="true" class="ic ${extra}">${I[name]}</svg>`;
const grip = '<svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true" style="fill:currentColor"><circle cx="9" cy="6" r="1.6"/><circle cx="15" cy="6" r="1.6"/><circle cx="9" cy="12" r="1.6"/><circle cx="15" cy="12" r="1.6"/><circle cx="9" cy="18" r="1.6"/><circle cx="15" cy="18" r="1.6"/></svg>';
const logo = '<svg viewBox="0 0 40 40" width="36" height="36" aria-hidden="true"><rect x="2" y="6" width="36" height="28" rx="6" fill="#ffcc00"/><g fill="#1c1600"><rect x="8" y="13" width="2" height="14"/><rect x="12" y="13" width="4" height="14"/><rect x="18" y="13" width="2" height="14"/><rect x="22" y="13" width="3" height="14"/><rect x="27" y="13" width="2" height="14"/><rect x="31" y="13" width="2" height="14"/></g></svg>';

let S = null;          // Zustand aus Python
let SET = null;        // Einstellungen
let view = 'main';     // main | settings
const thumbs = new Map();
let lastMsg = 0, toastTimer = null, dragId = null, dragRoll = null, fileDrag = 0, busy = false;
let modal = null;      // {type, ...}

/* ------------------------------------------------------------------ Laden */
let refreshing = false, again = false;
async function refresh() {
  if (refreshing) { again = true; return; }
  refreshing = true;
  try {
    S = await api().state();
    applyTheme(S.theme);
    render();
    loadThumbs();
    showMessage();
  } catch (e) { console.error(e); }
  refreshing = false;
  if (again) { again = false; refresh(); }
}
window.etk = { refresh, openSettings: () => openSettings() };
window.addEventListener('pywebviewready', refresh);

function applyTheme(t) {
  const dark = t === 'system' ? matchMedia('(prefers-color-scheme: dark)').matches : t !== 'light';
  document.documentElement.dataset.theme = dark ? 'dark' : 'light';
}

async function loadThumbs() {
  for (const g of S.groups) for (const c of g.items) {
    if (thumbs.has(c.id)) continue;
    thumbs.set(c.id, null);
    const url = await api().thumb(c.id);
    if (!url) { thumbs.delete(c.id); continue; }
    thumbs.set(c.id, url);
    const img = document.querySelector(`img[data-thumb="${c.id}"]`);
    if (img) { img.src = url; img.hidden = false; const ph = img.previousElementSibling; if (ph) ph.remove(); }
  }
}

/* ------------------------------------------------------------------ Darstellung */
function render() {
  renderTop();
  renderNotice();
  $('#view-main').hidden = view !== 'main';
  $('#view-settings').hidden = view !== 'settings';
  if (view === 'main') { renderDrop(); renderGroups(); renderHistory(); }
  else if ($('#updbox') && S.update) { const h = updateBox(S.update); if ($('#updbox').innerHTML !== h) $('#updbox').innerHTML = h; }
  renderBar();
}

function renderTop() {
  const p = S.printer;
  const rolls = S.rolls.map((r) => `<button type="button" data-act="loaded" data-roll="${esc(r.id)}" aria-pressed="${r.id === S.loaded}">${esc(r.name)}</button>`).join('');
  const dark = document.documentElement.dataset.theme === 'dark';
  $('#top').innerHTML = `
    <div class="brand">${logo}<div><div class="brand-name">Labeldrop <span class="ver" title="Laufende Version">${esc(S.version)}</span></div>
      <div class="status"><span class="dot ${p.ok ? '' : 'bad'}"></span>${esc(p.name)} · ${esc(p.status)}</div></div></div>
    <div class="cutctl" role="group" aria-label="Eingelegte Rolle"><span class="muted small">Eingelegte Rolle</span><div class="seg big">${rolls}</div></div>
    <span class="spacer"></span>
    ${view === 'main'
      ? `<button type="button" class="btn" data-act="pick">${ic('plus')}Dateien hinzufügen</button>
         <button type="button" class="btn icon" data-act="theme" aria-label="${dark ? 'Helles Design' : 'Dunkles Design'}" title="${dark ? 'Helles Design' : 'Dunkles Design'}">${ic(dark ? 'sun' : 'moon', 20)}</button>
         <button type="button" class="btn icon" data-act="settings" aria-label="Einstellungen" title="Einstellungen">${ic('sliders', 20)}</button>`
      : `<button type="button" class="btn" data-act="back">${ic('left')}Zurück zur Liste</button>`}`;
}

function renderNotice() {
  const r = S.restart, b = S.update && S.update.banner;
  let html = '';
  if (r) {
    html = `<div class="notice">${ic('info', 20)}<span><b>Version ${esc(r.on_disk)} ist installiert</b> – es läuft noch ${esc(r.running)}. Ein Neustart übernimmt sie; die Liste bleibt dabei nicht erhalten.</span>
      <button type="button" class="btn" data-act="restart">Jetzt neu starten</button></div>`;
  } else if (b) {
    html = `<div class="notice">${ic('info', 20)}<span>${esc(b.text)}</span>
      ${b.page ? '<button type="button" class="btn flat" data-act="open-page" data-page="releases">Was ist neu?</button>' : ''}
      ${b.can_install ? '<button type="button" class="btn" data-act="update-install">Jetzt installieren</button>' : ''}</div>`;
  }
  $('#notice').hidden = !html;
  if ($('#notice').innerHTML !== html) $('#notice').innerHTML = html;
}

function updateBox(u) {
  if (!u) return '';
  const busy = u.status === 'suche' || u.status === 'laedt' || u.status === 'installiere';
  return `<div class="lbl"><b>Status</b><span>${esc(u.text)}</span></div>
    ${u.banner && u.banner.can_install ? '<button type="button" class="btn" data-act="update-install">Jetzt installieren</button>' : ''}
    <button type="button" class="btn" data-act="update-check" ${busy ? 'disabled' : ''}>Jetzt suchen</button>`;
}

function renderDrop() {
  const pend = S.pending ? `<span class="chip"><span class="spin"></span>lese ${S.pending} Datei${S.pending > 1 ? 'en' : ''} …</span>` : '';
  if (!S.total_items) {
    $('#drop').innerHTML = `<div class="empty">${ic('upload', 54)}
      <strong>Versand-PDFs hierher ziehen</strong>
      <span class="muted">oder aufs Desktop-Symbol · Rechtsklick → Senden an → Labeldrop · Download · Drucker „${esc(S.virtual_printer)}“</span>
      <button type="button" class="btn" data-act="pick">${ic('plus')}Dateien wählen …</button>${pend}</div>`;
    return;
  }
  $('#drop').innerHTML = `<div class="dropzone">${ic('upload', 28)}
    <div class="dropzone-text"><strong>PDFs hierher ziehen</strong>
    <span class="muted small">oder aufs Desktop-Symbol · Rechtsklick → Senden an → Labeldrop · Download · Drucker „${esc(S.virtual_printer)}“</span></div>
    ${pend}<span class="muted small">${S.total_items} Etikett${S.total_items === 1 ? '' : 'en'} in der Liste</span></div>`;
}

function stripHtml(g) {
  const sel = g.items.filter((c) => c.checked);
  if (!sel.length) return '';
  const landscape = g.w_mm > g.h_mm;
  const w = landscape ? 24 : 15, h = landscape ? 12 : 22;
  const max = 40;
  let out = '';
  sel.slice(0, max).forEach((c, k) => {
    const last = k === sel.length - 1;
    const cut = g.cut === 'jedes' || (g.cut === 'alle5' && ((k + 1) % 5 === 0 || last)) || (g.cut === 'alle10' && ((k + 1) % 10 === 0 || last)) || (g.cut === 'bogen' && last);
    out += `<span class="mini" style="width:${w}px;height:${h}px"></span>`;
    if (cut) out += `<span class="cutmark">${ic('scissors', 13)}</span>`;
    else if (!last) out += `<span class="join" style="height:${h}px"></span>`;
  });
  if (sel.length > max) out += `<span class="muted small" style="margin-left:6px">+${sel.length - max}</span>`;
  return out;
}

function noteHtml(n) { return `<span class="note ${esc(n.kind)}">${esc(n.text)}</span>`; }

function cardHtml(g, c) {
  const url = thumbs.get(c.id);
  const landscape = g.w_mm > g.h_mm;
  const th = landscape ? 'max-height:110px' : 'max-height:210px';
  const phW = landscape ? 180 : 130, phH = Math.round(phW * g.h_mm / g.w_mm);
  const codes = c.codes_total
    ? `<span class="chip ${c.codes_ok ? 'ok' : 'bad'}">${ic(c.codes_ok ? 'check' : 'alert', 13)}${c.codes_ok ? `${c.codes_total} Code${c.codes_total > 1 ? 's' : ''} lesbar` : `${c.codes_missing} von ${c.codes_total} nicht lesbar`}</span>`
    : (c.kind === 'internetmarke' ? '' : `<span class="chip bad">${ic('alert', 13)}keine Barcodes</span>`);
  const warnb = c.notes.some((n) => n.kind === 'bad');
  return `<article class="card ${c.checked ? '' : 'off'} ${warnb ? 'warnb' : ''}" draggable="true" data-id="${esc(c.id)}" data-roll="${esc(g.id)}" aria-label="${esc(c.title)}, Position ${c.n}">
    <div class="card-head">
      <span class="grip" title="Ziehen zum Sortieren">${grip}</span>
      <span class="num">${c.n}</span>
      <input type="checkbox" data-act="toggle" data-id="${esc(c.id)}" ${c.checked ? 'checked' : ''} aria-label="${esc(c.title)} drucken">
      <span class="card-title" data-act="toggle-label" data-id="${esc(c.id)}">${esc(c.title)}</span>
    </div>
    <div class="thumb" data-act="zoom" data-id="${esc(c.id)}">
      ${url ? '' : `<span class="ph" style="width:${phW}px;height:${phH}px"></span>`}
      <img data-thumb="${esc(c.id)}" alt="" style="${th}" ${url ? `src="${url}"` : 'hidden'}>
      <button type="button" class="zoom" data-act="zoom" data-id="${esc(c.id)}" aria-label="Etikett vergrößern" title="Vergrößern">${ic('zoom', 20)}</button>
    </div>
    <span class="file" title="${esc(c.file)}">${esc(c.file)}${c.page > 1 || g.items.some((x) => x.file === c.file && x.id !== c.id) ? ` · Seite ${c.page}` : ''}</span>
    <div class="pills"><span class="chip">${esc(c.scale)}</span>${codes}</div>
    ${c.notes.map(noteHtml).join('')}
    <div class="card-actions">
      <button type="button" class="btn" data-act="move" data-dir="-1" data-id="${esc(c.id)}" aria-label="Nach vorne schieben" title="Nach vorne">${ic('left')}</button>
      <button type="button" class="btn" data-act="move" data-dir="1" data-id="${esc(c.id)}" aria-label="Nach hinten schieben" title="Nach hinten">${ic('right')}</button>
      <span class="spacer"></span>
      <button type="button" class="btn del" data-act="remove" data-id="${esc(c.id)}" aria-label="Etikett entfernen" title="Entfernen">${ic('trash', 19)}</button>
    </div>
  </article>`;
}

function renderGroups() {
  const groups = S.groups.filter((g) => g.count > 0);
  $('#groups').innerHTML = groups.map((g) => {
    const cuts = S.cut_modes.map((m) => `<button type="button" data-act="cut" data-roll="${esc(g.id)}" data-mode="${m.id}" aria-pressed="${g.cut === m.id}">${esc(m.label)}</button>`).join('');
    const all = g.selected === g.count;
    return `<section class="panel" aria-label="${esc(g.name)}">
      <div class="group-head">
        <h2>${esc(g.name)}</h2>
        ${g.loaded ? '<span class="chip ok">eingelegt</span>' : (g.selected ? '<span class="chip warn">Rollenwechsel beim Drucken</span>' : '')}
        <span class="muted small">${g.count} Etikett${g.count === 1 ? '' : 'en'} · ${g.selected} ausgewählt</span>
        <button type="button" class="btn flat" style="min-height:34px;padding:0 10px;font-size:13px" data-act="all" data-roll="${esc(g.id)}" data-value="${all ? 0 : 1}">${all ? 'Keine' : 'Alle'} anhaken</button>
        <span class="spacer"></span>
        <div class="cutctl">${ic('scissors', 18, 'muted')}<span class="muted small">Schneiden</span><div class="seg" role="group" aria-label="Schneiden ${esc(g.name)}">${cuts}</div></div>
      </div>
      <div class="strip"><span class="small muted" style="font-weight:600">Schnittvorschau</span>
        <div class="strip-labels">${stripHtml(g)}</div>
        <span class="small muted">${g.selected ? `${g.selected} ausgewählt · ${esc(g.cut_text)}` : 'nichts ausgewählt'}</span></div>
      <div class="cards ${g.w_mm > g.h_mm ? 'stamps' : ''}">${g.items.map((c) => cardHtml(g, c)).join('')}</div>
    </section>`;
  }).join('');
}

function renderHistory() {
  const h = S.history;
  $('#history').hidden = !h.length && !S.total_items;
  $('#history').innerHTML = `<div class="history-head">${ic('clock', 18, 'muted')}<h2>Zuletzt gedruckt</h2><span class="muted small">Nachdrucke aus dem Archiv</span></div>
    ${h.length ? h.map((e) => `<div class="hrow"><time>${esc(e.time)}</time><b>${esc(e.text)}</b><span class="muted small">${esc(e.cut)}</span>
      <span class="titles" title="${esc(e.titles)}">${esc(e.titles)}</span>
      <button type="button" class="btn" style="min-height:38px" data-act="reprint" data-id="${esc(e.id)}">${ic('printer', 16)}Nochmal drucken</button></div>`).join('')
      : '<span class="muted small">Noch nichts gedruckt. Rolle oben wählen, Etiketten anhaken, unten auf „Drucken“.</span>'}`;
}

function renderBar() {
  if (view !== 'main') {
    $('#bar').innerHTML = `<span class="sel muted">Änderungen werden sofort gespeichert.</span>
      <button type="button" class="btn" data-act="back">${ic('left')}Zurück zur Liste</button>`;
    return;
  }
  $('#bar').innerHTML = `<span class="sel">${esc(S.selection_text)}</span>
    <button type="button" class="btn" data-act="clear" ${S.total_items ? '' : 'disabled'}>${ic('trash')}Liste leeren</button>
    <button type="button" class="btn primary" data-act="print" ${S.selected && !busy ? '' : 'disabled'}>${ic('printer', 20)}${busy ? 'Drucke …' : (S.selected ? `Drucken (${S.selected})` : 'Drucken')}</button>`;
}

/* ------------------------------------------------------------------ Meldungen */
function showMessage() {
  const m = S.message;
  if (!m || m.id === lastMsg) return;
  lastMsg = m.id;
  const t = $('#toast');
  t.className = `toast ${m.kind === 'ok' ? '' : esc(m.kind)}`;
  t.innerHTML = `${ic(m.kind === 'ok' ? 'check' : 'alert', 18)}<span>${esc(m.text)}</span>${m.undo && S.can_undo ? '<button type="button" data-act="undo">Rückgängig</button>' : ''}`;
  t.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { t.hidden = true; }, m.kind === 'ok' ? 5000 : 9000);
}

/* ------------------------------------------------------------------ Dialoge */
function closeModal() { modal = null; $('#modal').hidden = true; $('#modal').innerHTML = ''; }

function showSwap(sw) {
  modal = { type: 'swap', roll: sw.roll };
  $('#modal').innerHTML = `<div class="dialog" role="dialog" aria-modal="true" aria-labelledby="dlg-t">
    <div style="display:flex;align-items:center;gap:12px">${ic('roll', 30)}<h3 id="dlg-t">Rolle wechseln</h3></div>
    <p>Als Nächstes: <b>${sw.count} Etikett${sw.count === 1 ? '' : 'en'}</b> auf der Rolle „${esc(sw.name)}“, ${esc(sw.cut)}.</p>
    <p class="muted">${sw.printed ? `${sw.printed} Etikett${sw.printed === 1 ? '' : 'en'} auf der eingelegten Rolle sind schon gedruckt. ` : ''}Bitte jetzt die Rolle ${esc(sw.name)} einlegen.</p>
    <div class="actions"><button type="button" class="btn" data-act="modal-close">Später</button>
    <button type="button" class="btn primary" data-act="swap-ok" data-roll="${esc(sw.roll)}">Rolle ist eingelegt – drucken</button></div></div>`;
  $('#modal').hidden = false;
  $('#modal .primary').focus();
}

function showConfirm(title, text, okLabel, onOk) {
  modal = { type: 'confirm', onOk };
  $('#modal').innerHTML = `<div class="dialog" role="dialog" aria-modal="true" aria-labelledby="dlg-t">
    <h3 id="dlg-t">${esc(title)}</h3><p>${text}</p>
    <div class="actions"><button type="button" class="btn" data-act="modal-close">Abbrechen</button>
    <button type="button" class="btn primary" data-act="confirm-ok">${esc(okLabel)}</button></div></div>`;
  $('#modal').hidden = false;
  $('#modal .primary').focus();
}

async function showZoom(id) {
  const d = await api().details(id);
  if (!d) return;
  const g = S.groups.find((x) => x.items.some((c) => c.id === id));
  const pos = g ? g.items.findIndex((c) => c.id === id) : 0;
  modal = { type: 'zoom', id, group: g ? g.id : null };
  const rollOpts = S.rolls.map((r) => `<option value="${esc(r.id)}" ${r.id === d.roll ? 'selected' : ''}>${esc(r.name)}</option>`).join('');
  const codes = d.codes.length
    ? d.codes.map((c) => `<div class="code">${ic(c.ok ? 'check' : 'alert', 16, c.ok ? 'ok' : 'bad')}<span><b>${esc(c.format)}</b> ${esc(c.text)}</span></div>`).join('')
    : '<span class="note bad">Keine maschinenlesbaren Codes im Original gefunden.</span>';
  $('#modal').innerHTML = `<div class="zoombox" role="dialog" aria-modal="true" aria-label="Etikett groß ansehen">
    <div class="zoom-img"><img src="${d.image}" alt="Druckbild ${esc(d.title)}"></div>
    <div class="zoom-info">
      <div style="display:flex;align-items:flex-start;gap:10px">
        <div style="flex:1;min-width:0;display:flex;flex-direction:column;gap:4px">
          <span class="small muted" style="font-weight:600">${g ? `Etikett ${pos + 1} von ${g.items.length} · ${esc(g.name)}` : ''}</span>
          <h3>${esc(d.title)}</h3><span class="small muted" style="overflow-wrap:anywhere">${esc(d.file)} · Seite ${d.page}</span>
        </div>
        <button type="button" class="btn icon" data-act="modal-close" aria-label="Schließen">${ic('x', 20)}</button>
      </div>
      <div class="kv">
        <div><span class="small muted">Rolle</span><select data-act="item-roll" data-id="${esc(id)}" aria-label="Rolle für dieses Etikett">${rollOpts}</select></div>
        <div><span class="small muted">Maßstab</span><b>${esc(d.scale)}</b></div>
      </div>
      <div class="codes"><span class="small muted" style="font-weight:600">Barcode-Prüfung (im fertigen Druckbild gegengelesen)</span>${codes}</div>
      ${d.notes.map(noteHtml).join('')}
      <div style="display:flex;flex-wrap:wrap;gap:8px;margin-top:auto">
        <button type="button" class="btn" data-act="zoom-step" data-dir="-1">${ic('left')}Vorheriges</button>
        <button type="button" class="btn" data-act="zoom-step" data-dir="1">Nächstes${ic('right')}</button>
        <span class="spacer"></span>
        <button type="button" class="btn danger" data-act="zoom-remove" data-id="${esc(id)}">${ic('trash')}Entfernen</button>
      </div>
    </div></div>`;
  $('#modal').hidden = false;
}

/* ------------------------------------------------------------------ Einstellungen */
async function openSettings() {
  view = 'settings';
  SET = await api().settings();
  render();
  renderSettings();
  window.scrollTo(0, 0);
}

function sw(key, on, title, desc, extra = '') {
  return `<div class="srow"><div class="lbl"><b>${esc(title)}</b><span>${desc}</span>${extra}</div>
    <button type="button" class="switch" role="switch" aria-checked="${!!on}" aria-label="${esc(title)}" data-act="set" data-key="${key}" data-value="${on ? 0 : 1}"><span></span></button></div>`;
}

// Hinweis unter dem Schalter des virtuellen Druckers: fehlt er – oder heißt er noch wie bei Etikettomat?
function virtualPrinterHint(s) {
  if (s.virtual_printer_legacy && s.virtual_printer_exists) {
    return `<span class="muted small">Heißt noch wie vor dem Umbenennen in Labeldrop und funktioniert weiter. <button type="button" class="linkbtn" data-act="printer-setup">In „Versandetikett (Labeldrop)“ umbenennen</button> – Windows fragt dafür nach Administratorrechten.</span>`;
  }
  if (!s.virtual_printer_exists) {
    return `<span style="color:var(--warn)">Der Drucker ist nicht eingerichtet. <button type="button" class="linkbtn" data-act="printer-setup">Jetzt einrichten</button></span>`;
  }
  return '';
}

function renderSettings() {
  const s = SET;
  const formOpts = (sel) => s.forms.map((f) => `<option value="${esc(f.name)}" ${f.name === sel ? 'selected' : ''}>${esc(f.name)} (${f.w_mm} × ${f.h_mm} mm)</option>`).join('');
  const rolls = s.rolls.map((r) => `<div class="srow">
      <div class="lbl"><input type="text" value="${esc(r.name)}" data-act="roll-name" data-id="${esc(r.id)}" aria-label="Name der Rolle" style="max-width:260px">
        <span>${r.form_ok ? '' : '<b style="color:var(--bad)">Dieses Format fehlt im Treiber!</b> '}${r.w_mm} × ${r.h_mm} mm</span></div>
      <select data-act="roll-form" data-id="${esc(r.id)}" aria-label="Treiberformat">${formOpts(r.form)}</select>
      <div class="cutctl"><span class="muted small">Schneiden</span><div class="seg">${s.cut_modes.map((m) => `<button type="button" data-act="roll-cut" data-id="${esc(r.id)}" data-mode="${m.id}" aria-pressed="${r.cut === m.id}">${esc(m.label)}</button>`).join('')}</div></div>
      <button type="button" class="btn" data-act="testprint" data-roll="${esc(r.id)}" title="2 Testetiketten mit dem eingestellten Schneide-Modus">${ic('printer', 16)}Schnitttest</button>
      ${s.rolls.length > 1 ? `<button type="button" class="btn icon flat" data-act="roll-remove" data-id="${esc(r.id)}" aria-label="Rolle entfernen" title="Rolle entfernen">${ic('trash', 18)}</button>` : ''}
    </div>`).join('');
  const themes = [['light', 'Hell'], ['dark', 'Dunkel'], ['system', 'Wie Windows']].map(([id, l]) => `<button type="button" data-act="set" data-key="theme" data-value="${id}" aria-pressed="${s.theme === id}">${l}</button>`).join('');
  $('#view-settings').innerHTML = `<div class="settings">
    <h1 style="margin:4px 0 0;font-size:22px">Einstellungen</h1>
    <section class="panel"><h2>Drucker</h2>
      <div class="srow"><div class="lbl"><b>Etikettendrucker</b><span>Status: ${esc(S.printer.status)} · ${esc(s.dpi)} dpi</span></div>
      <select data-act="set-select" data-key="printer" aria-label="Drucker">${s.printers.map((p) => `<option ${p === s.printer ? 'selected' : ''}>${esc(p)}</option>`).join('')}</select></div>
    </section>
    <section class="panel"><h2>Etikettenrollen</h2>
      <span class="muted small">Das Papierformat muss im Druckertreiber angelegt sein. Der Schneide-Modus gilt als Standard und lässt sich in der Liste pro Rolle umschalten. „Schnitttest“ druckt 2 Testetiketten mit genau diesem Modus.</span>
      ${rolls}
      <div class="srow"><div class="lbl"><b>Weitere Rolle</b><span>Format aus dem Treiber wählen</span></div>
        <select id="newform" aria-label="Neues Format">${formOpts('')}</select>
        <button type="button" class="btn" data-act="roll-add">${ic('plus')}Rolle hinzufügen</button></div>
    </section>
    <section class="panel"><h2>Automatik</h2>
      ${sw('watch_downloads', s.watch_downloads, 'Download-Ordner beobachten', 'Neue Versand-PDFs in „Downloads“ landen automatisch in der Liste. Rechnungen & Co. werden ignoriert.')}
      ${sw('accept_virtual_printer', s.accept_virtual_printer, `Drucker „${s.virtual_printer}“`, 'Aus Browser oder PDF-Viewer auf diesen Drucker drucken – z. B. die Amazon-Rücksendeseite.', virtualPrinterHint(s))}
      ${sw('autostart', s.autostart, 'Mit Windows starten', 'Läuft unsichtbar im Infobereich, das Fenster öffnet sich bei Bedarf.')}
      ${sw('keep_open', s.keep_open, 'Fenster nach dem Drucken offen lassen', 'Gedruckte Etiketten wandern nach „Zuletzt gedruckt“.')}
      ${sw('dedupe', s.dedupe, 'Doppeldruck-Schutz', 'Schon gedruckte Etiketten werden an ihren Codes erkannt (Sendungsnummer, Barcodes) – egal, wie die Datei heißt – markiert und nicht automatisch angehakt.')}
      ${sw('autoprint_virtual_printer', s.autoprint_virtual_printer, 'Virtueller Drucker ohne Vorschau', 'Druckaufträge auf „Versandetikett“ sofort drucken, wenn alle Barcodes geprüft sind und die Rolle passt.')}
    </section>
    <section class="panel"><h2>Größe</h2>
      <div class="srow"><div class="lbl"><b>Paketetiketten vergrößern bis</b><span>Kleinere Etiketten bekannter Versanddienste füllen die Rolle. DHL-A4-Labels werden ohnehin verkleinert.</span></div>
        <input type="range" min="100" max="150" step="5" value="${s.max_upscale}" data-act="set-range" data-key="max_upscale" aria-label="Vergrößern bis">
        <b style="min-width:58px">${s.max_upscale} %</b></div>
      ${sw('trim_dhl_footer', s.trim_dhl_footer, 'DHL-Fußzeile weglassen', 'Vermerke wie „Retoure@GKP · A4“ oder „Common Label …@DHL Business Portal“ am unteren Rand werden nicht mitgedruckt – das Etikett wird größer (z. B. 81 % statt 73 %). Gilt für neu hinzugefügte Etiketten.')}
      <div class="srow"><div class="lbl"><b>Briefmarken (Internetmarke)</b><span>Die Post verlangt Originalgröße (AGB, Druck-FAQ) – größer auf eigenes Risiko. Nie verkleinert, Seitenverhältnis bleibt, der Matrixcode wird bei jedem Druck gegengelesen. Gilt für neu hinzugefügte Marken.</span></div>
        <input type="range" min="100" max="115" step="5" value="${s.stamp_scale}" data-act="set-range" data-key="stamp_scale" aria-label="Briefmarken vergrößern">
        <b style="min-width:58px">${s.stamp_scale === 100 ? 'Original' : s.stamp_scale + ' %'}</b></div>
      <div class="lock">${ic('lock', 20, 'muted')}<span>Strichcodes in verkleinerten Paketetiketten werden – wo Platz ist – in Originalgröße gesetzt.</span></div>
    </section>
    <section class="panel"><h2>Darstellung</h2><div class="srow"><div class="lbl"><b>Design</b><span>Hell, Dunkel oder wie in Windows eingestellt</span></div><div class="seg big">${themes}</div></div></section>
    <section class="panel"><h2>Archiv</h2>
      <div class="srow"><div class="lbl"><b>Gedruckte Etiketten aufbewahren</b><span style="overflow-wrap:anywhere">${esc(s.archive_folder)}</span></div>
        <select data-act="set-select" data-key="archive_days" aria-label="Aufbewahren">${[[30, '30 Tage'], [90, '90 Tage'], [365, '1 Jahr'], [0, 'für immer']].map(([v, l]) => `<option value="${v}" ${s.archive_days === v ? 'selected' : ''}>${l}</option>`).join('')}</select>
        <button type="button" class="btn" data-act="open-archive">${ic('folder', 16)}Archiv öffnen</button></div>
    </section>
    <section class="panel"><h2>Updates</h2>
      <div class="srow"><div class="lbl"><b>Neue Versionen</b><span>${s.installed
        ? 'Labeldrop fragt alle 6 Stunden bei git.fastm.de nach einer neuen Version – übertragen werden nur IP-Adresse und Programmversion. Updates sind signiert und werden vor der Installation geprüft; automatisch installiert wird nur, wenn das Fenster zu und die Liste leer ist.'
        : 'Aus dem Quellordner gestartet: neue Versionen werden nur gemeldet (holen mit „git pull“).'}</span></div>
        <div class="seg">${[['auto', s.installed ? 'Automatisch installieren' : 'Melden'], ['melden', 'Nur melden'], ['aus', 'Aus']].filter(([id]) => s.installed || id !== 'melden').map(([id, l]) => `<button type="button" data-act="set" data-key="updates" data-value="${id}" aria-pressed="${s.update && s.update.mode === id}">${l}</button>`).join('')}</div></div>
      <div class="srow" id="updbox">${updateBox(s.update)}</div>
    </section>
    <section class="panel"><h2>Über Labeldrop</h2>
      <div class="srow"><div class="lbl"><b>Version ${esc(s.version)}</b><span style="overflow-wrap:anywhere">Programm: ${esc(s.program_dir)}<br>Einstellungen: ${esc(s.settings_dir)} · Archiv und Protokoll: ${esc(s.data_dir)}</span></div>
        <button type="button" class="btn" data-act="open-log">Protokoll</button>
        <button type="button" class="btn" data-act="restart" title="Programm beenden und neu starten (z. B. nach einem Update)">Neu starten</button></div>
      <div class="srow"><div class="lbl"><b>Freie Software</b><span>© 2026 Max Berndt · GNU Affero General Public License 3.0 (AGPL-3.0): nutzen, weitergeben und verändern erlaubt, Änderungen müssen offen bleiben. Ohne Gewähr.</span></div>
        <button type="button" class="btn" data-act="open-license">Lizenz</button>
        <button type="button" class="btn" data-act="open-page" data-page="quellcode">Quellcode</button>
        <button type="button" class="btn" data-act="open-page" data-page="fehler">Fehler melden</button></div>
    </section>
    <div class="version">Labeldrop ${esc(s.version)} · Einstellungen werden sofort gespeichert</div>
  </div>`;
}

async function setSetting(key, value) {
  SET = await api().update_settings({ [key]: value });
  renderSettings();
  refresh();
}

/* ------------------------------------------------------------------ Aktionen */
async function doPrint() {
  if (busy || !S || !S.selected) return;
  busy = true; renderBar();
  try {
    const r = await api().print_selected();
    if (r && r.swap) showSwap(r.swap);
    else if (r && r.printed) afterPrint();
  } finally { busy = false; await refresh(); }
}

async function afterPrint() {
  await refresh();
  if (!S.total_items && S.keep_open === false) api().hide();
}

document.addEventListener('click', async (e) => {
  const el = e.target.closest('[data-act]');
  if (!el) { if (e.target.id === 'modal' && modal && modal.type === 'zoom') closeModal(); return; }
  const a = el.dataset.act, id = el.dataset.id, roll = el.dataset.roll;
  switch (a) {
    case 'pick': api().pick_files(); break;
    case 'theme': {
      const dark = document.documentElement.dataset.theme === 'dark';
      await api().update_settings({ theme: dark ? 'light' : 'dark' }); refresh(); break;
    }
    case 'settings': openSettings(); break;
    case 'back': view = 'main'; refresh(); break;
    case 'loaded': api().set_loaded(roll); break;
    case 'cut': api().set_cut(roll, el.dataset.mode); break;
    case 'all': api().set_group_checked(roll, el.dataset.value === '1'); break;
    case 'toggle-label': api().toggle(id); break;
    case 'zoom': e.stopPropagation(); showZoom(id); break;
    case 'move': api().move(id, parseInt(el.dataset.dir, 10)); break;
    case 'remove': api().remove(id); break;
    case 'undo': api().undo(); $('#toast').hidden = true; break;
    case 'clear': api().clear(); break;
    case 'print': doPrint(); break;
    case 'modal-close': closeModal(); break;
    case 'swap-ok': {
      closeModal(); busy = true; renderBar();
      try { const r = await api().print_roll(roll); if (r && r.swap) showSwap(r.swap); else afterPrint(); }
      finally { busy = false; refresh(); }
      break;
    }
    case 'confirm-ok': { const f = modal && modal.onOk; closeModal(); if (f) f(); break; }
    case 'zoom-step': {
      const g = S.groups.find((x) => x.id === modal.group); if (!g || !g.items.length) break;
      const k = g.items.findIndex((c) => c.id === modal.id);
      const n = g.items[(k + parseInt(el.dataset.dir, 10) + g.items.length) % g.items.length];
      showZoom(n.id); break;
    }
    case 'zoom-remove': closeModal(); api().remove(id); break;
    case 'reprint': {
      const r = await api().reprint(id, false);
      if (r && r.needs_roll) {
        showConfirm('Rolle wechseln', `Der Nachdruck braucht <b>${r.needs_roll.count} Etikett${r.needs_roll.count === 1 ? '' : 'en'}</b> auf der Rolle „${esc(r.needs_roll.name)}“. Bitte diese Rolle einlegen.`,
          'Rolle ist eingelegt – drucken', () => api().reprint(id, true));
      }
      break;
    }
    case 'set': {
      const v = el.dataset.value;
      setSetting(el.dataset.key, el.dataset.key === 'theme' || el.dataset.key === 'updates' ? v : v === '1');
      break;
    }
    case 'roll-cut': SET = await api().update_roll(id, { cut: el.dataset.mode }); renderSettings(); break;
    case 'roll-remove': SET = await api().remove_roll(id); renderSettings(); refresh(); break;
    case 'roll-add': { const f = $('#newform').value; if (f) { SET = await api().add_roll(f); renderSettings(); refresh(); } break; }
    case 'testprint': {
      const r = SET.rolls.find((x) => x.id === roll);
      const mode = SET.cut_modes.find((m) => m.id === r.cut);
      showConfirm('Schnitttest', `2 Testetiketten auf der Rolle „${esc(r.name)}“ drucken, Schneiden: <b>${esc(mode ? mode.label : r.cut)}</b>. Ist diese Rolle eingelegt?`,
        '2 Testetiketten drucken', () => api().test_print(roll));
      break;
    }
    case 'open-archive': api().open_archive(); break;
    case 'open-log': api().open_log(); break;
    case 'restart': api().restart(); break;
    case 'update-check': { const u = await api().check_updates(); if ($('#updbox')) $('#updbox').innerHTML = updateBox(u); break; }
    case 'update-install': {
      const go = () => api().install_update();
      if (S.total_items) showConfirm('Update installieren', `Labeldrop startet dafür neu – die <b>${S.total_items} Etikett${S.total_items === 1 ? '' : 'en'}</b> in der Liste werden dabei verworfen.`, 'Trotzdem installieren', go);
      else go();
      break;
    }
    case 'open-page': api().open_page(el.dataset.page); break;
    case 'open-license': api().open_license(); break;
    case 'printer-setup': el.disabled = true; el.textContent = 'Wird eingerichtet …'; SET = await api().setup_printer(); if (view === 'settings') renderSettings(); break;
    default: break;
  }
});

document.addEventListener('change', async (e) => {
  const el = e.target.closest('[data-act]');
  if (!el) return;
  const a = el.dataset.act;
  if (a === 'toggle') api().toggle(el.dataset.id, el.checked);
  else if (a === 'item-roll') { const id = el.dataset.id; await api().set_item_roll(id, el.value); closeModal(); }
  else if (a === 'set-select') setSetting(el.dataset.key, el.dataset.key === 'archive_days' ? parseInt(el.value, 10) : el.value);
  else if (a === 'set-range') setSetting(el.dataset.key, parseInt(el.value, 10));
  else if (a === 'roll-form') { SET = await api().update_roll(el.dataset.id, { form: el.value }); renderSettings(); refresh(); }
  else if (a === 'roll-name') { SET = await api().update_roll(el.dataset.id, { name: el.value }); renderSettings(); refresh(); }
});

document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') { if (modal) closeModal(); else if (view === 'settings') { view = 'main'; refresh(); } }
  else if (e.key === 'Enter' && !modal && view === 'main' && !(e.target instanceof HTMLInputElement) && !(e.target instanceof HTMLButtonElement)) doPrint();
  else if (e.key === 'ArrowRight' && modal && modal.type === 'zoom') document.querySelector('[data-act="zoom-step"][data-dir="1"]').click();
  else if (e.key === 'ArrowLeft' && modal && modal.type === 'zoom') document.querySelector('[data-act="zoom-step"][data-dir="-1"]').click();
  else if ((e.key === 'o' || e.key === 'O') && e.ctrlKey) { e.preventDefault(); api().pick_files(); }
});

/* ------------------------------------------------------------------ Ziehen: Karten sortieren & Dateien ablegen */
document.addEventListener('dragstart', (e) => {
  const card = e.target.closest('.card');
  if (!card) return;
  dragId = card.dataset.id; dragRoll = card.dataset.roll;
  e.dataTransfer.effectAllowed = 'move';
  e.dataTransfer.setData('text/x-labeldrop', dragId);
  card.classList.add('dragging');
});
document.addEventListener('dragend', () => {
  dragId = null; dragRoll = null;
  document.querySelectorAll('.card.dragging, .card.target').forEach((c) => c.classList.remove('dragging', 'target'));
});
const isFileDrag = (e) => !dragId && e.dataTransfer && Array.from(e.dataTransfer.types || []).includes('Files');
document.addEventListener('dragenter', (e) => { if (isFileDrag(e)) { fileDrag++; $('#dragcover').hidden = false; } });
document.addEventListener('dragleave', (e) => { if (isFileDrag(e)) { fileDrag = Math.max(0, fileDrag - 1); if (!fileDrag) $('#dragcover').hidden = true; } });
document.addEventListener('dragover', (e) => {
  if (dragId) {
    const card = e.target.closest('.card');
    if (card && card.dataset.roll === dragRoll) {
      e.preventDefault();
      document.querySelectorAll('.card.target').forEach((c) => { if (c !== card) c.classList.remove('target'); });
      if (card.dataset.id !== dragId) card.classList.add('target');
    }
  } else if (isFileDrag(e)) { e.preventDefault(); }
});
document.addEventListener('drop', (e) => {
  fileDrag = 0; $('#dragcover').hidden = true;
  if (!dragId) return;                          // Dateien: übernimmt der Python-Teil (vollständige Pfade)
  e.preventDefault();
  const card = e.target.closest('.card');
  const from = dragId; const roll = dragRoll;
  dragId = null; dragRoll = null;
  document.querySelectorAll('.card.dragging, .card.target').forEach((c) => c.classList.remove('dragging', 'target'));
  if (!card || card.dataset.roll !== roll || card.dataset.id === from) return;
  const g = S.groups.find((x) => x.id === roll);
  const ids = g.items.map((c) => c.id).filter((x) => x !== from);
  ids.splice(ids.indexOf(card.dataset.id) + (g.items.findIndex((c) => c.id === from) < g.items.findIndex((c) => c.id === card.dataset.id) ? 1 : 0), 0, from);
  api().reorder(roll, ids);
});

matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => { if (S) applyTheme(S.theme); });
