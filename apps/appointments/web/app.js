'use strict';
const card = $('#card');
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
const why = e => (e.data?.problems?.length ? e.data.problems.map(p => p.reason).join(' ') : e.message) + (e.data?.free_times?.length ? ' Free then: ' + e.data.free_times.slice(0, 6).map(clock).join(', ') : '');

// Times are the business's own, whatever this computer's timezone: kept as the
// wall clock and shown as if it were UTC.
const wall = iso => iso.slice(0, 16), utc = iso => new Date(wall(iso).padEnd(16, 'T00:00') + ':00Z'), text = d => d.toISOString().slice(0, 16);
const say = (iso, o) => utc(iso.slice(0, 10)).toLocaleDateString('en-GB', { timeZone: 'UTC', ...o });
const clock = iso => utc(iso).toLocaleTimeString('en', { timeZone: 'UTC', hour: 'numeric', minute: '2-digit' }).toLowerCase();
const add = (iso, n) => text(new Date(utc(iso.slice(0, 10)).getTime() + n * 864e5)).slice(0, 10);
const date = iso => say(iso, { weekday: 'long', day: 'numeric', month: 'long' });
const near = iso => shop && iso.slice(0, 10) === shop.now.slice(0, 10) ? 'Today' : shop && iso.slice(0, 10) === add(shop.now, 1) ? 'Tomorrow' : say(iso, { weekday: 'short', day: 'numeric', month: 'short' });
const lastDay = b => b.end.slice(11, 16) === '00:00' ? add(b.end, -1) : b.end.slice(0, 10), whole = b => b.start.slice(11, 16) === '00:00' && b.end.slice(11, 16) === '00:00';
const time = b => b.day_only ? 'Any time' : whole(b) ? 'All day' : `${clock(b.start)} – ${clock(b.end)}`;
const span = b => lastDay(b) === b.start.slice(0, 10) || b.day_only ? `${date(b.start)}, ${time(b).toLowerCase()}` : whole(b) ? `${date(b.start)} to ${date(lastDay(b))}` : `${date(b.start)}, ${clock(b.start)} to ${date(b.end)}, ${clock(b.end)}`;
const minutes = b => (utc(b.end) - utc(b.start)) / 6e4;

let cal, mini, shop = null, clockGap = 0, list = [], loaded = '', cached = false, query = '', picked = null, cancelled = false;
const now = () => text(new Date(Date.now() + clockGap)), perDay = () => shop?.hours.per_day;
const past = b => wall(b.day_only ? b.start.slice(0, 10) + 'T23:59' : b.start) < now();
const reach = b => shop?.reachable.includes(b.phone);
const kind = b => b.kind ? (b.kind === 'blocked' ? 'blocked' : 'busy') : b.status !== 'confirmed' ? b.status : b.not_told_yet && !past(b) ? 'wait' : 'booked';
const fits = (b, q = query) => !q || (!b.kind || b.kind === 'blocked') && [b.name, b.title, b.note, b.phone].some(x => x?.toLowerCase().includes(q)) || /^\+?[\d ()-]{3,}$/.test(q) && !!b.phone?.includes(q.replace(/\D/g, ''));
const telling = b => reach(b) ? `${b.name} will get a message about it.` : `${b.name} has never written to this number, so you’ll need to tell them yourself.`;

// --- changes happen in the background, one after another, in the order made
function told(done, r) {
  const tell = r.being_told || [], cannot = r.cannot_be_told || [], moved = (r.rescheduled || []).map(b => `${b.name} to ${b.when}`), left = (r.bookings_still_in_it || []).length;
  return [done, moved.length && `Moved ${moved.join(', ')}`, (r.cancelled || []).length && `Cancelled ${r.cancelled.map(b => b.name).join(', ')}`, tell.length && `Telling ${tell.join(', ')}`, cannot.length && `Please tell ${cannot.join(', ')} yourself`, left && `${left} still in that time`, r.warning].filter(Boolean).join('. ');
}
let queue = Promise.resolve(), pending = 0;
function work(tool, args, done, { canUndo = true, quiet, failed } = {}) {
  pending++;
  const mine = queue.then(() => act(tool, args));
  queue = mine.catch(() => {}).then(() => { if (!--pending) refresh(); });
  return mine.then(r => { note(quiet ? done : told(done, r), canUndo ? undo : null); return r; }, e => { failed?.(); throw e; });
}
const quietly = p => p.catch(e => note(why(e), null, true));
const undo = () => quietly(work('undo_last_change', {}, 'Undone', { canUndo: false }));
const refresh = () => cal?.refetchEvents(), repaint = () => { cached = true; refresh(); };

