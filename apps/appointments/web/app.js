'use strict';
const $ = s => document.querySelector(s), pane = $('#pane'), box = $('#box');

// Everything shown is set as text, never as HTML: names and notes come from other people.
function el(tag, props = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) k.startsWith('on') ? e[k] = v : k in e ? e[k] = v : e.setAttribute(k, v);
  e.append(...kids.flat(9).filter(k => k != null && k !== false)); return e;
}
const button = (text, onclick, className = '') => el('button', { type: 'button', className, onclick }, text);
async function call(path, body) {
  let r;
  try { r = await fetch(path, body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : {}); }
  catch { throw Error('Appointments isn’t running. In a terminal, run: appointments start'); }
  if (r.status === 403) throw Error('Open this page again with: appointments open');
  const data = await r.json();
  if (data.done === false) throw Object.assign(Error(data.reason), { data });
  return data;
}
const act = (tool, args = {}) => call('/api/do', { tool, arguments: args });
const why = e => e.data?.problems?.length ? e.data.problems.map(p => p.reason).join(' ') : e.message;
const free = e => e.data?.free_times?.length ? ' Free then: ' + e.data.free_times.slice(0, 6).map(t => clock(t)).join(', ') : '';

// Times are the business's own, whatever this computer's timezone: kept as the
// wall clock and shown as if it were UTC.
const wall = iso => iso.slice(0, 16), utc = iso => new Date(wall(iso).padEnd(16, 'T00:00') + ':00Z'), text = d => d.toISOString().slice(0, 16);
const say = (iso, o) => utc(iso).toLocaleString('en', { timeZone: 'UTC', ...o });
const clock = iso => say(iso, { hour: 'numeric', minute: '2-digit' }).toLowerCase();
const LONG = { weekday: 'long', day: 'numeric', month: 'long', timeZone: 'UTC' }, date = iso => utc(iso.slice(0, 10)).toLocaleDateString('en-GB', LONG);
const span = b => b.day_only ? date(b.start) : `${date(b.start)}, ${clock(b.start)} to ${b.end.slice(0, 10) === b.start.slice(0, 10) ? '' : date(b.end) + ', '}${clock(b.end)}`;
const add = (iso, n) => text(new Date(utc(iso.slice(0, 10)).getTime() + n * 864e5)).slice(0, 10);

let cal, shop = null, clockGap = 0, list = [], view = { kind: 'home' }, timer, cancelled = false;
const now = () => text(new Date(Date.now() + clockGap));
const kind = b => b.kind ? (b.kind === 'blocked' ? 'closed' : 'busy') : b.status !== 'confirmed' ? b.status : b.not_told_yet && !past(b) ? 'wait' : 'booked';
const past = b => wall(b.day_only ? b.start.slice(0, 10) + 'T23:59' : b.start) < now();

// --- messages
function note(words, undo) {
  clearTimeout(timer);
  $('#note').replaceChildren(words, ...(undo ? [button('Undo', () => work('undo_last_change', {}, 'Undone', { undo: false }))] : []));
  timer = setTimeout(() => $('#note').replaceChildren(), 9000);
}
function told(done, r) {
  const tell = r.being_told || [], cannot = r.cannot_be_told || [], moved = (r.rescheduled || []).map(b => `${b.name} to ${b.when}`), left = (r.bookings_still_in_it || []).length;
  return [done, moved.length && `Moved ${moved.join(', ')}`, (r.cancelled || []).length && `Cancelled ${r.cancelled.length}`, tell.length && `Telling ${tell.join(', ')}`,
    cannot.length && `You’ll need to tell ${cannot.join(', ')}: they’ve never written to this number`, left && `Still in that time: ${left}`, r.warning].filter(Boolean).join('. ');
}

// --- changes happen in the background, one after another, in the order made
let queue = Promise.resolve(), pending = 0;
function work(tool, args, done, { undo = true, failed } = {}) {
  pending++;
  const mine = queue.then(() => act(tool, args));
  queue = mine.catch(() => {}).then(() => { if (!--pending) cal.refetchEvents(); });
  return mine.then(r => { note(told(done, r), undo); return r; }, e => { failed?.(); note(why(e) + free(e)); throw e; });
}
const quietly = p => p.catch(() => {});

