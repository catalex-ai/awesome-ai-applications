'use strict';
// Settings, in a dialog: sections on the left, one save for all of them.
const SECTIONS = { Connections: ['plug', 'Connections'], People: ['users', 'Who can book'], Business: ['building-2', 'Business'], Hours: ['clock', 'Hours'], Bookings: ['calendar-days', 'Bookings'], Wording: ['bot', 'Assistant'], Information: ['tag', 'What it can answer'] };
const LABELS = { mode: 'How people book', 'per-day': 'Bookings a day', duration: 'Length of a booking', gap: 'Gap between bookings', 'days-ahead': 'How far ahead customers can book', 'max-upcoming': 'Upcoming bookings each customer can have', 'cancel-hours': 'Latest a customer can move or cancel',
  'missed-limit': 'Missed bookings before a customer must call', 'reminder-hours': 'Remind the customer', 'ask-reason': 'Ask what a booking is for', services: 'Services', policies: 'Policies', faq: 'Common questions' };
const HINTS = { services: 'One per line: name | price | note', policies: 'One per line', faq: 'One per line: question | answer', 'reminder-hours': '0 for no reminder', 'missed-limit': 'Within 7 days', about: 'Your assistant uses this to answer questions' };
const UNITS = { duration: 'minutes', gap: 'minutes', 'per-day': 'a day', 'days-ahead': 'days', 'max-upcoming': 'at a time', 'cancel-hours': 'hours before', 'missed-limit': 'missed', 'reminder-hours': 'hours before' };
const WEEK = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];

// Each control gives back its element and how to read it, in the words the server accepts.
function control(x, more) {
  const wrap = (body, hint = HINTS[x.key]) => el('div', { className: 'field', 'data-key': x.key }, el('span', {}, LABELS[x.key] || x.label), body, hint && el('small', {}, hint));
  if (x.key === 'days') {
    const on = new Set(x.raw), days = el('div', { className: 'days' }, WEEK.map((d, i) => el('button', { type: 'button', 'aria-pressed': String(on.has(i)), onclick: e => { on.has(i) ? on.delete(i) : on.add(i); e.target.setAttribute('aria-pressed', String(on.has(i))); } }, d)));
    return [wrap(days), () => [...on].sort().map(i => WEEK[i]).join(', ')];
  }
  const span = ([a, b]) => { const from = timeInput(a, 'From'), to = timeInput(b, 'To'); return [el('div', { className: 'span' }, from, el('span', {}, 'to'), to), () => `${from.value}-${to.value}`]; };
  if (x.key === 'hours') { const [e, read] = span(x.raw); return [wrap(e), read]; }
  if (x.key === 'breaks') {
    const rows = new Map(), holder = el('div', { className: 'breaks' });
    const put = v => { const [e, read] = span(v); e.append(iconButton('Remove this break', 'x', () => { rows.delete(e); e.remove(); })); rows.set(e, read); holder.append(e); };
    x.raw.forEach(put);
    return [wrap([holder, button('Add a break', () => { put(['13:00', '14:00']); more(); }, 'quiet', 'plus')]), () => [...rows.values()].map(r => r()).join(', ')];
  }
  const set = { mode: { times: 'At set times', 'per-day': 'For a day, no time' }, 'ask-reason': { yes: 'Yes', no: 'No' } }[x.key];
  if (set) { const c = choices(set, x.value, LABELS[x.key]); return [wrap(c), () => c.dataset.value]; }
  const input = el(x.long ? 'textarea' : 'input', { value: x.value, 'aria-label': LABELS[x.key] || x.label, ...(UNITS[x.key] && { type: 'number', min: 0 }) });
  return [wrap(UNITS[x.key] ? el('div', { className: 'unit' }, input, el('span', {}, UNITS[x.key])) : input), () => input.value.trim()];
}