// A drag is only a proposal until they say yes.
async function dropped(info) {
  const b = info.event.extendedProps.b, start = b.day_only ? info.event.startStr.slice(0, 10) : text(info.event.start), end = info.event.end && text(info.event.end);
  hideCard();
  const move = { booking_id: b.booking_id, start }, size = !!info.endDelta; if (size) move.minutes = Math.round((info.event.end - info.event.start) / 6e4);
  const after = b.day_only ? { ...b, start, end: start } : { ...b, start, end };
  const yes = await ask({ title: size ? `Change the length of ${b.name}’s booking?` : `Move ${b.name}?`, body: [change(b, after), telling(b)], yes: size ? 'Change length' : 'Move booking', no: 'Leave it' });
  if (!yes) return info.revert();
  info.event.setProp('classNames', [...info.event.classNames, 'saving']);
  quietly(work('move_bookings', { moves: [move] }, size ? `${b.name}’s booking is now ${move.minutes} minutes` : `Moved ${b.name} to ${toDay(start)}${b.day_only ? '' : ', ' + clock(start)}`, { failed: info.revert }));
}
const change = (a, b) => el('div', { className: 'change' }, el('div', {}, el('small', {}, 'Now'), el('b', {}, near(a.start)), time(a)), icon('arrow-right'), el('div', {}, el('small', {}, 'New'), el('b', {}, near(b.start)), time(b)));