function dropped(info) {
  const b = info.event.extendedProps.b, start = info.event.startStr.slice(0, 16), end = info.event.end || info.event.start;
  const move = { booking_id: b.booking_id, start: b.day_only ? start.slice(0, 10) : text(info.event.start) };
  if (!b.day_only && info.endDelta) move.minutes = Math.round((end - info.event.start) / 6e4);
  info.event.setProp('classNames', [...info.event.classNames, 'saving']);
  const words = move.minutes ? `${b.name} is now ${move.minutes} minutes` : `Moved ${b.name} to ${date(move.start)}${b.day_only ? '' : ', ' + clock(move.start)}`;
  quietly(work('move_bookings', { moves: [move] }, words, { failed: info.revert }));
}

// --- the calendar
const calendar = () => new FullCalendar.Calendar($('#calendar'), {
  headerToolbar: false, height: '100%', expandRows: true, timeZone: 'UTC', now, nowIndicator: true, firstDay: 1, allDaySlot: false,
  initialView: innerWidth < 820 ? 'timeGridDay' : 'timeGridWeek', slotDuration: '00:30', snapDuration: '00:15', scrollTime: '08:00',
  slotLabelInterval: '01:00', slotLabelFormat: { hour: 'numeric', minute: '2-digit', omitZeroMinute: true, meridiem: 'short' }, dayMaxEvents: true, eventMinHeight: 24,
  views: { timeGridWeek: { dayHeaderFormat: { weekday: 'short', day: 'numeric' } }, timeGridDay: { dayHeaderContent: x => date(x.date.toISOString()) }, listMonth: { noEventsContent: 'Nothing booked this month' } },
  editable: true, selectable: true, selectMirror: true, unselectAuto: false, longPressDelay: 350, eventInteractive: true, slotEventOverlap: false,
  events: async (range, ok, bad) => {
    try {
      const w = await call(`/api/week?from=${range.startStr.slice(0, 10)}&to=${add(range.endStr, -1)}`);
      arrived(w); ok(list.filter(b => cancelled || b.status !== 'cancelled').map(shown));
    } catch (e) { bad(e); note(e.message); }
  },
  eventContent: ({ event }) => { const b = event.extendedProps.b;
    return { domNodes: [el('div', { className: 'chip' }, el('span', { className: 'who' }, event.title), !b ? null : el('small', {}, b.kind || !b.title ? '' : b.title), !b || kind(b) !== 'wait' ? null : el('i', { title: 'Not told yet' }))] }; },
  eventDidMount: ({ el: e, event }) => { const b = event.extendedProps.b; if (b) e.setAttribute('aria-label', `${event.title}, ${span(b)}`); },
  eventClick: info => { info.jsEvent.preventDefault(); open({ kind: 'booking', b: info.event.extendedProps.b }); },
  eventDrop: dropped, eventResize: dropped,
  select: s => { const start = s.allDay ? s.startStr.slice(0, 10) : text(s.start), length = s.allDay ? 0 : (s.end - s.start) / 6e4; open({ kind: 'new', start, minutes: length > 30 ? length : 0, end: s.allDay ? add(s.endStr, -1) : text(s.end) }); },
  datesSet: () => { $('#range').textContent = title(cal.view); views(); },
});
function shown(b) {
  const k = kind(b), fixed = b.kind || b.status !== 'confirmed' || past(b);
  return { id: b.booking_id, title: b.kind ? b.title || (k === 'closed' ? 'Closed' : 'Busy') : b.name || 'No name', start: b.day_only ? b.start.slice(0, 10) : wall(b.start), end: b.day_only ? undefined : wall(b.end), allDay: !!b.day_only,
    editable: !fixed, durationEditable: !fixed && !b.day_only, classNames: [k, !b.day_only && utc(b.end) - utc(b.start) <= 18e5 && 'short', past(b) && 'past', view.b?.booking_id === b.booking_id && 'picked'].filter(Boolean), extendedProps: { b } };
}
function arrived(w) {
  const first = !shop, gap = utc(w.now) - Date.now(); shop = w; list = w.bookings; clockGap = gap;
  $('#name').textContent = w.name || 'Appointments'; document.title = w.name || 'Appointments';
  const hour = +w.now.slice(11, 13); document.body.dataset.light = hour < 5 || hour >= 20 ? 'night' : hour < 11 ? 'morning' : hour < 17 ? 'day' : 'evening';
  const same = list.filter(b => !b.day_only && b.start.slice(0, 10) === b.end.slice(0, 10)), pad = (h, n) => String(Math.min(24, Math.max(0, h + n))).padStart(2, '0') + ':00';
  const from = Math.min(+w.hours.open.slice(0, 2) - 1, ...same.map(b => +b.start.slice(11, 13))), to = Math.max(Math.ceil(+w.hours.close.slice(0, 2) + w.hours.close.slice(3, 5) / 60) + 1, ...same.map(b => Math.ceil(+b.end.slice(11, 13) + b.end.slice(14, 16) / 60)));
  // Options redraw the calendar, so only real changes are set, once this load is done.
  const want = { slotMinTime: pad(from, 0), slotMaxTime: pad(to, 0), allDaySlot: w.hours.per_day, businessHours: w.hours.spans.map(([startTime, endTime]) => ({ daysOfWeek: w.hours.days.map(d => (d + 1) % 7), startTime, endTime })) };
  setTimeout(() => { for (const [k, v] of Object.entries(want)) if (JSON.stringify(cal.getOption(k)) !== JSON.stringify(v)) cal.setOption(k, v); if (first && w.hours.per_day) cal.changeView('dayGridMonth'); });
  if (view.kind === 'booking') { const b = list.find(x => x.booking_id === view.b.booking_id); if (b) { view.b = b; draw(); } }
  if (view.kind === 'home') draw();
}
function title({ type, currentStart: a, currentEnd: b }) {
  const f = new Intl.DateTimeFormat('en-GB', { timeZone: 'UTC', month: /onth/.test(type) ? 'long' : 'short', year: 'numeric', ...(!/onth/.test(type) && { day: 'numeric' }) });
  return f.formatRange(a, new Date(b - 1));
}
const VIEWS = { timeGridDay: 'Day', timeGridWeek: 'Week', dayGridMonth: 'Month', listMonth: 'List' };
function views() { $('#views').replaceChildren(...Object.entries(VIEWS).map(([k, name]) => el('button', { type: 'button', 'data-view': k, 'aria-pressed': String(cal.view.type === k), onclick: () => cal.changeView(k) }, name))); }

