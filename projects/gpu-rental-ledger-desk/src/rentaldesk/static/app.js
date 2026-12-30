const $ = id => document.getElementById(id);
const el = (tag, text, cls) => { const n = document.createElement(tag); if (text !== undefined) n.textContent = text; if (cls) n.className = cls; return n; };
const usd = m => (m < 0 ? '-$' : '$') + (Math.abs(m) / 1e6).toFixed(Math.abs(m) % 10000 ? 4 : 2);
const clock = s => `${Math.floor(s / 3600)} h ${String(s % 3600 / 60).padStart(2, '0')} min`;

let actions = [], view = null, step = 0, busy = false;

const STEPS = [
  ['1 of 6: you get outbid', 'Your 4 GPU job runs on host amber at a $0.24 spot bid. A rival now bids $0.30 for the same GPUs.', 'Let the rival bid',
    () => [{type: 'rent', who: 'rival', host: 'amber', gpus: 4, kind: 'spot', bid: 300000}]],
  ['2 of 6: win the GPUs back', 'Your job is paused, not lost: a paused rental pays for storage only. Bid $0.31.', 'Raise my bid to $0.31',
    () => [{type: 'bid', instance: 'i1', bid: 310000}]],
  ['3 of 6: a host goes offline', 'Host amber loses its connection while an hour passes. Its usage reports wait on the host, so amber is not billed yet. Then you lower your bid, and the rival takes over.', 'Go offline for 1 hour',
    () => [{type: 'link', host: 'amber', up: false}, {type: 'tick', minutes: 60}, {type: 'bid', instance: 'i1', bid: 250000}]],
  ['4 of 6: late reports arrive', 'The hour is billed now, at your $0.31 bid of that time, not at the price of this moment.', 'Reconnect amber',
    () => [{type: 'link', host: 'amber', up: true}]],
  ['5 of 6: the same report twice', 'Networks retry. Each report has an id, so a repeat adds nothing.', 'Send the last report again',
    () => [{type: 'resend'}]],
  ['6 of 6: the credit runs out', 'Run 16 more hours. Your rentals stop when your credit is gone, the balance never goes below zero, and what could not be collected is shown.', 'Run 16 hours',
    () => Array(4).fill({type: 'tick', minutes: 240})],
];

async function send(more, fromTour) {
  if (busy) return;
  busy = true;
  const next = actions.concat(more);
  try {
    const res = await fetch('/api/replay', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({actions: next})});
    const data = await res.json();
    if (!res.ok) throw new Error(res.status === 422 && next.length > 150 ? 'This run is full: press Start over.' : String(data.detail));
    view = data;
    if (!data.error) { actions = next; if (fromTour) step++; }
    render(data.error);
  } catch (e) {
    render(e.message || 'The server did not answer. Try again.');
  } finally { busy = false; }
}

function list(id, items, empty) {
  $(id).replaceChildren(...(items.length ? items : [empty]).map(t => el('li', t)));
}

function render(error) {
  $('error').hidden = !error;
  $('error').textContent = error || '';
  if (!view) return;
  const done = step >= STEPS.length;
  const s = STEPS[step];
  $('tour-title').textContent = done ? 'Tour done' : s[0];
  $('tour-text').textContent = done ? 'Now try it yourself: change bids, stop rentals, move time, add credit.' : s[1];
  $('tour-do').hidden = done;
  if (!done) $('tour-do').textContent = s[2];

  const short = view.short.you || 0;
  $('stats').replaceChildren(...[['Time passed', clock(view.now)], ['Your credit', usd(view.balances['credit:you'] || 0)],
    ['Ledger sum', usd(view.ledger_sum)], ['Reports waiting', String(view.held)], ...(short ? [['Not collected from you', usd(short)]] : [])]
    .map(([k, v]) => { const d = el('div'); d.append(el('small', k), el('b', v)); return d; }));

  $('hosts').replaceChildren(...view.hosts.map(h => {
    const box = el('div', undefined, 'host');
    box.append(el('h3', `${h.name}: ${h.count} × ${h.gpu}${h.online ? '' : ' (offline)'}`),
      el('small', `${h.used} of ${h.count} in use · on demand ${usd(h.ask)} · a spot bid of ${usd(h.to_win)} or more gets in (per GPU hour)`));
    for (const i of view.instances.filter(i => i.host === h.name && i.state !== 'stopped')) {
      const row = el('div', undefined, 'rental');
      const what = el('div', `${i.id} · ${i.who} · ${i.gpus} GPU · ${i.kind === 'spot' ? 'spot bid' : 'on demand'} ${usd(i.rate)} `, 'what');
      what.append(el('span', i.state, 'tag ' + i.state), el('br'), el('small', `billed ${clock(i.billed)} of ${clock(i.exists)}`));
      row.append(what);
      if (i.who === 'you') {
        const act = (label, action) => { const b = el('button', label); b.onclick = () => send([action]); row.append(b); };
        if (i.kind === 'spot') {
          act(`Bid ${usd(i.rate + 50000)}`, {type: 'bid', instance: i.id, bid: i.rate + 50000});
          if (i.rate - 50000 >= h.floor) act(`Bid ${usd(i.rate - 50000)}`, {type: 'bid', instance: i.id, bid: i.rate - 50000});
        }
        act('Stop', {type: 'stop', instance: i.id});
      }
      box.append(row);
    }
    const bar = el('div', undefined, 'bar');
    const add = (label, action) => { const b = el('button', label); b.onclick = () => send([action]); bar.append(b); };
    add(`Rent 1 GPU spot at ${usd(h.to_win)}`, {type: 'rent', who: 'you', host: h.name, gpus: 1, kind: 'spot', bid: h.to_win});
    add(h.online ? 'Take offline' : 'Reconnect', {type: 'link', host: h.name, up: !h.online});
    box.append(bar);
    return box;
  }));

  list('reports', view.reports.map(r => `${r.instance}, ${clock(r.start)} to ${clock(r.end)}: ${r.result} → ${usd(r.charged)}`), 'No reports yet. Move time forward.');
  $('balances').replaceChildren(...Object.entries(view.balances).map(([a, v]) => { const tr = el('tr'); tr.append(el('td', a), el('td', usd(v))); return tr; }));
  list('entries', view.entries.map(e => `${clock(e.at)}, ${e.memo}: ` + Object.entries(e.entries).map(([a, v]) => `${a} ${usd(v)}`).join(', ')), 'No entries yet.');
  list('log', view.log, 'Nothing changed yet.');
}

$('tour-do').onclick = () => send(STEPS[step][3](), true);
$('reset').onclick = () => { if (busy) return; actions = []; step = 0; send([]); };
for (const b of document.querySelectorAll('[data-min]')) b.onclick = () => send([{type: 'tick', minutes: +b.dataset.min}]);
$('topup').onclick = () => send([{type: 'topup', who: 'you', amount: 5000000}]);
$('resend').onclick = () => send([{type: 'resend'}]);
$('overclaim').onclick = () => send([{type: 'overclaim', instance: 'i1'}]);
send([]);