// --- the calendar: FullCalendar
const toDay = iso => near(iso).replace(/^To/, 'to');
const VIEWS = { timeGridDay: 'Day', timeGridWeek: 'Week', dayGridMonth: 'Month', listMonth: 'List' };
const calendar = () => new FullCalendar.Calendar($('#calendar'), {
  headerToolbar: false, height: '100%', expandRows: true, timeZone: 'UTC', now, nowIndicator: true, firstDay: 1, allDaySlot: false,
  initialView: innerWidth < 860 ? 'timeGridDay' : 'timeGridWeek', slotDuration: '00:30', snapDuration: '00:15', scrollTime: '08:00',
  slotLabelInterval: '01:00', slotLabelFormat: { hour: 'numeric', minute: '2-digit', omitZeroMinute: true, meridiem: 'short' }, dayMaxEvents: true, eventMinHeight: 24, eventTimeFormat: { hour: 'numeric', minute: '2-digit', meridiem: 'short' },
  dayHeaderContent: x => { const d = x.date.toISOString(); return x.view.type === 'dayGridMonth' ? say(d, { weekday: 'short' }) : { domNodes: [el('span', { className: 'weekday' }, say(d, { weekday: x.view.type === 'timeGridDay' ? 'long' : 'short' })), x.view.type === 'listMonth' ? '' : el('span', { className: 'number' }, say(d, { day: 'numeric' }))] }; },
  views: { listMonth: { listDayFormat: x => date(x.date.marker.toISOString()), listDaySideFormat: false, dayHeaderContent: null, noEventsContent: () => query ? `No booking this month matches “${query}”` : 'Nothing booked this month' } },
  editable: true, selectable: true, selectMirror: true, unselectAuto: false, longPressDelay: 350, eventInteractive: true, slotEventOverlap: false,
  events: async (range, ok, bad) => {
    const key = range.startStr + range.endStr;
    try {
      if (!cached || key !== loaded) { arrived(await call(`/api/week?from=${range.startStr.slice(0, 10)}&to=${add(range.endStr, -1)}`)); loaded = key; }
      cached = false;
      // The month and the list show matches only; a day keeps the rest, faded, so free time stays clear.
      const strict = /onth/.test(cal.view.type); ok(list.filter(b => (cancelled || b.status !== 'cancelled') && (!strict || fits(b))).map(shown));
    } catch (e) { bad(e); note(e.message, null, true); }
  },
  eventContent: ({ event, view }) => { const b = event.extendedProps.b; if (!b) return { domNodes: [el('div', { className: 'chip' })] };
    const late = kind(b) === 'wait' && reach(b), at = !b.kind && !b.day_only && !/list/.test(view.type) && (view.type === 'dayGridMonth' || minutes(b) > 30);
    return { domNodes: [el('div', { className: 'chip' }, b.kind === 'blocked' && icon('calendar-off'), el('span', { className: 'who' }, marked(event.title)), at && el('time', {}, view.type === 'dayGridMonth' ? clock(b.start).replace(':00', '').replace(' ', '') : clock(b.start)), !b.kind && b.title && el('small', {}, marked(b.title)), late && el('i', { title: 'Being told' }))] }; },
  eventDidMount: ({ el: e, event }) => { const b = event.extendedProps.b; if (b) e.setAttribute('aria-label', `${event.title}, ${span(b)}`); },
  eventClick: info => { info.jsEvent.preventDefault(); showBooking(info.event.extendedProps.b, info.el); },
  eventDragStart: hideCard, eventResizeStart: hideCard, eventDrop: dropped, eventResize: dropped, select: chosen,
  datesSet: () => { hideCard(); $('#range').textContent = title(cal.view); $('#views').replaceChildren(...Object.entries(VIEWS).map(([k, n]) => el('button', { type: 'button', 'data-view': k, 'aria-pressed': String(cal.view.type === k), title: `${n} (${n[0]})`, onclick: () => cal.changeView(k) }, n)));
    const d = text(cal.getDate()).slice(0, 10); if (mini) { mini.jumpToDate(d); mini.setDate(d); } },
});
function title({ type, currentStart: a, currentEnd: b }) {
  if (type === 'timeGridDay') return date(a.toISOString());
  return new Intl.DateTimeFormat('en-GB', { timeZone: 'UTC', month: /onth/.test(type) ? 'long' : 'short', year: 'numeric', ...(!/onth/.test(type) && { day: 'numeric' }) }).formatRange(a, new Date(b - 1));
}
function marked(words) {
  const at = query ? words.toLowerCase().indexOf(query) : -1;
  return at < 0 ? words : [words.slice(0, at), el('mark', {}, words.slice(at, at + query.length)), words.slice(at + query.length)];
}
function shown(b) {
  const k = kind(b), fixed = b.kind || b.status !== 'confirmed' || past(b), live = k === 'booked' && !b.day_only && wall(b.start) <= now() && now() < wall(b.end);
  return { id: b.booking_id, title: b.kind ? b.title || (k === 'blocked' ? 'Blocked' : 'Busy') : b.name || 'No name', start: b.day_only ? b.start.slice(0, 10) : wall(b.start), end: b.day_only ? undefined : wall(b.end), allDay: !!b.day_only,
    editable: !fixed, durationEditable: !fixed && !b.day_only, classNames: [k, !b.day_only && minutes(b) <= 30 && 'short', live ? 'live' : past(b) && !b.kind && 'past', query && (fits(b) ? 'hit' : 'miss'), picked === b.booking_id && 'picked'].filter(Boolean), extendedProps: { b } };
}
function arrived(w) {
  const first = !shop; shop = w; list = w.bookings; clockGap = utc(w.now) - Date.now();
  $('#name').textContent = document.title = w.name || 'Appointments';
  const same = list.filter(b => !b.day_only && b.start.slice(0, 10) === b.end.slice(0, 10)), pad = h => String(Math.min(24, Math.max(0, h))).padStart(2, '0') + ':00', up = t => Math.ceil(+t.slice(0, 2) + t.slice(3, 5) / 60);
  // Options redraw the calendar, so only real changes are set, once this load is done.
  const want = { slotMinTime: pad(Math.min(w.hours.open.slice(0, 2) - 1, ...same.map(b => +b.start.slice(11, 13)))), slotMaxTime: pad(Math.max(up(w.hours.close) + 1, ...same.map(b => up(b.end.slice(11, 16))))), allDaySlot: w.hours.per_day,
    businessHours: w.hours.spans.map(([startTime, endTime]) => ({ daysOfWeek: w.hours.days.map(d => (d + 1) % 7), startTime, endTime })) };
  setTimeout(() => { for (const [k, v] of Object.entries(want)) if (JSON.stringify(cal.getOption(k)) !== JSON.stringify(v)) cal.setOption(k, v); if (first && w.hours.per_day) cal.changeView('dayGridMonth'); });
  const next = w.next.slice(0, 5);
  $('#next').replaceChildren(el('h3', {}, 'Next up'), ...(next.length ? next.map(item) : [el('p', { className: 'quiet' }, 'Nobody is booked in the next two weeks.')]),
    ...(w.test_number ? [] : [el('div', { className: 'notice' }, 'Nobody can book by message yet.', button('Add a test number', () => openSettings('People'), 'quiet'))]));
}
const item = b => el('button', { type: 'button', className: 'item ' + kind(b), onclick: () => goTo(b) }, el('span', {}, el('b', {}, b.name || 'No name'), el('small', {}, `${near(b.start)}, ${b.day_only ? 'any time' : clock(b.start)}`, b.title && ` for ${b.title}`)), b.not_told_yet && !past(b) && !reach(b) && b.status === 'confirmed' && el('span', { className: 'tell', title: 'You’ll need to tell them yourself' }, icon('phone')));
function goTo(b) {
  if (innerWidth < 860) document.body.classList.remove('rail-open');
  if (b.status === 'cancelled' && !cancelled) { cancelled = true; $('#cancelled').checked = true; }
  hideNote(); hideCard(); cal.gotoDate(b.start.slice(0, 10)); picked = b.booking_id; refresh();
  // The calendar draws it a moment later; then bring it into view and open the card beside it.
  let tries = 0; const wait = setInterval(() => {
    const e = document.querySelector('#calendar .fc-event.picked'); if (picked !== b.booking_id) return clearInterval(wait);
    if (!e && ++tries < 20) return;
    clearInterval(wait); e?.scrollIntoView({ block: 'center' }); showBooking(b, e);
  }, 60);
}