async function openSettings(first = 'Hours') {
  let s; try { s = await call('/api/settings'); } catch (e) { return note(e.message, null, true); }
  const reads = {}, before = {}, error = el('p', { className: 'error', role: 'alert' }), nav = el('nav', { 'aria-label': 'Settings' }), panels = {};
  for (const x of [...s.settings].sort((a, b) => (b.key === 'mode') - (a.key === 'mode'))) { const [e, read] = control(x, () => m.picks()); reads[x.key] = read; before[x.key] = read(); (panels[x.group] ||= []).push(e); }
  const number = el('input', { type: 'tel', value: s.test_number, placeholder: '+91 98765 43210', 'aria-label': 'Test number' });
  panels.People = [field('Test number', number, 'The one phone that can book as a customer, with its country code. Everyone else is ignored while you try things out.')];
  const checks = el('div', { className: 'checks' }, el('p', { className: 'quiet' }, 'Checking…')), key = el('input', { type: 'file', accept: '.json,application/json', 'aria-label': 'Google key file' });
  const connect = button('Connect Google Calendar', async () => {
    if (!key.files[0]) return note('Choose the key file first', null, true);
    connect.disabled = true; try { await call('/api/google', { key: await key.files[0].text() }); note('Google Calendar is connected'); } catch (e) { note(e.message, null, true); } connect.disabled = false;
  });
  panels.Connections = [checks, s.storage === 'google' ? null : el('div', { className: 'field' }, el('span', {}, 'Google Calendar'), el('small', {}, 'Easiest: run ', el('code', {}, 'appointments connect google'), ' in a terminal. Or choose the key file you downloaded from Google, then sign in in the window that opens.'), key, el('div', {}, connect))];
  const holder = el('div', { className: 'panels' }, Object.keys(SECTIONS).map(k => el('section', { 'data-section': k }, el('h3', {}, SECTIONS[k][1]), panels[k])));
  const fit = () => { for (const [k, mode] of [['per-day', 'per-day'], ['duration', 'times'], ['gap', 'times']]) holder.querySelector(`[data-key="${k}"]`).hidden = reads.mode() !== mode; };
  const show = k => { nav.replaceChildren(...Object.entries(SECTIONS).map(([n, [i, words]]) => el('button', { type: 'button', className: 'row', 'aria-current': n === k ? 'true' : null, onclick: () => show(n) }, icon(i), words))); holder.querySelectorAll('section').forEach(e => e.hidden = e.dataset.section !== k); holder.scrollTop = 0; };
  const changes = () => Object.fromEntries(Object.entries(reads).map(([k, r]) => [k, r()]).filter(([k, v]) => v !== before[k])), dirty = () => number.value.trim() !== (s.test_number || '') || Object.keys(changes()).length > 0;
  const save = el('button', { type: 'button', className: 'main', onclick: async () => {
    const c = changes(); error.textContent = ''; if (!dirty()) return m.close(); save.disabled = true;
    try {
      if (Object.keys(c).length) try { await call('/api/settings', { changes: c }); } catch (e) {
        const hit = e.data?.bookings_outside_hours; if (!hit) throw e;
        if (!await ask({ title: 'Save the new hours?', body: ['These bookings would be outside them. They stay where they are, and nobody is told:', el('ul', {}, hit.map(b => el('li', {}, `${b.name}, ${b.when}`)))], yes: 'Save anyway' })) { save.disabled = false; return; }
        await call('/api/settings', { changes: c, sure: true });
      }
      if (number.value.trim() !== (s.test_number || '')) await call('/api/settings', { test_number: number.value });
      m.close(); note('Settings saved. Your assistant uses them from its next message', Object.keys(c).length ? undo : null); refresh();
    } catch (e) { error.textContent = e.message; }
    save.disabled = false;
  } }, 'Save changes');
  const m = modal({ title: 'Settings', size: 'large', changed: dirty, body: [nav, holder], foot: [error, button('Close', () => m.leave()), save] });
  show(first); fit(); holder.addEventListener('change', fit);
  call('/api/status').then(r => checks.replaceChildren(...r.checks.map(c => el('div', { className: 'check' }, el('span', { className: c.ok ? 'ok' : 'no', role: 'img', 'aria-label': c.ok ? 'Works' : 'Needs you' }, icon(c.ok ? 'check' : 'x')), el('div', {}, c.what, el('small', {}, c.detail, c.fix && ['. Run ', el('code', {}, c.fix)])))))).catch(e => checks.replaceChildren(el('p', { className: 'error' }, e.message)));
}
