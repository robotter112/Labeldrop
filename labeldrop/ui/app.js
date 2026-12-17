/* Labeldrop – Oberfläche. Spricht über window.pywebview.api mit dem Python-Teil (service.py). */
'use strict';

const $ = (sel) => document.querySelector(sel);
const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const api = () => window.pywebview.api;

/* Sprache: Die Texte stehen hier auf Deutsch; t() übersetzt sie mit dem Katalog aus Python (labeldrop/lang_en.py)
   und füllt {name}-Platzhalter. Werte für HTML setzt der Aufrufer schon mit esc() ein. */
let LANG = 'de', TX = {};
const t = (s, p) => {
  const r = (LANG === 'en' && TX[s]) || s;
  return p ? r.replace(/\{(\w+)\}/g, (m, k) => (k in p ? p[k] : m)) : r;
};
const tn = (n, one, many, p) => t(n === 1 ? one : many, { n, ...p });
const pct = (n) => (LANG === 'en' ? `${n}%` : `${n} %`);

async function loadLanguage(lang) {
  if (!lang || lang === LANG) return false;
  const c = await api().i18n();
  LANG = c.lang; TX = c.texts || {};
  document.documentElement.lang = LANG;
  document.querySelectorAll('[data-t]').forEach((el) => { if (!el.dataset.t) el.dataset.t = el.textContent.trim(); el.textContent = t(el.dataset.t); });
  document.querySelectorAll('[data-t-label]').forEach((el) => el.setAttribute('aria-label', t(el.dataset.tLabel)));
  return true;
}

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
const hthumbs = new Map();   // „Zuletzt gedruckt“: Eintrag -> {images, total} (null = wird geladen)
let lastHistory = '';
let lastMsg = 0, toastTimer = null, dragId = null, dragRoll = null, fileDrag = 0, busy = false;
let modal = null;      // {type, ...}