// --- the pane beside it
function open(next) {
  view = next; if (next.kind !== 'new') cal.unselect();
  for (const e of cal.getEvents()) { const on = e.id === next.b?.booking_id, had = e.classNames.includes('picked'); if (on !== had) e.setProp('classNames', on ? [...e.classNames, 'picked'] : e.classNames.filter(c => c !== 'picked')); }
  draw(); pane.scrollTop = 0; if (next.kind !== 'home') (pane.querySelector('[autofocus]') || pane).focus({ preventScroll: true });
}
const home = () => open({ kind: 'home' });
function draw() {
  pane.classList.toggle('open', view.kind !== 'home');
  const parts = { home: atHome, booking: details, new: newBooking, edit, move, close: closing, found }[view.kind]();
  pane.replaceChildren(...parts.flat(9).filter(Boolean), ...(view.kind === 'home' ? [] : [button('Close', home, 'back')]));
}
const item = b => el('button', { type: 'button', className: 'item', onclick: () => { cal.gotoDate(b.start.slice(0, 10)); open({ kind: 'booking', b }); } }, el('span', { className: 'dot ' + kind(b) }), el('span', {}, b.name || 'No name', el('small', {}, [b.when || span(b), b.title].filter(Boolean).join(', '))));
function atHome() {
  if (!shop) return [el('p', { className: 'quiet' }, 'Loading your calendar')];
  const next = shop.next.slice(0, 5), waiting = Map.groupBy(shop.messages.filter(m => m.result !== 'told'), m => m.result);
  return [el('h2', {}, date(shop.now)), el('h3', {}, 'Next up'), next.length ? next.map(item) : el('p', { className: 'quiet' }, 'Nobody is booked in the next two weeks. Click a time in the calendar to book someone.'),
    waiting.size ? [el('h3', {}, 'Messages to customers'), ...[...waiting].map(([why, who]) => el('p', {}, [...new Set(who.map(m => m.name || 'Customer'))].join(', '), el('small', { className: 'quiet why' }, why[0].toUpperCase() + why.slice(1))))] : null,
    el('h3', {}, 'What the colours mean'), ...[['booked', 'Booked'], ['wait', 'Booked, but they haven’t been told yet'], ['missed', 'Didn’t come'], ['closed', 'Closed']].map(([k, t]) => el('div', { className: 'state', style: 'margin:6px 0' }, el('span', { className: 'dot ' + k }), t)),
    el('label', { className: 'tick' }, el('input', { type: 'checkbox', checked: cancelled, onchange: e => { cancelled = e.target.checked; cal.refetchEvents(); } }), 'Show cancelled bookings'),
    el('div', { className: 'do' }, button('Close some time', () => open({ kind: 'close', start: shop.now.slice(0, 10), end: shop.now.slice(0, 10) }))),
    el('p', { className: 'quiet' }, shop.test_number ? `Only ${shop.test_number} can book for now. ` : 'Nobody can book yet: add a test number in Settings. ', shop.storage === 'google' ? 'Bookings are in Google Calendar.' : 'Bookings are kept on this Mac.')];
}
const STATE = { booked: 'Booked', wait: 'Booked. They haven’t been told yet', missed: 'Didn’t come', cancelled: 'Cancelled' };
function details() {
  const b = view.b, k = kind(b), id = b.booking_id, go = (tool, args, done) => quietly(work(tool, args, done));
  if (b.kind) return [el('h2', {}, b.title || (k === 'closed' ? 'Closed' : 'Busy')), el('p', {}, span(b)), k === 'closed'
    ? [el('p', { className: 'quiet' }, 'Customers can’t book this time.'), el('div', { className: 'do' }, button('Open it again', () => { go('unblock_time', { block_id: id }, 'Open again'); home(); }, 'main'))] : el('p', { className: 'quiet' }, 'From your Google Calendar. Change it there.')];
  const facts = [['Reason', b.title], ['Phone', b.phone && el('a', { href: 'tel:' + b.phone }, b.phone)], ['Your note', b.note]].filter(f => f[1]);
  return [el('h2', {}, b.name || 'No name'), el('p', {}, span(b)), el('div', { className: 'state' }, el('span', { className: 'dot ' + k }), STATE[k] || b.status),
    facts.length ? el('dl', {}, facts.map(([t, d]) => [el('dt', {}, t), el('dd', {}, d)])) : null,
    el('div', { className: 'do' }, k === 'cancelled' ? button('Restore', () => go('restore_booking', { booking_id: id }, `Restored ${b.name}`), 'main')
      : past(b) ? button(k === 'missed' ? 'They came' : 'Didn’t come', () => go('mark_missed', { booking_id: id, missed: k !== 'missed' }, 'Saved'), 'main')
      : [button('Move', () => open({ kind: 'move', b }), 'main'), button('Next free time', () => go('move_to_next_free', { booking_ids: [id] }, `Moved ${b.name}`)), button('Edit', () => open({ kind: 'edit', b })), button('Cancel booking', () => go('cancel_bookings', { booking_ids: [id] }, `Cancelled ${b.name}`), 'stop')]),
    !past(b) && k !== 'cancelled' && b.status === 'confirmed' ? el('p', { className: 'quiet' }, 'You can also drag it in the calendar.') : null];
}
function form(title, fields, go, send, ...more) {
  const error = el('div', { className: 'error', role: 'alert' }), inputs = {};
  const make = f => { const i = inputs[f.key] = f.choices ? el('select', {}, ...Object.entries(f.choices).map(([k, v]) => el('option', { value: k }, v))) : el(f.long ? 'textarea' : 'input', { type: f.type || 'text', value: f.value ?? '', placeholder: f.hint || '', required: !!f.need, ...(f.min && { min: f.min }), ...(f.focus && { autofocus: true }) }); return el('label', {}, f.label, i); };
  const submit = el('button', { className: 'main', type: 'submit' }, go);
  return [el('h2', {}, title), el('form', { onsubmit: async e => {
    e.preventDefault(); submit.disabled = true; error.textContent = '';
    try { await send(Object.fromEntries(Object.entries(inputs).map(([k, i]) => [k, i.value.trim()]))); } catch (x) { error.textContent = why(x) + free(x); }
    submit.disabled = false;
  } }, ...fields.map(f => Array.isArray(f) ? el('div', { className: 'pair' }, f.map(make)) : make(f)), error, el('div', { className: 'do' }, submit, ...more))];
}
const at = v => v.time ? `${v.day}T${v.time}` : v.day, times = () => !shop?.hours.per_day;
const slot = (start, minutes) => times() ? [{ key: 'day', label: 'Day', type: 'date', value: start.slice(0, 10), need: 1 }, [{ key: 'time', label: 'Time', type: 'time', value: start.slice(11, 16), need: 1 }, { key: 'minutes', label: 'Minutes', type: 'number', min: 5, value: minutes || shop.hours.duration, need: 1 }]] : [{ key: 'day', label: 'Day', type: 'date', value: start.slice(0, 10), need: 1 }];
const length = v => v.minutes ? { minutes: +v.minutes } : {};
const result = r => { const b = (r.bookings || [])[0]; b ? open({ kind: 'booking', b }) : home(); };
function newBooking() {
  const start = view.start || shop.now.slice(0, 10);
  return [...form('New booking', [{ key: 'name', label: 'Name', need: 1, focus: 1 }, { key: 'phone', label: 'Phone, with country code', type: 'tel', hint: '+91 98765 43210' }, ...slot(start, view.minutes), { key: 'title', label: 'Reason (optional)' }, { key: 'note', label: 'Note only you see (optional)' }], 'Book',
    async v => result(await work('create_booking', { name: v.name, start: at(v), ...length(v), ...(v.phone && { phone: v.phone }), title: v.title, note: v.note }, `Booked ${v.name}`))),
    view.end ? button('Close this time instead', () => open({ kind: 'close', start: view.start, end: view.end }), 'plain') : null];
}
const move = () => { const b = view.b; return form(`Move ${b.name}`, b.day_only ? [{ key: 'day', label: 'Day', type: 'date', value: b.start.slice(0, 10), need: 1, focus: 1 }] : slot(wall(b.start), (utc(b.end) - utc(b.start)) / 6e4), 'Move', async v => result(await work('move_bookings', { moves: [{ booking_id: b.booking_id, start: at(v), ...length(v) }] }, `Moved ${b.name}`)), button('Back', () => open({ kind: 'booking', b }))); };
const edit = () => { const b = view.b; return form('Edit booking', [{ key: 'name', label: 'Name', value: b.name, need: 1, focus: 1 }, { key: 'phone', label: 'Phone', type: 'tel', value: b.phone }, { key: 'title', label: 'Reason', value: b.title }, { key: 'note', label: 'Note only you see', value: b.note, long: 1 }], 'Save',
  async v => { const changed = Object.fromEntries(Object.entries(v).filter(([k, x]) => x !== (b[k] || ''))); Object.keys(changed).length ? result(await work('edit_booking', { booking_id: b.booking_id, ...changed }, 'Saved')) : open({ kind: 'booking', b }); }, button('Back', () => open({ kind: 'booking', b }))); };
