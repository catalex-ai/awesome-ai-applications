'use strict';
// The pieces every screen uses: elements, icons, dialogs, confirmations and pickers.
const $ = s => document.querySelector(s);

// Everything shown is set as text, never as HTML: names and notes come from other people.
function el(tag, props = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) if (k.startsWith('on')) e[k] = v; else if (['className', 'value', 'checked', 'disabled', 'hidden', 'required', 'textContent'].includes(k)) e[k] = v; else if (v !== false && v != null) e.setAttribute(k, v === true ? '' : v);
  e.append(...kids.flat(9).filter(k => k != null && k !== false && k !== '')); return e;
}
function icon(name) {
  const s = document.createElementNS('http://www.w3.org/2000/svg', 'svg'), u = document.createElementNS(s.namespaceURI, 'use');
  s.setAttribute('class', 'i'); s.setAttribute('aria-hidden', 'true'); u.setAttribute('href', '#i-' + name); s.append(u); return s;
}
const button = (words, onclick, className = '', symbol) => el('button', { type: 'button', className, onclick }, symbol && icon(symbol), words);
const iconButton = (label, symbol, onclick) => el('button', { type: 'button', className: 'icon', 'aria-label': label, title: label, onclick }, icon(symbol));

// --- the message at the bottom; a popover, so that it also shows above a dialog
let noteTimer;
function note(words, undo, bad) {
  const n = $('#note'); clearTimeout(noteTimer);
  n.className = bad ? 'bad' : ''; n.replaceChildren(icon(bad ? 'triangle-alert' : 'check'), el('span', {}, words), ...(undo ? [button('Undo', () => { hideNote(); undo(); }, '', 'undo-2')] : []), iconButton('Dismiss', 'x', hideNote));
  if (n.matches(':popover-open')) n.hidePopover(); n.showPopover(); noteTimer = setTimeout(hideNote, bad ? 12000 : 9000);
}
function hideNote() { if ($('#note').matches(':popover-open')) $('#note').hidePopover(); }

// --- dialogs. `changed` says whether closing would lose something.
function modal({ title, body, foot, size = '', changed = () => false, label }) {
  const back = document.activeElement, sheet = el('div', { className: 'sheet ' + size }), pickers = el('div');
  const box = el('dialog', { 'aria-label': label || title }, sheet, pickers);
  const close = () => { box.querySelectorAll('[data-pick]').forEach(i => i._flatpickr?.destroy()); box.close(); box.remove(); back?.isConnected && back.focus?.({ preventScroll: true }); };
  const leave = async () => { if (!changed() || await ask({ title: 'Leave without saving?', body: 'Your changes will be lost.', yes: 'Leave', no: 'Keep editing', bad: true })) close(); };
  sheet.append(el('header', {}, el('h2', {}, title), iconButton('Close', 'x', leave)), el('div', { className: 'body' }, body), foot ? el('footer', {}, foot) : '');
  box.oncancel = e => { e.preventDefault(); const open = [...box.querySelectorAll('[data-pick]')].find(i => i._flatpickr?.isOpen); open ? open._flatpickr.close() : leave(); };
  let down; box.onmousedown = e => { down = e.target; }; box.onclick = e => { if (e.target === box && down === box) leave(); };
  sheet.addEventListener('scroll', () => box.querySelectorAll('[data-pick]').forEach(i => i._flatpickr?.isOpen && i._flatpickr.close()), true);
  document.body.append(box); box.showModal(); picks(box, pickers);
  box.querySelector('[data-first]')?.focus();
  return { box, close, leave, picks: () => picks(box, pickers) };
}
// Asks before something changes. Resolves true only when they say yes.
function ask({ title, body, yes, no = 'Go back', bad }) {
  return new Promise(done => {
    let said = false; const answer = v => { if (said) return; said = true; m.close(); done(v); };
    const m = modal({ title, size: 'small', body: [body].flat().map(x => typeof x === 'string' ? el('p', {}, x) : x), foot: [button(no, () => answer(false)), el('button', { type: 'button', className: bad ? 'danger' : 'main', 'data-first': true, onclick: () => answer(true) }, yes)] });
    m.box.oncancel = e => { e.preventDefault(); answer(false); }; m.box.onclick = e => { if (e.target === m.box) answer(false); };
    m.box.querySelector('header button').onclick = () => answer(false);
  });
}

// --- date and time pickers: flatpickr, dressed in this app's own style
function place(fp) {
  const r = (fp.altInput || fp.input).getBoundingClientRect(), c = fp.calendarContainer, h = c.offsetHeight, w = c.offsetWidth;
  Object.assign(c.style, { position: 'fixed', right: 'auto', left: Math.max(8, Math.min(r.left, innerWidth - w - 8)) + 'px', top: (r.bottom + 6 + h < innerHeight ? r.bottom + 6 : Math.max(8, r.top - h - 6)) + 'px' });
}
const chevrons = { prevArrow: '<svg class="i"><use href="#i-chevron-left"/></svg>', nextArrow: '<svg class="i"><use href="#i-chevron-right"/></svg>' };
function picks(root, holder) {
  for (const i of root.querySelectorAll('[data-pick]')) if (!i._flatpickr) flatpickr(i, { ...chevrons, ...(i.dataset.pick === 'date' ? { altFormat: 'D j M Y', dateFormat: 'Y-m-d' } : { enableTime: true, noCalendar: true, altFormat: 'h:i K', dateFormat: 'H:i', minuteIncrement: 5 }),
    altInput: true, altInputClass: 'picker', disableMobile: true, monthSelectorType: 'static', locale: { firstDayOfWeek: 1 }, appendTo: holder, position: place, now: i.dataset.now ? new Date(i.dataset.now) : new Date(),
    onReady: (_, __, fp) => { fp.altInput.setAttribute('aria-label', i.dataset.label || ''); } });
}
const setPick = (i, v) => i._flatpickr ? i._flatpickr.setDate(v, true) : (i.value = v);
const field = (label, input, hint) => el('label', { className: 'field' }, el('span', {}, label), input, hint && el('small', {}, hint));
const dateInput = (value, label = 'Day') => el('input', { value, 'data-pick': 'date', 'data-label': label, 'data-now': typeof shop === 'undefined' || !shop ? null : shop.now.slice(0, 16) });
const timeInput = (value, label = 'Time') => el('input', { value, 'data-pick': 'time', 'data-label': label });
// A few choices, all in view. `value` reads and `onpick` hears the choice.
function choices(options, value, label, onpick) {
  const e = el('div', { className: 'segments', role: 'radiogroup', 'aria-label': label });
  const paint = v => { e.dataset.value = v; e.replaceChildren(...Object.entries(options).map(([k, words]) => el('button', { type: 'button', role: 'radio', 'aria-checked': String(k === v), onclick: () => { paint(k); onpick?.(k); e.dispatchEvent(new Event('change', { bubbles: true })); } }, words))); };
  paint(value); return e;
}
