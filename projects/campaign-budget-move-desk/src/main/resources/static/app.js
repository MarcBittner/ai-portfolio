'use strict';

const $ = (q, el = document) => el.querySelector(q);
let room = null;
try { room = localStorage.getItem('room'); } catch { /* storage is blocked: the day lasts until the page is closed */ }
if (!room) {
  room = Array.from(crypto.getRandomValues(new Uint8Array(16)), b => b.toString(16).padStart(2, '0')).join('');
  try { localStorage.setItem('room', room); } catch { /* as above */ }
}

let desk = null;
let plan = null;
let another = false;
let busy = false;
let draft = { amount: '1500', from: 1, to: 0, fault: 'NEVER_ARRIVES' };

const FAULTS = {
  NEVER_ARRIVES: 'The request gets lost',
  ANSWER_LOST: 'It is done, but the answer gets lost',
  ARRIVES_LATE: 'The request arrives 10 minutes late',
  NONE: 'Nothing goes wrong',
};

function el(tag, attrs = {}, ...children) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === 'onclick' || k === 'onsubmit' || k === 'oninput') e[k] = v;
    else if (v === true) e.setAttribute(k, '');
    else if (v !== false && v != null) e.setAttribute(k, v);
  }
  e.append(...children.flat().filter(c => c != null && c !== false));
  return e;
}