const closing = () => form('Close some time', [[{ key: 'a', label: 'From', type: 'date', value: view.start.slice(0, 10), need: 1 }, { key: 'at', label: 'Time, or all day', type: 'time', value: view.start.slice(11, 16) }], [{ key: 'b', label: 'To', type: 'date', value: view.end.slice(0, 10), need: 1 }, { key: 'bt', label: 'Time, or all day', type: 'time', value: view.end.slice(11, 16) }],
  { key: 'bookings', label: 'Bookings already in it', choices: { reschedule: 'Move to their next free time', keep: 'Leave them', cancel: 'Cancel them' } }, { key: 'title', label: 'Reason only you see (optional)' }], 'Close it',
  async v => { await work('block_time', { start: at({ day: v.a, time: v.at }), end: at({ day: v.b, time: v.bt }), title: v.title, bookings: v.bookings }, 'Closed'); home(); });
const found = () => [el('h2', {}, `“${view.q}”`), view.list.length ? view.list.slice(0, 50).map(item) : el('p', { className: 'quiet' }, 'Nothing found in the last or next 6 months.')];
$('#search').onsubmit = async e => {
  e.preventDefault(); const q = e.target.querySelector('input').value.trim(); if (!q) return home();
  try { const day = shop.now.slice(0, 10), r = await act('show_bookings', { query: q, first_day: add(day, -180), last_day: add(day, 180), include_cancelled: true }); open({ kind: 'found', q, list: r.bookings.filter(b => !b.kind).reverse() }); } catch (x) { note(x.message); }
};