// --- the card beside a booking or a chosen time
function showCard(kids, anchor) {
  card.replaceChildren(...kids.flat(9).filter(Boolean)); card.hidden = false;
  const r = anchor?.getBoundingClientRect ? anchor.getBoundingClientRect() : anchor, w = card.offsetWidth, h = card.offsetHeight;
  if (innerWidth < 860) card.style.cssText = '';
  else if (!r) card.style.cssText = `left:${innerWidth - w - 24}px;top:${$('#calendar').getBoundingClientRect().top + 16}px`;
  else { const left = r.right + 10 + w < innerWidth ? r.right + 10 : r.left - w - 10 > 0 ? r.left - w - 10 : Math.max(10, Math.min(r.left, innerWidth - w - 10)); card.style.cssText = `left:${left}px;top:${Math.max(10, Math.min(r.top, innerHeight - h - 10))}px`; }
}
function hideCard() { if (card.hidden) return; card.hidden = true; pick(null); cal?.unselect(); }
function pick(id) { picked = id; for (const e of cal?.getEvents() || []) { const had = e.classNames.includes('picked'); if (had !== (e.id === id)) e.setProp('classNames', had ? e.classNames.filter(c => c !== 'picked') : [...e.classNames, 'picked']); } }
const STATE = { booked: 'Booked', missed: 'Didn’t come', cancelled: 'Cancelled', blocked: 'Customers can’t book this time', busy: 'From your Google Calendar. Change it there.' };
function showBooking(b, anchor) {
  cal.unselect(); if (anchor) { const r = anchor.getBoundingClientRect(); anchor = { left: r.left, right: r.right, top: r.top }; } pick(b.booking_id);
  const k = kind(b), id = b.booking_id, first = b.name || 'No name';
  const sure = async (question, tool, args, done, how) => { hideCard(); if (await ask(question)) quietly(work(tool, args, done, how)); };
  const head = (words, sub) => el('header', {}, el('div', {}, el('h2', {}, words), el('p', {}, sub)), iconButton('Close', 'x', hideCard));
  if (b.kind) showCard([head(b.title || (k === 'blocked' ? 'Blocked' : 'Busy'), span(b)), el('p', { className: 'state ' + k }, STATE[k]), k === 'blocked' && el('footer', {}, button('Unblock', () => sure({ title: 'Open this time again?', body: [span(b), 'Customers will be able to book it.'], yes: 'Unblock' }, 'unblock_time', { block_id: id }, 'Unblocked'), 'main', 'rotate-ccw'))], anchor);
  else showCard([head(first, span(b)), el('p', { className: 'state ' + k }, k === 'wait' ? (reach(b) ? 'Booked. They’re being told' : 'Booked. You’ll need to tell them yourself') : STATE[k] || b.status),
    (b.title || b.phone || b.note) && el('dl', {}, [['Reason', b.title], ['Phone', b.phone && el('a', { href: 'tel:' + b.phone }, b.phone)], ['Your note', b.note]].filter(f => f[1]).map(([t, d]) => el('div', {}, el('dt', {}, t), el('dd', {}, d)))),
    el('footer', {}, k === 'cancelled' ? button('Restore', () => sure({ title: `Restore ${first}’s booking?`, body: [span(b), telling(b)], yes: 'Restore' }, 'restore_booking', { booking_id: id }, `Restored ${first}`), 'main', 'rotate-ccw')
      : past(b) ? [button(k === 'missed' ? 'They came' : 'Didn’t come', () => sure({ title: k === 'missed' ? `${first} came after all?` : `${first} didn’t come?`, body: k === 'missed' ? 'This clears the missed booking.' : 'It counts towards their missed bookings. They aren’t told.', yes: k === 'missed' ? 'They came' : 'Mark as missed' }, 'mark_missed', { booking_id: id, missed: k !== 'missed' }, 'Saved', { quiet: true }), 'main', k === 'missed' ? 'check' : 'user-x'), button('Edit', () => editBooking(b), '', 'pencil')]
      : [button('Move', () => moveBooking(b), 'main', 'move'), button('Edit', () => editBooking(b), '', 'pencil'), button('Cancel booking', () => sure({ title: `Cancel ${first}’s booking?`, body: [span(b), telling(b)], yes: 'Cancel booking', no: 'Keep it', bad: true }, 'cancel_bookings', { booking_ids: [id] }, `Cancelled ${first}`), 'bad', 'trash-2')])], anchor);
  card.focus({ preventScroll: true });
}
function chosen(s) {
  const b = s.allDay ? { start: s.startStr.slice(0, 10) + 'T00:00', end: s.endStr.slice(0, 10) + 'T00:00' } : { start: text(s.start), end: text(s.end) }, length = s.allDay || minutes(b) <= 30 ? 0 : minutes(b), x = s.jsEvent;
  pick(null); picked = null;
  const gone = b.end <= now();
  showCard([el('header', {}, el('div', {}, el('h2', {}, near(b.start)), el('p', {}, lastDay(b) !== b.start.slice(0, 10) ? `to ${toDay(lastDay(b))}` : time(b))), iconButton('Close', 'x', hideCard)), gone ? el('p', { className: 'quiet' }, 'This time has passed.') : el('footer', {}, button('New booking', () => newBooking(s.allDay ? b.start.slice(0, 10) : b.start, length), 'main', 'plus'), button('Block time', () => blockTime(b.start, b.end), '', 'calendar-off'))], x ? { left: x.clientX, right: x.clientX, top: x.clientY - 20 } : null);
}