/* ------------------------------------------------------------------ Laden */
let refreshing = false, again = false;
async function refresh() {
  if (refreshing) { again = true; return; }
  refreshing = true;
  try {
    S = await api().state();
    const relang = await loadLanguage(S.lang);
    applyTheme(S.theme);
    render();
    if (relang && view === 'settings' && SET) renderSettings();
    loadThumbs();
    loadHistoryThumbs();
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

async function loadHistoryThumbs() {
  const ids = new Set((S.history || []).map((e) => e.id));
  for (const k of hthumbs.keys()) if (!ids.has(k)) hthumbs.delete(k);
  for (const e of (S.history || [])) {
    if (hthumbs.has(e.id)) continue;
    hthumbs.set(e.id, null);
    let p = null;
    try { p = await api().history_preview(e.id); } catch (err) { console.error(err); }
    hthumbs.set(e.id, p || { images: [], total: e.images });
    const box = document.querySelector(`.hpics[data-hid="${e.id}"]`);
    if (box) box.outerHTML = historyPics(e);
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
    <div class="brand">${logo}<div><div class="brand-name">Labeldrop <span class="ver" title="${t('Laufende Version')}">${esc(S.version)}</span></div>
      <div class="status"><span class="dot ${p.ok ? '' : 'bad'}"></span>${esc(p.name)} · ${esc(p.status)}</div></div></div>
    <div class="cutctl" role="group" aria-label="${t('Eingelegte Rolle')}"><span class="muted small">${t('Eingelegte Rolle')}</span><div class="seg big">${rolls}</div></div>
    <span class="spacer"></span>
    ${view === 'main'
      ? `<button type="button" class="btn" data-act="pick">${ic('plus')}${t('Dateien hinzufügen')}</button>
         <button type="button" class="btn icon" data-act="theme" aria-label="${dark ? t('Helles Design') : t('Dunkles Design')}" title="${dark ? t('Helles Design') : t('Dunkles Design')}">${ic(dark ? 'sun' : 'moon', 20)}</button>
         <button type="button" class="btn icon" data-act="settings" aria-label="${t('Einstellungen')}" title="${t('Einstellungen')}">${ic('sliders', 20)}</button>`
      : `<button type="button" class="btn" data-act="back">${ic('left')}${t('Zurück zur Liste')}</button>`}`;
}

function renderNotice() {
  const r = S.restart, b = S.update && S.update.banner;
  let html = '';
  if (r) {
    html = `<div class="notice">${ic('info', 20)}<span>${t('<b>Version {v} ist installiert</b> – es läuft noch {running}. Ein Neustart übernimmt sie; die Liste bleibt dabei nicht erhalten.', { v: esc(r.on_disk), running: esc(r.running) })}</span>
      <button type="button" class="btn" data-act="restart">${t('Jetzt neu starten')}</button></div>`;
  } else if (b) {
    html = `<div class="notice">${ic('info', 20)}<span>${esc(b.text)}</span>
      ${b.page ? `<button type="button" class="btn flat" data-act="open-page" data-page="releases">${t('Was ist neu?')}</button>` : ''}
      ${b.can_install ? `<button type="button" class="btn" data-act="update-install">${t('Jetzt installieren')}</button>` : ''}</div>`;
  }
  $('#notice').hidden = !html;
  if ($('#notice').innerHTML !== html) $('#notice').innerHTML = html;
}

function updateBox(u) {
  if (!u) return '';
  const busy = u.status === 'suche' || u.status === 'laedt' || u.status === 'installiere';
  return `<div class="lbl"><b>${t('Status')}</b><span>${esc(u.text)}</span></div>
    ${u.banner && u.banner.can_install ? `<button type="button" class="btn" data-act="update-install">${t('Jetzt installieren')}</button>` : ''}
    <button type="button" class="btn" data-act="update-check" ${busy ? 'disabled' : ''}>${t('Jetzt suchen')}</button>`;
}

function renderDrop() {
  const pend = S.pending ? `<span class="chip"><span class="spin"></span>${tn(S.pending, 'lese {n} Datei …', 'lese {n} Dateien …')}</span>` : '';
  const how = t('oder aufs Desktop-Symbol · Rechtsklick → Senden an → Labeldrop · Download · Drucker „{printer}“', { printer: esc(S.virtual_printer) });
  if (!S.total_items) {
    $('#drop').innerHTML = `<div class="empty">${ic('upload', 54)}
      <strong>${t('Versand-PDFs hierher ziehen')}</strong>
      <span class="muted">${how}</span>
      <button type="button" class="btn" data-act="pick">${ic('plus')}${t('Dateien wählen …')}</button>${pend}</div>`;
    return;
  }
  $('#drop').innerHTML = `<div class="dropzone">${ic('upload', 28)}
    <div class="dropzone-text"><strong>${t('PDFs hierher ziehen')}</strong>
    <span class="muted small">${how}</span></div>
    ${pend}<span class="muted small">${tn(S.total_items, '{n} Etikett in der Liste', '{n} Etiketten in der Liste')}</span></div>`;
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
    ? `<span class="chip ${c.codes_ok ? 'ok' : 'bad'}">${ic(c.codes_ok ? 'check' : 'alert', 13)}${c.codes_ok ? tn(c.codes_total, '{n} Code lesbar', '{n} Codes lesbar') : t('{n} von {total} nicht lesbar', { n: c.codes_missing, total: c.codes_total })}</span>`
    : (c.kind === 'internetmarke' ? '' : `<span class="chip bad">${ic('alert', 13)}${t('keine Barcodes')}</span>`);
  const warnb = c.notes.some((n) => n.kind === 'bad');
  return `<article class="card ${c.checked ? '' : 'off'} ${warnb ? 'warnb' : ''}" draggable="true" data-id="${esc(c.id)}" data-roll="${esc(g.id)}" aria-label="${esc(t('{title}, Position {n}', { title: c.title, n: c.n }))}">
    <div class="card-head">
      <span class="grip" title="${t('Ziehen zum Sortieren')}">${grip}</span>
      <span class="num">${c.n}</span>
      <input type="checkbox" data-act="toggle" data-id="${esc(c.id)}" ${c.checked ? 'checked' : ''} aria-label="${esc(t('{title} drucken', { title: c.title }))}">
      <span class="card-title" data-act="toggle-label" data-id="${esc(c.id)}">${esc(c.title)}</span>
    </div>
    <div class="thumb" data-act="zoom" data-id="${esc(c.id)}">
      ${url ? '' : `<span class="ph" style="width:${phW}px;height:${phH}px"></span>`}
      <img data-thumb="${esc(c.id)}" alt="" style="${th}" ${url ? `src="${url}"` : 'hidden'}>
      <button type="button" class="zoom" data-act="zoom" data-id="${esc(c.id)}" aria-label="${t('Etikett vergrößern')}" title="${t('Vergrößern')}">${ic('zoom', 20)}</button>
    </div>
    <span class="file" title="${esc(c.file)}">${esc(c.file)}${c.page > 1 || g.items.some((x) => x.file === c.file && x.id !== c.id) ? ` · ${t('Seite {n}', { n: c.page })}` : ''}</span>
    <div class="pills"><span class="chip">${esc(c.scale)}</span>${codes}</div>
    ${c.notes.map(noteHtml).join('')}
    <div class="card-actions">
      <button type="button" class="btn" data-act="move" data-dir="-1" data-id="${esc(c.id)}" aria-label="${t('Nach vorne schieben')}" title="${t('Nach vorne')}">${ic('left')}</button>
      <button type="button" class="btn" data-act="move" data-dir="1" data-id="${esc(c.id)}" aria-label="${t('Nach hinten schieben')}" title="${t('Nach hinten')}">${ic('right')}</button>
      <span class="spacer"></span>
      <button type="button" class="btn del" data-act="remove" data-id="${esc(c.id)}" aria-label="${t('Etikett entfernen')}" title="${t('Entfernen')}">${ic('trash', 19)}</button>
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
        ${g.loaded ? `<span class="chip ok">${t('eingelegt')}</span>` : (g.selected ? `<span class="chip warn">${t('Rollenwechsel beim Drucken')}</span>` : '')}
        <span class="muted small">${tn(g.count, '{n} Etikett', '{n} Etiketten')} · ${t('{n} ausgewählt', { n: g.selected })}</span>
        <button type="button" class="btn flat" style="min-height:34px;padding:0 10px;font-size:13px" data-act="all" data-roll="${esc(g.id)}" data-value="${all ? 0 : 1}">${all ? t('Keine anhaken') : t('Alle anhaken')}</button>
        <span class="spacer"></span>
        <div class="cutctl">${ic('scissors', 18, 'muted')}<span class="muted small">${t('Schneiden')}</span><div class="seg" role="group" aria-label="${esc(t('Schneiden {roll}', { roll: g.name }))}">${cuts}</div></div>
      </div>
      <div class="strip"><span class="small muted" style="font-weight:600">${t('Schnittvorschau')}</span>
        <div class="strip-labels">${stripHtml(g)}</div>
        <span class="small muted">${g.selected ? `${t('{n} ausgewählt', { n: g.selected })} · ${esc(g.cut_text)}` : t('nichts ausgewählt')}</span></div>
      <div class="cards ${g.w_mm > g.h_mm ? 'stamps' : ''}">${g.items.map((c) => cardHtml(g, c)).join('')}</div>
    </section>`;
  }).join('');
}

/* Mosaik „Zuletzt gedruckt“: je Druckauftrag eine Kachel mit den ersten Druckbildern aus dem Archiv */
function historyPics(e) {
  const p = hthumbs.get(e.id);
  if (p === undefined || p === null) {                     // wird geladen
    return `<span class="hpics" data-hid="${esc(e.id)}">${Array.from({ length: Math.min(e.images, 3) || 1 }, () => '<span class="hph"></span>').join('')}</span>`;
  }
  if (!p.images.length) {
    return `<span class="hpics none" data-hid="${esc(e.id)}">${ic('clock', 22)}<span class="small">${t('Archivbild nicht mehr da')}</span></span>`;
  }
  const shown = p.images.slice(0, p.wide ? 2 : 3);         // Briefmarken (quer) untereinander, Paketetiketten nebeneinander
  const more = p.total - shown.length;
  return `<span class="hpics n${shown.length}${p.wide ? ' wide' : ''}" data-hid="${esc(e.id)}">${shown.map((src) => `<img src="${src}" alt="">`).join('')}${more > 0 ? `<span class="hmore">+${more}</span>` : ''}</span>`;
}

function renderHistory() {
  const h = S.history;
  $('#history').hidden = !h.length && !S.total_items;
  const html = `<div class="history-head">${ic('clock', 18, 'muted')}<h2>${t('Zuletzt gedruckt')}</h2><span class="muted small">${t('Anklicken zum Ansehen – Nachdrucke aus dem Archiv')}</span></div>
    ${h.length ? `<div class="mosaic">${h.map((e) => `<div class="htile">
      <button type="button" class="hview" data-act="history-open" data-id="${esc(e.id)}" title="${esc(e.titles)}" aria-label="${esc(t('Druck von {time} ansehen: {text}', { time: e.time, text: e.text }))}">
        ${historyPics(e)}
        <span class="hmeta"><time>${esc(e.time)}</time><b>${esc(e.text)}</b></span>
        <span class="htitles">${esc(e.titles)}</span>
      </button>
      <button type="button" class="btn hreprint" data-act="reprint" data-id="${esc(e.id)}">${ic('printer', 16)}${t('Nochmal drucken')}</button></div>`).join('')}</div>`
      : `<span class="muted small">${t('Noch nichts gedruckt. Rolle oben wählen, Etiketten anhaken, unten auf „Drucken“.')}</span>`}`;
  if (html !== lastHistory) { lastHistory = html; $('#history').innerHTML = html; }
}

async function showHistory(hid) {
  let d = null;
  try { d = await api().history_details(hid); } catch (err) { console.error(err); }
  if (!d) return;
  const pos = S.history.findIndex((e) => e.id === hid);
  modal = { type: 'history', id: hid };
  const pics = d.images.map((x, k) => `<figure>${x.src ? `<img src="${x.src}" alt="${esc(t('Druckbild {title}', { title: x.title }))}">` : `<div class="hgone">${ic('alert', 22)}<span>${t('Archivbild fehlt')}</span></div>`}
      <figcaption><b>${k + 1}</b> ${esc(x.title)}</figcaption></figure>`).join('');
  $('#modal').innerHTML = `<div class="zoombox hbox" role="dialog" aria-modal="true" aria-labelledby="dlg-t">
    <div class="hbox-head">
      <div style="flex:1;min-width:0;display:flex;flex-direction:column;gap:4px">
        <span class="small muted" style="font-weight:600">${pos >= 0 ? `${t('Druck {n} von {total}', { n: pos + 1, total: S.history.length })} · ` : ''}${esc(d.when)}</span>
        <h3 id="dlg-t">${esc(d.text)}</h3><span class="small muted">${esc(d.cut)}</span>
      </div>
      <button type="button" class="btn icon" data-act="modal-close" aria-label="${t('Schließen')}">${ic('x', 20)}</button>
    </div>
    <div class="hgrid">${pics || `<span class="muted">${t('Keine Archivbilder gespeichert.')}</span>`}</div>
    ${d.missing ? `<span class="note warn">${d.missing === d.images.length ? t('Die Archivbilder sind nicht mehr da (Aufbewahrungsfrist) – Nachdruck nicht möglich.') : t('{n} von {total} Archivbildern fehlen – nachgedruckt wird der Rest.', { n: d.missing, total: d.images.length })}</span>` : ''}
    <div style="display:flex;flex-wrap:wrap;gap:8px">
      <button type="button" class="btn" data-act="hist-step" data-dir="-1" ${pos > 0 ? '' : 'disabled'}>${ic('left')}${t('Neuerer')}</button>
      <button type="button" class="btn" data-act="hist-step" data-dir="1" ${pos >= 0 && pos < S.history.length - 1 ? '' : 'disabled'}>${t('Älterer')}${ic('right')}</button>
      <span class="spacer"></span>
      <button type="button" class="btn primary" data-act="reprint" data-id="${esc(hid)}" ${d.missing === d.images.length ? 'disabled' : ''}>${ic('printer', 18)}${t('Nochmal drucken')}</button>
    </div></div>`;
  $('#modal').hidden = false;
}

function renderBar() {
  if (view !== 'main') {
    $('#bar').innerHTML = `<span class="sel muted">${t('Änderungen werden sofort gespeichert.')}</span>
      <button type="button" class="btn" data-act="back">${ic('left')}${t('Zurück zur Liste')}</button>`;
    return;
  }
  $('#bar').innerHTML = `<span class="sel">${esc(S.selection_text)}</span>
    <button type="button" class="btn" data-act="clear" ${S.total_items ? '' : 'disabled'}>${ic('trash')}${t('Liste leeren')}</button>
    <button type="button" class="btn primary" data-act="print" ${S.selected && !busy ? '' : 'disabled'}>${ic('printer', 20)}${busy ? t('Drucke …') : (S.selected ? t('Drucken ({n})', { n: S.selected }) : t('Drucken'))}</button>`;
}

/* ------------------------------------------------------------------ Meldungen */
function showMessage() {
  const m = S.message;
  if (!m || m.id === lastMsg) return;
  lastMsg = m.id;
  const box = $('#toast');
  box.className = `toast ${m.kind === 'ok' ? '' : esc(m.kind)}`;
  box.innerHTML = `${ic(m.kind === 'ok' ? 'check' : 'alert', 18)}<span>${esc(m.text)}</span>${m.undo && S.can_undo ? `<button type="button" data-act="undo">${t('Rückgängig')}</button>` : ''}`;
  box.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { box.hidden = true; }, m.kind === 'ok' ? 5000 : 9000);
}

/* ------------------------------------------------------------------ Dialoge */
function closeModal() { modal = null; $('#modal').hidden = true; $('#modal').innerHTML = ''; }

function showSwap(sw) {
  modal = { type: 'swap', roll: sw.roll };
  $('#modal').innerHTML = `<div class="dialog" role="dialog" aria-modal="true" aria-labelledby="dlg-t">
    <div style="display:flex;align-items:center;gap:12px">${ic('roll', 30)}<h3 id="dlg-t">${t('Rolle wechseln')}</h3></div>
    <p>${tn(sw.count, 'Als Nächstes: <b>{n} Etikett</b> auf der Rolle „{roll}“, {cut}.', 'Als Nächstes: <b>{n} Etiketten</b> auf der Rolle „{roll}“, {cut}.', { roll: esc(sw.name), cut: esc(sw.cut) })}</p>
    <p class="muted">${sw.printed ? `${tn(sw.printed, '{n} Etikett auf der eingelegten Rolle ist schon gedruckt.', '{n} Etiketten auf der eingelegten Rolle sind schon gedruckt.')} ` : ''}${t('Bitte jetzt die Rolle {roll} einlegen.', { roll: esc(sw.name) })}</p>
    <div class="actions"><button type="button" class="btn" data-act="modal-close">${t('Später')}</button>
    <button type="button" class="btn primary" data-act="swap-ok" data-roll="${esc(sw.roll)}">${t('Rolle ist eingelegt – drucken')}</button></div></div>`;
  $('#modal').hidden = false;
  $('#modal .primary').focus();
}

function showConfirm(title, text, okLabel, onOk) {
  modal = { type: 'confirm', onOk };
  $('#modal').innerHTML = `<div class="dialog" role="dialog" aria-modal="true" aria-labelledby="dlg-t">
    <h3 id="dlg-t">${esc(title)}</h3><p>${text}</p>
    <div class="actions"><button type="button" class="btn" data-act="modal-close">${t('Abbrechen')}</button>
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
    : `<span class="note bad">${t('Keine maschinenlesbaren Codes im Original gefunden.')}</span>`;
  $('#modal').innerHTML = `<div class="zoombox" role="dialog" aria-modal="true" aria-label="${t('Etikett groß ansehen')}">
    <div class="zoom-img"><img src="${d.image}" alt="${esc(t('Druckbild {title}', { title: d.title }))}"></div>
    <div class="zoom-info">
      <div style="display:flex;align-items:flex-start;gap:10px">
        <div style="flex:1;min-width:0;display:flex;flex-direction:column;gap:4px">
          <span class="small muted" style="font-weight:600">${g ? `${t('Etikett {n} von {total}', { n: pos + 1, total: g.items.length })} · ${esc(g.name)}` : ''}</span>
          <h3>${esc(d.title)}</h3><span class="small muted" style="overflow-wrap:anywhere">${esc(d.file)} · ${t('Seite {n}', { n: d.page })}</span>
        </div>
        <button type="button" class="btn icon" data-act="modal-close" aria-label="${t('Schließen')}">${ic('x', 20)}</button>
      </div>
      <div class="kv">
        <div><span class="small muted">${t('Rolle')}</span><select data-act="item-roll" data-id="${esc(id)}" aria-label="${t('Rolle für dieses Etikett')}">${rollOpts}</select></div>
        <div><span class="small muted">${t('Maßstab')}</span><b>${esc(d.scale)}</b></div>
      </div>
      <div class="codes"><span class="small muted" style="font-weight:600">${t('Barcode-Prüfung (im fertigen Druckbild gegengelesen)')}</span>${codes}</div>
      ${d.notes.map(noteHtml).join('')}
      <div style="display:flex;flex-wrap:wrap;gap:8px;margin-top:auto">
        <button type="button" class="btn" data-act="zoom-step" data-dir="-1">${ic('left')}${t('Vorheriges')}</button>
        <button type="button" class="btn" data-act="zoom-step" data-dir="1">${t('Nächstes')}${ic('right')}</button>
        <span class="spacer"></span>
        <button type="button" class="btn danger" data-act="zoom-remove" data-id="${esc(id)}">${ic('trash')}${t('Entfernen')}</button>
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
    return `<span class="muted small">${t('Heißt noch wie vor dem Umbenennen in Labeldrop und funktioniert weiter.')} <button type="button" class="linkbtn" data-act="printer-setup">${t('In „Versandetikett (Labeldrop)“ umbenennen')}</button> – ${t('Windows fragt dafür nach Administratorrechten.')}</span>`;
  }
  if (!s.virtual_printer_exists) {
    return `<span style="color:var(--warn)">${t('Der Drucker ist nicht eingerichtet.')} <button type="button" class="linkbtn" data-act="printer-setup">${t('Jetzt einrichten')}</button></span>`;
  }
  return '';
}

function renderSettings() {
  const s = SET;
  const formOpts = (sel) => s.forms.map((f) => `<option value="${esc(f.name)}" ${f.name === sel ? 'selected' : ''}>${esc(f.name)} (${f.w_mm} × ${f.h_mm} mm)</option>`).join('');
  const rolls = s.rolls.map((r) => `<div class="srow">
      <div class="lbl"><input type="text" value="${esc(r.name)}" data-act="roll-name" data-id="${esc(r.id)}" aria-label="${t('Name der Rolle')}" style="max-width:260px">
        <span>${r.form_ok ? '' : `<b style="color:var(--bad)">${t('Dieses Format fehlt im Treiber!')}</b> `}${r.w_mm} × ${r.h_mm} mm</span></div>
      <select data-act="roll-form" data-id="${esc(r.id)}" aria-label="${t('Treiberformat')}">${formOpts(r.form)}</select>
      <div class="cutctl"><span class="muted small">${t('Schneiden')}</span><div class="seg">${s.cut_modes.map((m) => `<button type="button" data-act="roll-cut" data-id="${esc(r.id)}" data-mode="${m.id}" aria-pressed="${r.cut === m.id}">${esc(m.label)}</button>`).join('')}</div></div>
      <button type="button" class="btn" data-act="testprint" data-roll="${esc(r.id)}" title="${t('2 Testetiketten mit dem eingestellten Schneide-Modus')}">${ic('printer', 16)}${t('Schnitttest')}</button>
      ${s.rolls.length > 1 ? `<button type="button" class="btn icon flat" data-act="roll-remove" data-id="${esc(r.id)}" aria-label="${t('Rolle entfernen')}" title="${t('Rolle entfernen')}">${ic('trash', 18)}</button>` : ''}
    </div>`).join('');
  const seg = (key, cur, opts) => opts.map(([id, l]) => `<button type="button" data-act="set" data-key="${key}" data-value="${id}" aria-pressed="${cur === id}">${esc(l)}</button>`).join('');
  const themes = seg('theme', s.theme, [['light', t('Hell')], ['dark', t('Dunkel')], ['system', t('Wie Windows')]]);
  // Sprachnamen in ihrer eigenen Sprache – so findet man zurück, auch wenn man die andere nicht liest
  const langs = seg('language', s.language, [['auto', t('Automatisch ({lang})', { lang: s.language_auto === 'de' ? 'Deutsch' : 'English' })], ['de', 'Deutsch'], ['en', 'English']]);
  const updates = seg('updates', s.update && s.update.mode, [['auto', s.installed ? t('Automatisch installieren') : t('Melden')], ['melden', t('Nur melden')], ['aus', t('Aus')]].filter(([id]) => s.installed || id !== 'melden'));
  const keep = [[30, t('30 Tage')], [90, t('90 Tage')], [365, t('1 Jahr')], [0, t('für immer')]].map(([v, l]) => `<option value="${v}" ${s.archive_days === v ? 'selected' : ''}>${l}</option>`).join('');
  $('#view-settings').innerHTML = `<div class="settings">
    <h1 style="margin:4px 0 0;font-size:22px">${t('Einstellungen')}</h1>
    <section class="panel"><h2>${t('Drucker')}</h2>
      <div class="srow"><div class="lbl"><b>${t('Etikettendrucker')}</b><span>${t('Status: {status} · {dpi} dpi', { status: esc(S.printer.status), dpi: esc(s.dpi) })}</span></div>
      <select data-act="set-select" data-key="printer" aria-label="${t('Drucker')}">${s.printers.map((p) => `<option ${p === s.printer ? 'selected' : ''}>${esc(p)}</option>`).join('')}</select></div>
    </section>
    <section class="panel"><h2>${t('Etikettenrollen')}</h2>
      <span class="muted small">${t('Das Papierformat muss im Druckertreiber angelegt sein. Der Schneide-Modus gilt als Standard und lässt sich in der Liste pro Rolle umschalten. „Schnitttest“ druckt 2 Testetiketten mit genau diesem Modus.')}</span>
      ${rolls}
      <div class="srow"><div class="lbl"><b>${t('Weitere Rolle')}</b><span>${t('Format aus dem Treiber wählen')}</span></div>
        <select id="newform" aria-label="${t('Neues Format')}">${formOpts('')}</select>
        <button type="button" class="btn" data-act="roll-add">${ic('plus')}${t('Rolle hinzufügen')}</button></div>
    </section>
    <section class="panel"><h2>${t('Automatik')}</h2>
      ${sw('watch_downloads', s.watch_downloads, t('Download-Ordner beobachten'), t('Neue Versand-PDFs in „Downloads“ landen automatisch in der Liste. Rechnungen & Co. werden ignoriert.'))}
      ${sw('accept_virtual_printer', s.accept_virtual_printer, t('Drucker „{name}“', { name: s.virtual_printer }), t('Aus Browser oder PDF-Viewer auf diesen Drucker drucken – z. B. die Amazon-Rücksendeseite.'), virtualPrinterHint(s))}
      ${sw('autostart', s.autostart, t('Mit Windows starten'), t('Läuft unsichtbar im Infobereich, das Fenster öffnet sich bei Bedarf.'))}
      ${sw('keep_open', s.keep_open, t('Fenster nach dem Drucken offen lassen'), t('Gedruckte Etiketten wandern nach „Zuletzt gedruckt“.'))}
      ${sw('dedupe', s.dedupe, t('Doppeldruck-Schutz'), t('Schon gedruckte Etiketten werden an ihren Codes erkannt (Sendungsnummer, Barcodes) – egal, wie die Datei heißt – markiert und nicht automatisch angehakt.'))}
      ${sw('autoprint_virtual_printer', s.autoprint_virtual_printer, t('Virtueller Drucker ohne Vorschau'), t('Druckaufträge auf „Versandetikett“ sofort drucken, wenn alle Barcodes geprüft sind und die Rolle passt.'))}
    </section>
    <section class="panel"><h2>${t('Größe')}</h2>
      <div class="srow"><div class="lbl"><b>${t('Paketetiketten vergrößern bis')}</b><span>${t('Kleinere Etiketten bekannter Versanddienste füllen die Rolle. DHL-A4-Labels werden ohnehin verkleinert.')}</span></div>
        <input type="range" min="100" max="150" step="5" value="${s.max_upscale}" data-act="set-range" data-key="max_upscale" aria-label="${t('Vergrößern bis')}">
        <b style="min-width:58px">${pct(s.max_upscale)}</b></div>
      ${sw('trim_dhl_footer', s.trim_dhl_footer, t('DHL-Fußzeile weglassen'), t('Vermerke wie „Retoure@GKP · A4“ oder „Common Label …@DHL Business Portal“ am unteren Rand werden nicht mitgedruckt – das Etikett wird größer (z. B. 81 % statt 73 %). Gilt für neu hinzugefügte Etiketten.'))}
      <div class="srow"><div class="lbl"><b>${t('Briefmarken (Internetmarke)')}</b><span>${t('Die Post verlangt Originalgröße (AGB, Druck-FAQ) – größer auf eigenes Risiko. Nie verkleinert, Seitenverhältnis bleibt, der Matrixcode wird bei jedem Druck gegengelesen. Gilt für neu hinzugefügte Marken.')}</span></div>
        <input type="range" min="100" max="115" step="5" value="${s.stamp_scale}" data-act="set-range" data-key="stamp_scale" aria-label="${t('Briefmarken vergrößern')}">
        <b style="min-width:58px">${s.stamp_scale === 100 ? t('Original') : pct(s.stamp_scale)}</b></div>
      <div class="lock">${ic('lock', 20, 'muted')}<span>${t('Strichcodes in verkleinerten Paketetiketten werden – wo Platz ist – in Originalgröße gesetzt.')}</span></div>
    </section>
    <section class="panel"><h2>${t('Darstellung')}</h2>
      <div class="srow"><div class="lbl"><b>${t('Sprache')}</b><span>${t('Automatisch: wie die Anzeigesprache von Windows – Deutsch bei deutschem Windows, sonst Englisch.')}</span></div><div class="seg big">${langs}</div></div>
      <div class="srow"><div class="lbl"><b>${t('Design')}</b><span>${t('Hell, Dunkel oder wie in Windows eingestellt')}</span></div><div class="seg big">${themes}</div></div>
    </section>
    <section class="panel"><h2>${t('Archiv')}</h2>
      <div class="srow"><div class="lbl"><b>${t('Gedruckte Etiketten aufbewahren')}</b><span style="overflow-wrap:anywhere">${esc(s.archive_folder)}</span></div>
        <select data-act="set-select" data-key="archive_days" aria-label="${t('Aufbewahren')}">${keep}</select>
        <button type="button" class="btn" data-act="open-archive">${ic('folder', 16)}${t('Archiv öffnen')}</button></div>
    </section>
    <section class="panel"><h2>${t('Updates')}</h2>
      <div class="srow"><div class="lbl"><b>${t('Neue Versionen')}</b><span>${s.installed
        ? t('Labeldrop fragt alle 6 Stunden bei git.fastm.de nach einer neuen Version – übertragen werden nur IP-Adresse und Programmversion. Updates sind signiert und werden vor der Installation geprüft; automatisch installiert wird nur, wenn das Fenster zu und die Liste leer ist.')
        : t('Aus dem Quellordner gestartet: neue Versionen werden nur gemeldet (holen mit „git pull“).')}</span></div>
        <div class="seg">${updates}</div></div>
      <div class="srow" id="updbox">${updateBox(s.update)}</div>
    </section>
    <section class="panel"><h2>${t('Über Labeldrop')}</h2>
      <div class="srow"><div class="lbl"><b>${t('Version {v}', { v: esc(s.version) })}</b><span style="overflow-wrap:anywhere">${t('Programm: {dir}', { dir: esc(s.program_dir) })}<br>${t('Einstellungen: {settings} · Archiv und Protokoll: {data}', { settings: esc(s.settings_dir), data: esc(s.data_dir) })}</span></div>
        <button type="button" class="btn" data-act="open-log">${t('Protokoll')}</button>
        <button type="button" class="btn" data-act="restart" title="${t('Programm beenden und neu starten (z. B. nach einem Update)')}">${t('Neu starten')}</button></div>
      <div class="srow"><div class="lbl"><b>${t('Freie Software')}</b><span>${t('© 2026 Max Berndt · GNU Affero General Public License 3.0 (AGPL-3.0): nutzen, weitergeben und verändern erlaubt, Änderungen müssen offen bleiben. Ohne Gewähr.')}</span></div>
        <button type="button" class="btn" data-act="open-license">${t('Lizenz')}</button>
        <button type="button" class="btn" data-act="open-page" data-page="quellcode">${t('Quellcode')}</button>
        <button type="button" class="btn" data-act="open-page" data-page="fehler">${t('Fehler melden')}</button></div>
    </section>
    <div class="version">${t('Labeldrop {v} · Einstellungen werden sofort gespeichert', { v: esc(s.version) })}</div>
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
  if (!el) { if (e.target.id === 'modal' && modal && (modal.type === 'zoom' || modal.type === 'history')) closeModal(); return; }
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
    case 'history-open': showHistory(id); break;
    case 'hist-step': {
      const k = S.history.findIndex((x) => x.id === modal.id) + parseInt(el.dataset.dir, 10);
      if (k >= 0 && k < S.history.length) showHistory(S.history[k].id);
      break;
    }
    case 'reprint': {
      if (modal && modal.type === 'history') closeModal();
      const r = await api().reprint(id, false);
      if (r && r.needs_roll) {
        showConfirm(t('Rolle wechseln'), tn(r.needs_roll.count, 'Der Nachdruck braucht <b>{n} Etikett</b> auf der Rolle „{roll}“. Bitte diese Rolle einlegen.',
          'Der Nachdruck braucht <b>{n} Etiketten</b> auf der Rolle „{roll}“. Bitte diese Rolle einlegen.', { roll: esc(r.needs_roll.name) }),
          t('Rolle ist eingelegt – drucken'), () => api().reprint(id, true));
      }
      break;
    }
    case 'set': {
      const v = el.dataset.value;
      setSetting(el.dataset.key, ['theme', 'updates', 'language'].includes(el.dataset.key) ? v : v === '1');
      break;
    }
    case 'roll-cut': SET = await api().update_roll(id, { cut: el.dataset.mode }); renderSettings(); break;
    case 'roll-remove': SET = await api().remove_roll(id); renderSettings(); refresh(); break;
    case 'roll-add': { const f = $('#newform').value; if (f) { SET = await api().add_roll(f); renderSettings(); refresh(); } break; }
    case 'testprint': {
      const r = SET.rolls.find((x) => x.id === roll);
      const mode = SET.cut_modes.find((m) => m.id === r.cut);
      showConfirm(t('Schnitttest'), t('2 Testetiketten auf der Rolle „{roll}“ drucken, Schneiden: <b>{cut}</b>. Ist diese Rolle eingelegt?', { roll: esc(r.name), cut: esc(mode ? mode.label : r.cut) }),
        t('2 Testetiketten drucken'), () => api().test_print(roll));
      break;
    }
    case 'open-archive': api().open_archive(); break;
    case 'open-log': api().open_log(); break;
    case 'restart': api().restart(); break;
    case 'update-check': { const u = await api().check_updates(); if ($('#updbox')) $('#updbox').innerHTML = updateBox(u); break; }
    case 'update-install': {
      const go = () => api().install_update();
      if (S.total_items) showConfirm(t('Update installieren'), tn(S.total_items, 'Labeldrop startet dafür neu – das <b>{n} Etikett</b> in der Liste wird dabei verworfen.', 'Labeldrop startet dafür neu – die <b>{n} Etiketten</b> in der Liste werden dabei verworfen.'), t('Trotzdem installieren'), go);
      else go();
      break;
    }
    case 'open-page': api().open_page(el.dataset.page); break;
    case 'open-license': api().open_license(); break;
    case 'printer-setup': el.disabled = true; el.textContent = t('Wird eingerichtet …'); SET = await api().setup_printer(); if (view === 'settings') renderSettings(); break;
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
  else if ((e.key === 'ArrowRight' || e.key === 'ArrowLeft') && modal && (modal.type === 'zoom' || modal.type === 'history')) {
    const b = document.querySelector(`[data-act="${modal.type === 'zoom' ? 'zoom-step' : 'hist-step'}"][data-dir="${e.key === 'ArrowRight' ? 1 : -1}"]`);
    if (b && !b.disabled) b.click();
  }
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