// --- settings
async function preferences() {
  const s = await call('/api/settings'), main = $('#settings > div'), inputs = {}, before = {}, error = el('div', { className: 'error', role: 'alert' });
  const choices = { 'ask-reason': { yes: 'Yes', no: 'No' }, mode: { times: 'Set times', 'per-day': 'A number per day' } };
  const field = x => { before[x.key] = x.value; const c = choices[x.key]; inputs[x.key] = c ? el('select', {}, ...Object.entries(c).map(([k, v]) => el('option', { value: k, selected: k === x.value }, v))) : el(x.long ? 'textarea' : 'input', { value: x.value }); return el('label', {}, x.label.replace(' (yes or no)', ''), inputs[x.key]); };
  const save = async sure => {
    const changes = Object.fromEntries(Object.entries(inputs).filter(([k, i]) => i.value !== before[k]).map(([k, i]) => [k, i.value])); error.textContent = '';
    if (!Object.keys(changes).length) return note('Nothing to save');
    try { await call('/api/settings', { changes, sure }); note('Saved. Your agents use it from their next message', true); preferences(); }
    catch (e) {
      const hit = e.data?.bookings_outside_hours; if (!hit) return error.textContent = e.message;
      box.replaceChildren(el('h2', {}, 'Save the new hours?'), el('p', {}, 'These bookings would be outside them. They stay where they are, and nobody is told:'), ...hit.map(b => el('div', {}, `${b.when}, ${b.name}`)),
        el('div', { className: 'do' }, button('Save anyway', () => { box.close(); save(true); }, 'main'), button('Go back', () => box.close()))); box.showModal();
    }
  };
  const group = (title, ...kids) => el('fieldset', { className: 'glass' }, el('legend', {}, title), ...kids), number = el('input', { type: 'tel', value: s.test_number, placeholder: '+91 98765 43210' });
  const checks = el('div', {}, 'Checking'), key = el('input', { type: 'file', accept: '.json,application/json' });
  const once = (words, fn, done) => button(words, async e => { e.target.disabled = true; try { await fn(); note(done); } catch (x) { note(x.message); } e.target.disabled = false; });
  main.replaceChildren(group('Connections', checks),
    group('Who can book', el('label', {}, 'Test number: the one phone that can book as a customer', number), once('Save number', () => call('/api/settings', { test_number: number.value }), 'Saved')),
    s.storage === 'google' ? '' : group('Google Calendar', el('p', {}, 'Easiest: run ', el('code', {}, 'appointments connect google'), '. Or choose the key file you downloaded from Google here, then sign in in the window that opens.'), key,
      el('div', { className: 'do' }, once('Connect', async () => { if (!key.files[0]) throw Error('Choose the key file first'); await call('/api/google', { key: await key.files[0].text() }); }, 'Google Calendar is connected'))),
    ...[...new Set(s.settings.map(x => x.group))].map(g => group(g, ...s.settings.filter(x => x.group === g).map(field))),
    el('div', { className: 'glass save' }, error, button('Save settings', () => save(false), 'main')));
  call('/api/status').then(r => checks.replaceChildren(...r.checks.map(c => el('div', { className: 'check' }, el('span', { className: c.ok ? 'yes' : 'no', 'aria-label': c.ok ? 'Works' : 'Needs you' }, c.ok ? '✓' : '✗'), el('div', {}, c.what, el('small', {}, c.detail, ...(c.fix ? ['. Run: ', el('code', {}, c.fix)] : []))))))).catch(e => checks.textContent = e.message);
}
function page(settings) {
  $('#settings').hidden = !settings; $('#desk').hidden = settings; document.querySelectorAll('.calendar-only').forEach(e => e.hidden = settings);
  $('#settings-button').textContent = settings ? 'Back to calendar' : 'Settings'; $('#settings-button').style.marginLeft = settings ? 'auto' : '';
  settings ? preferences().catch(e => note(e.message)) : (cal?.updateSize(), cal?.refetchEvents());
}
$('#settings-button').onclick = () => page($('#settings').hidden);
$('#new').onclick = () => shop && open({ kind: 'new', start: (cal.view.currentStart > utc(shop.now) ? text(cal.view.currentStart) : shop.now).slice(0, 10) });
$('#earlier').onclick = () => cal?.prev(); $('#later').onclick = () => cal?.next(); $('#today').onclick = () => cal?.today();
document.onkeydown = e => { if (e.key === 'Escape' && !box.open && view.kind !== 'home') home(); };
// The calendar reads the clock once, when it is made: the business's clock comes first.
async function start() {
  try { const w = await call('/api/week'); clockGap = utc(w.now) - Date.now(); } catch (e) { note(e.message); return setTimeout(start, 5000); }
  cal = calendar(); cal.render();
}
draw(); start();
// Bookings made in chat appear by themselves; never in the middle of a change here.
setInterval(() => { if (cal && !pending && !$('#desk').hidden && !document.hidden && !document.querySelector('.fc-event-dragging, .fc-event-resizing')) cal.refetchEvents(); }, 15000);