// --- forms
function form({ title, fields, go, send, also, changed }) {
  const error = el('p', { className: 'error', role: 'alert' }), submit = el('button', { className: 'main', type: 'submit', form: 'form' }, go);
  const f = el('form', { id: 'form', onsubmit: async e => {
    e.preventDefault(); submit.disabled = true; error.textContent = '';
    try { await send(); m.close(); } catch (x) { error.textContent = why(x); }
    submit.disabled = false;
  } }, fields, error);
  const state = () => JSON.stringify([...f.querySelectorAll('input, textarea, .segments')].map(i => i.dataset.value ?? (i.type === 'checkbox' ? i.checked : i.value)));
  hideCard(); const m = modal({ title, body: f, foot: [also, button('Close', () => m.leave()), submit], changed: () => state() !== start }), start = state(); return m;
}
const input = (value, more = {}) => el(more.long ? 'textarea' : 'input', { value: value || '', ...(more.long ? {} : { type: more.type || 'text' }), placeholder: more.hint || null, required: !!more.need, maxlength: more.max || null, 'data-first': more.first });

// A day, a time and a length, with that day's free times to choose from.
function slot(start, length, busy) {
  const day = dateInput(start.slice(0, 10)), at = timeInput(start.slice(11, 16)), size = el('input', { type: 'number', min: 5, max: 480, step: 5, value: length || shop.hours.duration }), free = el('div', { className: 'free' });
  let turn = 0;
  const light = () => free.querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.at === at.value)));
  const load = async () => {
    const mine = ++turn; let r; try { r = await act('show_day', { day: day.value }); } catch (e) { r = { reason: why(e) }; }
    if (mine !== turn) return;
    if (r.limit) return free.replaceChildren(el('small', {}, `${r.booked} of ${r.limit} booked that day`));
    const times = (r.free_times || []).filter(t => wall(t) > now());
    free.replaceChildren(el('small', {}, r.reason || (r.open === false ? 'You’re closed that day. You can still book it.' : times.length ? 'Free times' : 'No free times left that day')), el('div', {}, times.map(t => el('button', { type: 'button', 'data-at': t.slice(11, 16), onclick: () => setPick(at, t.slice(11, 16)) }, clock(t))))); light();
  };
  day.addEventListener('change', load); at.addEventListener('change', light); load();
  const next = async () => { for (let i = 0, d = day.value; i < 30; i++, d = add(d, 1)) { const r = await act('show_day', { day: d }), from = i || !at.value ? '' : `${d}T${at.value}`, t = (r.free_times || []).find(t => wall(t) > now() && wall(t) > from); if (t) { setPick(day, d); setPick(at, t.slice(11, 16)); return; } } note('Nothing is free in the next 30 days', null, true); };
  return { fields: perDay() || busy?.day_only ? [field('Day', day), free] : [el('div', { className: 'three' }, field('Day', day), field('Time', at), field('Minutes', size)), free], next,
    read: () => { if (perDay() || busy?.day_only) return { start: day.value }; if (!at.value) throw Error('Choose a time'); return { start: `${day.value}T${at.value}`, minutes: +size.value }; } };
}
function newBooking(start, length) {
  const name = input('', { need: 1, first: 1, max: 80 }), phone = input('', { type: 'tel', hint: '+91 98765 43210' }), reason = input('', { max: 120 }), own = input('', { long: 1, max: 500 }), s = slot(start || shop.now.slice(0, 10), length);
  form({ title: 'New booking', go: 'Book', fields: [field('Name', name), field('Phone (optional)', phone, 'With the country code, so they can be told about changes'), s.fields, field('Reason (optional)', reason), field('Note only you see (optional)', own)],
    send: () => work('create_booking', { name: name.value.trim(), ...s.read(), ...(phone.value.trim() && { phone: phone.value.trim() }), title: reason.value.trim(), note: own.value.trim() }, `Booked ${name.value.trim()}`) });
}
function moveBooking(b) {
  const s = slot(wall(b.start), minutes(b), b);
  form({ title: `Move ${b.name}`, go: 'Move booking', also: b.day_only || perDay() ? null : button('Next free time', () => quietly(s.next()), 'quiet'), fields: [el('p', { className: 'quiet' }, `Now ${span(b)}. ${telling(b)}`), s.fields],
    send: async () => { const to = s.read(); if (to.minutes === minutes(b)) delete to.minutes; if (to.start === wall(b.start) && !to.minutes) throw Error('That’s the time it has now. Choose another.'); await work('move_bookings', { moves: [{ booking_id: b.booking_id, ...to }] }, `Moved ${b.name} to ${toDay(to.start)}${to.start.length > 10 ? ', ' + clock(to.start) : ''}`); } });
}
function editBooking(b) {
  const all = { name: input(b.name, { need: 1, first: 1, max: 80 }), phone: input(b.phone, { type: 'tel' }), title: input(b.title, { max: 120 }), note: input(b.note, { long: 1, max: 500 }) };
  form({ title: 'Edit booking', go: 'Save changes', fields: [el('p', { className: 'quiet' }, span(b)), field('Name', all.name), field('Phone', all.phone), field('Reason', all.title), field('Note only you see', all.note)],
    send: async () => { const c = Object.fromEntries(Object.entries(all).map(([k, i]) => [k, i.value.trim()]).filter(([k, v]) => v !== (b[k] || ''))); if (Object.keys(c).length) await work('edit_booking', { booking_id: b.booking_id, ...c }, `Saved ${c.name || b.name}’s booking`, { quiet: Object.keys(c).join() === 'note' }); } });
}
function blockTime(start, end) {
  const day = shop.now.slice(0, 10); start ||= day + 'T00:00'; end ||= add(day, 1) + 'T00:00';
  const all = el('input', { type: 'checkbox', checked: whole({ start, end }) }), a = dateInput(start.slice(0, 10), 'From day'), z = dateInput(lastDay({ end }), 'To day'), at = timeInput(whole({ start, end }) ? shop.hours.open : start.slice(11, 16), 'From time'), zt = timeInput(whole({ start, end }) ? shop.hours.close : end.slice(11, 16), 'To time');
  const reason = input('', { max: 120, hint: 'Lunch, holiday, hospital round' }), inside = el('div'), what = choices({ reschedule: 'Move them', keep: 'Leave them', cancel: 'Cancel them' }, 'reschedule', 'Bookings in this time');
  const from = () => all.checked ? a.value : `${a.value}T${at.value}`, to = () => all.checked ? z.value : `${z.value}T${zt.value}`; let turn = 0, hit = [];
  const look = async () => {
    a.closest('form')?.classList.toggle('all-day', all.checked); if (z.value < a.value) return setPick(z, a.value);
    const mine = ++turn, begin = all.checked ? a.value + 'T00:00' : from(), finish = all.checked ? add(z.value, 1) + 'T00:00' : to();
    let r; try { r = await act('show_bookings', { first_day: a.value, last_day: z.value }); } catch { return; } if (mine !== turn) return;
    hit = r.bookings.filter(b => !b.kind && b.status === 'confirmed' && !past(b) && wall(b.start) < finish && wall(b.end) > begin);
    inside.replaceChildren(...(hit.length ? [el('div', { className: 'field' }, el('span', {}, `${hit.length} booking${hit.length > 1 ? 's' : ''} in this time`), el('ul', {}, hit.slice(0, 6).map(b => el('li', {}, `${b.name}, ${near(b.start)} ${time(b)}`)), hit.length > 6 && el('li', {}, `and ${hit.length - 6} more`)), what, el('small', {}, 'Move them puts each one in the next free time and tells them.'))] : []));
  };
  form({ title: 'Block time', go: 'Block time', fields: [el('p', { className: 'quiet' }, 'Customers can’t book a time you block.'), el('label', { className: 'switch' }, all, el('span', {}, 'All day')), el('div', { className: 'two' }, field('From', a), field('Time', at)), el('div', { className: 'two' }, field('To', z), field('Time', zt)), inside, field('Reason only you see (optional)', reason)],
    send: async () => {
      if (hit.length && what.dataset.value !== 'keep' && !await ask({ title: what.dataset.value === 'cancel' ? `Cancel ${hit.length} booking${hit.length > 1 ? 's' : ''}?` : `Move ${hit.length} booking${hit.length > 1 ? 's' : ''}?`, body: `${hit.map(b => b.name).join(', ')}. Anyone who has written to this number gets a message.`, yes: what.dataset.value === 'cancel' ? 'Block and cancel' : 'Block and move', bad: what.dataset.value === 'cancel' })) throw Error('Nothing was changed.');
      await work('block_time', { start: from(), end: to(), title: reason.value.trim(), bookings: what.dataset.value }, 'Time blocked');
    } });
  for (const i of [all, a, z, at, zt]) i.addEventListener('change', look); look();
}