const number = new Intl.NumberFormat('en-US', { minimumFractionDigits: 0, maximumFractionDigits: 2 });
const exact = new Intl.NumberFormat('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const zl = v => (v % 100 ? exact : number).format(v / 100) + ' zł';

async function call(path, body, method = 'POST') {
  let r;
  try {
    r = await fetch(path, {
      method,
      headers: { 'Content-Type': 'application/json', 'X-Room': room, 'X-Day': desk ? desk.dayId : '' },
      body: method === 'GET' ? undefined : JSON.stringify(body ?? {}),
      signal: AbortSignal.timeout(30000),
    });
  } catch {
    throw Object.assign(new Error('The server did not answer, so this may or may not have been done. Check your connection and load the page again to see where the day stands.'), { lost: true });
  }
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw Object.assign(new Error(data.error || `The server refused this (${r.status}).`), { status: r.status });
  return data;
}

function notice(text) {
  $('#notice').replaceChildren(...(text ? [el('div', {}, text)] : []));
  if (text) $('#notice').scrollIntoView({ block: 'nearest' });
}

/** One change at a time. After a refusal the page shows the day as the server holds it. */
async function act(work, show = notice) {
  if (busy) return;
  busy = true;
  document.querySelectorAll('button').forEach(b => b.setAttribute('aria-disabled', 'true'));
  notice('');
  try {
    await work();
  } catch (e) {
    show(e.message);
    if (e.status === 409) {
      try {
        desk = await call('/api/desk', null, 'GET');
        plan = null;
        draw();
      } catch { /* the message above already says what is wrong */ }
    }
  } finally {
    busy = false;
    document.querySelectorAll('button').forEach(b => b.removeAttribute('aria-disabled'));
  }
}

const change = (path, body) => act(async () => {
  desk = await call(path, body);
  plan = null;
  another = false;
  draw();
  $('#step-title').focus({ preventScroll: true });
  $('#step').scrollIntoView({ block: 'nearest' });
});

const button = (label, onclick, plain) => el('button', { type: 'button', class: plain ? 'plain' : null, onclick }, label);
const title = text => el('h2', { id: 'step-title', tabindex: '-1' }, text);
const pass = () => button('Let 5 minutes pass', () => change('/api/time', { until: 'MINUTES', minutes: 5 }), true);
const toEnd = plain => button('Run to the end of the day', () => change('/api/time', { until: 'END' }), plain);
const reset = plain => button('Start the sample again', () => startAgain(), plain);

function startAgain() {
  draft = { amount: '1500', from: 1, to: 0, fault: 'NEVER_ARRIVES' };
  return act(async () => {
    desk = await call('/api/reset');
    plan = null;
    another = false;
    fillForms();
    draw();
    scrollTo(0, 0);
    $('#step-title').focus({ preventScroll: true });
  });
}

function drawStep() {
  const box = $('#step');
  const m = desk.move;
  const from = m && desk.channels[m.from];
  const to = m && desk.channels[m.to];
  const show = (tone, ...content) => {
    box.className = 'panel step ' + tone;
    box.replaceChildren(...content.flat().filter(Boolean));
  };
  if (desk.over) return drawEnd(show);
  if (!m || (m.step === 'DONE' && another)) return drawForm(show);
  if (m.step === 'UNKNOWN') {
    show('warn', title(`It is ${desk.clock}. ${from.name} did not answer.`),
      el('p', {}, `Its cap is now ${zl(from.cap)} or ${zl(m.lowerTo)}, and nobody here can tell which. So the desk counts the larger one. ${raisedSoFar(m, to)}`),
      el('div', { class: 'row' }, button(`Ask ${from.name} again`, () => change('/api/moves/ask-again')), pass()));
  } else if (m.step === 'RAISE_UNKNOWN') {
    show('warn', title(`It is ${desk.clock}. ${to.name} did not answer.`),
      el('p', {}, 'Its cap may be the old one or the new one. The larger one counts.'),
      el('div', { class: 'row' }, button(`Ask ${to.name} again`, () => change('/api/moves/ask-again')), pass()));
  } else if (m.step === 'WAITING_FOR_REPORT') {
    show('warn', title(`It is ${desk.clock}. ${from.name} said yes, but its report is not in yet.`),
      el('p', {}, `Its reports run ${from.reportLag} minutes behind and reach ${from.reportedThrough}. What it spent under the old cap up to ${from.waitsFor} is still unknown, so that money stays put. ${raisedSoFar(m, to)}`),
      el('div', { class: 'row' }, button('Run until the report is in', () => change('/api/time', { until: 'MOVED' })), pass()));
  } else {
    const less = m.amount - m.raised;
    show('good', title(`It is ${desk.clock}. The move is complete.`),
      el('p', {}, `${from.name} has a cap of ${zl(from.cap)} and ${to.name} one of ${zl(to.cap)}. ${less > 0 ? `${zl(less)} was not handed on, because it may already be spent or has to cover an overrun. ` : ''}At worst the channels bill ${zl(desk.worstCase)} of ${zl(desk.budget)}.`),
      el('div', { class: 'row' }, toEnd(), button('Plan another move', () => { another = true; draw(); $('#step-title').focus(); }, true)));
  }
}

const raisedSoFar = (m, to) => m.raised > 0
  ? `${to.name} was raised by ${zl(m.raised)} so far, from money no channel could spend.`
  : `${to.name} has not been raised yet.`;

function drawForm(show) {
  const options = selected => desk.channels.map((c, i) => el('option', { value: i, selected: i === selected }, c.name));
  if (draft.from >= desk.channels.length || draft.to >= desk.channels.length) Object.assign(draft, { from: 1, to: 0 });
  const form = el('form', {
    oninput: () => {
      const f = new FormData(form);
      draft = { amount: f.get('amount'), from: +f.get('from'), to: +f.get('to'), fault: f.get('fault') };
      if (plan) { plan = null; $('#plan').replaceChildren(); drawChart(); }
    },
    onsubmit: e => {
      e.preventDefault();
      act(async () => {
        plan = await call('/api/moves/plan', draft);
        draw();
        $('#start').focus({ preventScroll: true });
        $('#plan').scrollIntoView({ block: 'nearest' });
      });
    },
  },
  el('div', { class: 'fields' },
    el('label', {}, 'Move, zł', el('input', { name: 'amount', inputmode: 'decimal', value: draft.amount, required: true })),
    el('label', {}, 'From', el('select', { name: 'from' }, options(draft.from))),
    el('label', {}, 'To', el('select', { name: 'to' }, options(draft.to))),
    el('label', { class: 'wide' }, 'Fault to simulate in the first request', el('select', { name: 'fault' }, Object.entries(FAULTS).map(([k, v]) => el('option', { value: k, selected: k === draft.fault }, v))))),
  el('div', { class: 'row' }, el('button', { class: plan ? 'plain' : null }, 'Plan the move'), !plan && toEnd(true)));
  show('', title(`It is ${desk.clock}. Move money between two channels.`), form, el('div', { id: 'plan' }, plan && planText()));
}

function planText() {
  const from = desk.channels[draft.from];
  const to = desk.channels[draft.to];
  const total = plan.worstAtOnce.reduce((a, b) => a + b, 0);
  const over = total - desk.budget;
  const now = plan.raiseNow > 0
    ? `Raise ${to.name} by ${zl(plan.raiseNow)} at once, because no channel can spend that money. `
    : '';
  const later = plan.raiseLater > 0
    ? `Raise it by up to ${zl(plan.raiseLater)} more when the reports of ${from.name} reach the change, at ${plan.knownAt} if it answers now.`
    : 'No more can follow.';
  return [
    el('p', {}, el('b', {}, 'The plan: '), `lower ${from.name} from ${zl(plan.lowerFrom)} to ${zl(plan.lowerTo)}. ${now}${later}`),
    el('p', {}, el('b', {}, 'The shortcut: '), 'send both changes at once and trust them. ',
      over > 0 ? `If the first one is lost, the channels can bill ${zl(total)}, ${zl(over)} over the budget.` : 'Here even a lost request stays within the budget.'),
    el('div', { class: 'row' }, el('button', { type: 'button', id: 'start', onclick: () => change('/api/moves', draft) }, 'Start the move')),
  ];
}

function drawEnd(show) {
  const e = desk.end;
  const excess = e.billed - desk.budget;
  const over = e.shortcutTotal == null ? 0 : e.shortcutTotal - desk.budget;
  const apart = desk.channels.map((c, i) => ({ c, by: e.bills[i].ledger - e.bills[i].billed })).filter(x => x.by);
  show(excess > 0 ? 'warn' : 'good', title(`The day is over. The channels billed ${zl(e.billed)} of ${zl(desk.budget)}.`),
    e.shortcutTotal != null && el('p', {}, over > 0
      ? `Sending both changes at once would have billed ${zl(e.shortcutTotal)}. That is ${zl(over)} nobody had approved.`
      : `Sending both changes at once would have billed ${zl(e.shortcutTotal)}, so on this day the shortcut would have gone well.`),
    el('p', {}, apart.length
      ? 'The booked spend and the bill differ: ' + apart.map(x => `${x.c.name} by ${zl(Math.abs(x.by))} ${x.by > 0 ? 'more booked than billed' : 'less booked than billed'}`).join(', ') + '. Look at the reports that were pasted in.'
      : 'The spend booked from the reports equals the bill of each channel.'),
    el('div', { class: 'row' }, reset()));
}

function drawChart() {
  const names = desk.channels.map(c => c.name);
  const rows = [];
  if (desk.over) {
    rows.push(['Billed', desk.end.bills.map(b => b.billed)]);
    if (desk.end.shortcutTotal != null) rows.push(['Billed if both changes had been sent at once', desk.end.bills.map(b => b.shortcut)]);
  } else {
    rows.push([plan ? 'With this desk' : 'Now', desk.channels.map(c => c.worstCase)]);
    if (plan) rows.push(['With both changes sent at once and the first one lost', plan.worstAtOnce]);
  }
  $('#chart-title').textContent = desk.over ? 'What was billed today' : 'The most that can be billed today';
  const sums = rows.map(r => r[1].reduce((a, b) => a + b, 0));
  const scale = Math.max(desk.budget, ...sums);
  const share = v => (100 * v / scale) + '%';
  const mark = el('span', {}, `Budget ${zl(desk.budget)}`);
  mark.style.right = `calc(100% - ${share(desk.budget)})`;
  $('#chart').replaceChildren(
    el('ul', { class: 'legend' }, names.map((n, i) => el('li', {}, el('span', { class: 'swatch c' + i }), n))),
    ...rows.map(([label, values], r) => {
      const over = sums[r] - desk.budget;
      const line = el('em');
      line.style.left = `calc(${share(desk.budget)} - 2px)`;
      return el('div', { class: 'barline' },
        el('div', { class: 'barhead' }, el('span', {}, label), el('b', { class: over > 0 ? 'bad' : null }, zl(sums[r]) + (over > 0 ? `, ${zl(over)} over` : ''))),
        el('div', { class: 'track', role: 'img', 'aria-label': `${label}: ${names.map((n, i) => `${n} ${zl(values[i])}`).join(', ')}` },
          values.map((v, i) => {
            const s = el('i', { class: 'c' + i, 'data-tip': `${names[i]}: ${zl(v)}` });
            s.style.width = share(v);
            return s;
          }), line));
    }),
    el('div', { class: 'scale' }, mark));
}

function why(c) {
  const parts = c.caps.map(k => {
    if (!k.until) return k.confirmed ? null : `A cap of ${zl(k.cap)} was asked for at ${k.since}, without an answer.`;
    return c.waitsFor && k.cap > c.cap ? `The old cap of ${zl(k.cap)} counts until the reports reach ${k.until}.` : null;
  }).filter(Boolean);
  if (c.worstCase > Math.max(...c.caps.map(k => k.worstCase))) parts.push('More spend was reported than its cap allows.');
  if (c.overrunPercent) parts.push(`May bill ${c.overrunPercent}% over its cap.`);
  return [...new Set(parts)].join(' ') || 'Its cap is confirmed.';
}

function drawChannels() {
  const over = desk.over;
  const head = ['Channel', 'Cap', 'Reported spend', over ? 'Billed' : 'Most it can bill', over ? 'Booked against billed' : 'Why'];
  const sum = f => zl(desk.channels.reduce((a, c, i) => a + f(c, i), 0));
  const last = (c, i) => over ? desk.end.bills[i].billed : c.worstCase;
  $('#channels').replaceChildren(el('table', {},
    el('thead', {}, el('tr', {}, head.map((h, i) => el('th', { scope: 'col', class: i && i < 4 ? 'num' : null }, h)))),
    el('tbody', {}, desk.channels.map((c, i) => {
      const by = over ? desk.end.bills[i].ledger - desk.end.bills[i].billed : 0;
      return el('tr', { class: !over && (c.unanswered || c.waitsFor) ? 'waiting' : null },
        el('th', { scope: 'row' }, el('span', { class: 'swatch c' + i }), c.name),
        el('td', { class: 'num', 'data-label': head[1] }, zl(c.cap)),
        el('td', { class: 'num', 'data-label': head[2] }, el('span', {}, zl(c.reported), el('br'), el('span', { class: 'soft' }, `until ${c.reportedThrough}`))),
        el('td', { class: 'num', 'data-label': head[3] }, zl(last(c, i))),
        el('td', { class: 'why' }, over ? (by ? `${zl(Math.abs(by))} ${by > 0 ? 'too much' : 'too little'} booked` : 'Equal') : why(c)));
    })),
    el('tfoot', {}, el('tr', {}, el('th', { scope: 'row' }, 'Together'), el('td', { class: 'none' }), el('td', { class: 'num', 'data-label': head[2] }, sum(c => c.reported)), el('td', { class: 'num', 'data-label': head[3] }, sum(last)), el('td', { class: 'why' }, `Budget ${zl(desk.budget)}`)))));
}

function draw() {
  drawStep();
  drawChart();
  drawChannels();
  $('#log').replaceChildren(...(desk.log.length ? desk.log.map(l => el('li', { class: 'tone-' + l.tone }, el('time', {}, l.clock), el('span', {}, l.text)))
    : [el('li', {}, el('time', {}, desk.clock), el('span', {}, 'No change yet. The channels are spending.'))]));
  const pick = $('#paste select');
  const chosen = pick.value || '1';
  pick.replaceChildren(...desk.channels.map((c, i) => el('option', { value: i, selected: String(i) === chosen }, c.name)));
}

const SAMPLE = [['Marketplace', 4000, 240, 5, 0], ['Search', 3500, 138, 20, 10], ['Social', 1300, 54, 30, 0], ['Video', 600, 27, 60, 0]];

const HEADS = ['Channel', 'Daily cap, zł', 'Spend per hour, zł', 'Reports are late by, min', 'May overrun its cap by, %'];

function fillForms() {
  $('#setup [name=budget]').value = '10000';
  const labels = ['Channel', 'Daily cap', 'Spend per hour', 'Report delay', 'Overrun'];
  $('#setup tbody').replaceChildren(...SAMPLE.map((row, r) => el('tr', {}, row.map((v, i) => el('td', { 'data-label': HEADS[i] }, el('input', {
    'aria-label': `${labels[i]}, row ${r + 1}`, value: v, inputmode: i === 0 ? null : i < 3 ? 'decimal' : 'numeric', maxlength: i === 0 ? 30 : 14,
  }))))));
}

function onForm(id, work) {
  const box = $(id);
  const answer = (...content) => $('.answer', box).replaceChildren(...content);
  $('form', box).onsubmit = e => {
    e.preventDefault();
    answer();
    act(() => work(new FormData(e.target), answer), text => answer(el('p', { class: 'bad' }, text)));
  };
}

onForm('#paste', async (f, answer) => {
  const { result, view } = await call('/api/reports', { channel: +f.get('channel'), text: f.get('text') });
  desk = view;
  plan = null;
  draw();
  answer(el('p', {}, `${result.added} new, ${result.duplicates} already booked, ${result.refused} refused.${result.refused > result.problems.length ? ` The first ${result.problems.length} are listed.` : ''}`), el('ul', {}, result.problems.map(p => el('li', {}, p))));
});

onForm('#setup', async (f) => {
  const whole = t => /^\d{1,4}$/.test(t.trim()) ? +t : null;
  const channels = [...document.querySelectorAll('#setup tbody tr')].map(tr => [...tr.querySelectorAll('input')].map(i => i.value)).filter(v => v[0].trim())
    .map(v => ({ name: v[0], cap: v[1], perHour: v[2], reportLag: whole(v[3]), overrunPercent: whole(v[4]) }));
  desk = await call('/api/setup', { budget: f.get('budget'), channels });
  plan = null;
  another = false;
  draft = { ...draft, from: 1, to: 0 };
  draw();
  $('#step').scrollIntoView({ block: 'start' });
  $('#step-title').focus({ preventScroll: true });
});

onForm('#burst', async (f, answer) => {
  answer(el('p', {}, 'Running...'));
  const o = await call('/api/burst', { events: Number(f.get('events')) });
  const n = v => v.toLocaleString('en-US');
  answer(el('p', {}, `${n(o.deliveries)} deliveries from ${o.threads} threads in ${n(o.millis)} ms. ${n(o.booked)} booked, ${n(o.duplicates)} were repeats.`),
    el('p', { class: o.total === o.expected ? 'good' : 'bad' }, `Booked ${zl(o.total)}. Expected ${zl(o.expected)}. ${o.total === o.expected ? 'Exact.' : 'These differ.'}`));
});

$('#reset').onclick = startAgain;

const tip = el('div', { id: 'tip', hidden: true });
document.body.append(tip);
$('#chart').addEventListener('pointermove', e => {
  const text = e.target.dataset?.tip;
  tip.hidden = !text;
  if (!text) return;
  tip.textContent = text;
  tip.style.left = Math.max(4, Math.min(e.pageX + 12, document.documentElement.clientWidth - tip.offsetWidth - 4)) + 'px';
  tip.style.top = (e.pageY + 16) + 'px';
});
$('#chart').addEventListener('pointerleave', () => { tip.hidden = true; });

act(async () => {
  desk = await call('/api/desk', null, 'GET');
  fillForms();
  draw();
});