// --- find: marks matches in the calendar as you type, and lists them all
const finder = $('#find input'), found = $('#found'); let findTurn = 0, findTimer;
function search() {
  const q = finder.value.trim().toLowerCase(); if (q === query) return; query = q; $('#find').classList.toggle('on', !!q); hideCard(); repaint(); clearTimeout(findTimer);
  if (!q) { findTurn++; found.hidden = true; return; }
  findTimer = setTimeout(async () => {
    const mine = ++findTurn, day = shop.now.slice(0, 10); let r;
    try { r = await act('show_bookings', { query: q, first_day: add(day, -180), last_day: add(day, 180), include_cancelled: true }); } catch (e) { return note(why(e), null, true); }
    if (mine !== findTurn) return;
    const hits = r.bookings.filter(b => !b.kind), ahead = hits.filter(b => !past(b)), before = hits.filter(past).reverse();
    found.replaceChildren(el('small', {}, hits.length ? `${hits.length} booking${hits.length > 1 ? 's' : ''}` : 'No booking matches in the last or next 6 months'), ...[...ahead, ...before].slice(0, 30).map(item)); found.hidden = false;
  }, 180);
}
finder.oninput = search; finder.onfocus = () => { if (query && found.childElementCount) found.hidden = false; };
$('#find').onkeydown = e => {
  const all = [...found.querySelectorAll('button')], at = all.indexOf(document.activeElement);
  if (e.key === 'Escape') { e.preventDefault(); finder.value = ''; search(); finder.blur(); }
  if (e.key === 'ArrowDown' && all.length) { e.preventDefault(); all[Math.min(at + 1, all.length - 1)].focus(); }
  if (e.key === 'ArrowUp' && all.length) { e.preventDefault(); at > 0 ? all[at - 1].focus() : finder.focus(); }
  if (e.key === 'Enter' && e.target === finder) all[0]?.click();
};
found.onclick = () => { found.hidden = true; };

// --- buttons, keys and starting up
$('#settings').onclick = () => openSettings(); $('#new').onclick = () => shop && newBooking(); $('#block').onclick = () => shop && blockTime();
$('#earlier').onclick = () => cal?.prev(); $('#later').onclick = () => cal?.next(); $('#today').onclick = () => cal?.today();
$('#menu').onclick = () => document.body.classList.toggle('rail-open'); $('#cancelled').onchange = e => { cancelled = e.target.checked; repaint(); };
document.addEventListener('mousedown', e => {
  if (!e.target.closest('#card, .fc-event, dialog, #note, #found, .item')) hideCard();
  if (!e.target.closest('#find')) found.hidden = true;
  if (!e.target.closest('#rail, #menu, dialog')) document.body.classList.remove('rail-open');
});
document.addEventListener('keydown', e => {
  if (document.querySelector('dialog') || e.metaKey || e.ctrlKey || e.altKey || !cal) return;
  if (e.key === 'Escape') return hideCard();
  if (e.target.closest('input, textarea')) return;
  const go = { '/': () => finder.focus(), n: () => newBooking(), b: () => blockTime(), t: () => cal.today(), d: () => cal.changeView('timeGridDay'), w: () => cal.changeView('timeGridWeek'), m: () => cal.changeView('dayGridMonth'), l: () => cal.changeView('listMonth') }[e.key.toLowerCase()];
  if (go) { e.preventDefault(); hideCard(); go(); }
});
// The calendar reads the clock once, when it is made: the business's clock comes first.
async function start() {
  let w; try { w = await call('/api/week'); } catch (e) { note(e.message, null, true); return setTimeout(start, 5000); }
  clockGap = utc(w.now) - Date.now();
  mini = flatpickr(el('input'), { ...chevrons, inline: true, appendTo: $('#mini'), monthSelectorType: 'static', locale: { firstDayOfWeek: 1 }, dateFormat: 'Y-m-d', defaultDate: w.today, now: new Date(w.now.slice(0, 16)), onChange: (_, d) => cal.gotoDate(d) });
  cal = calendar(); cal.render();
}
start();
// Bookings made in chat appear by themselves; never in the middle of a change here.
setInterval(() => { if (cal && !pending && !document.hidden && !document.querySelector('dialog, .fc-event-dragging, .fc-event-resizing, .fc-event-mirror')) refresh(); }, 15000);
