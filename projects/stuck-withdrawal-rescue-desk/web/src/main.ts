import './style.css';
import type { Answer, CheckResult, Desk, Rehearsal, Withdrawal } from './types';
import { MOVES, advise, count, esc, moveKey, readBytes, short } from './view';

const $ = <T extends HTMLElement = HTMLElement>(id: string) => document.getElementById(id) as T;
const TAG: Record<Answer, string> = { GO: 'Safe', UNSAFE: 'Could pay twice', NOT_NOW: 'Not now' };

let desk: Desk | null = null;
let note: { text: string; bad: boolean; rehearse?: string } | null = null;
let rehearsal: Rehearsal | null = null;
let busy = false;
let requestKey = crypto.randomUUID?.() ?? `${Date.now()}-${Math.random().toString(36).slice(2)}`;

class Refused extends Error {
  constructor(message: string, readonly code: string) { super(message); }
}

async function call<T>(path: string, method = 'GET', body?: object, headers: Record<string, string> = {}): Promise<T> {
  let answer: Response;
  try {
    answer = await fetch(path, {
      method, headers: { 'Content-Type': 'application/json', ...headers }, body: body && JSON.stringify(body),
      signal: AbortSignal.timeout(30_000),
    });
  } catch {
    throw new Refused('The desk did not answer. Check your connection and load the page again.', 'offline');
  }
  const data = await answer.json().catch(() => null);
  if (!answer.ok || !data) throw new Refused(data?.detail ?? 'The desk could not do that. Try again in a moment.', data?.code ?? 'fault');
  return data as T;
}

const selected = (): Withdrawal | undefined => {
  if (!desk) return undefined;
  const wanted = location.hash.slice(1);
  return desk.withdrawals.find((w) => w.id === wanted)
    ?? desk.withdrawals.find((w) => w.id === desk!.headline.blocker) ?? desk.withdrawals.at(-1);
};

/** The rehearsal plays one case: a first payment that is stuck because the base fee has passed its offer. */
const canRehearse = () => {
  const w = selected();
  const first = w?.signatures.find((s) => s.nonce === w.nonce);
  return w?.phase === 'OPEN' && !!first && parseFloat(first.maxFee) < Number(desk!.chain.baseFeeGwei);
};

function open(id: string) {
  if (location.hash.slice(1) !== id) history.pushState(null, '', `#${id}`);
}

/** Runs one change, shows its result, and reloads the desk when somebody else was faster. */
async function change(work: () => Promise<Desk | void>, done?: string) {
  if (busy) return;
  busy = true;
  note = null;
  rehearsal = null;
  $('create-note').textContent = '';
  document.body.classList.add('busy');
  try {
    desk = (await work()) ?? desk;
    if (done) note = { text: done, bad: false };
  } catch (e) {
    const r = e as Refused;
    note = { text: r.message, bad: true, rehearse: r.code === 'unsafe' && canRehearse() ? selected()?.id : undefined };
    if (r.code === 'stale') desk = await call<Desk>('/api/desk').catch(() => desk);
  }
  busy = false;
  document.body.classList.remove('busy');
  draw();
  document.querySelector('#case .note-box')?.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
}

const act = (path: string, body: object = {}, done?: string) =>
  change(() => call<Desk>(path, 'POST', { ...body, version: desk!.version }), done);

function draw() {
  if (!desk) {
    $('alarm').className = 'bad';
    $('alarm').innerHTML = `<h2>The desk did not load</h2><p>${esc(note?.text ?? '')}</p><button data-reset>Reset sample data</button>`;
    return;
  }
  drawAlarm(desk);
  drawQueue(desk);
  drawCase(desk);
  drawBooks(desk);
  drawChain(desk);
  drawEvents(desk);
}

function drawAlarm(d: Desk) {
  const a = advise(d);
  $('alarm').className = a.tone;
  $('alarm').innerHTML = `<h2>${esc(a.title)}</h2><p>${esc(a.text)}</p>
    <div class="row">${a.tempting ? `<button class="quiet" data-move="send-again" data-for="${a.tempting}">Send again</button>` : ''}
    ${a.action ? `<button data-next><small>Next safe step</small> ${esc(a.action.label)}</button>` : ''}</div>`;
}

function drawQueue(d: Desk) {
  const now = selected()?.id;
  const problems = new Set(d.headline.steps.map((s) => s.withdrawal));
  $('queue').innerHTML = d.withdrawals.slice().sort((a, b) => a.nonce - b.nonce).map((w) => {
    const tone = problems.has(w.id) ? 'bad' : w.phase === 'PAID' ? 'good' : w.phase === 'OPEN' || w.phase === 'CONFIRMING' ? 'wait' : 'off';
    return `<button class="slot ${tone}" data-open="${w.id}" aria-pressed="${w.id === now}">
      <span class="nonce">nonce ${w.nonce}</span><b>${esc(w.id)}</b><span>${esc(w.amount)}</span><i>${esc(w.state)}</i></button>`;
  }).join('');
}

function drawCase(d: Desk) {
  const w = selected();
  if (!w) return;
  const moves = w.moves.map((m) => `<li><button data-move="${m.move}" class="${m.answer === 'GO' ? '' : 'quiet'}">${MOVES[m.move]}</button>
    <div><span class="tag ${m.answer}">${TAG[m.answer]}${m.fee ? `, at ${esc(m.fee)}` : ''}</span> ${esc(m.reason)}</div></li>`).join('');
  const rows = w.signatures.map((s) => {
    const read = readBytes(s, w, d.wallet.address);
    return `<tr><td data-th="Nonce">${s.nonce}</td><td data-th="Kind">${s.kind === 'PAY' ? 'Payment' : 'Cancel'}</td><td data-th="Transaction hash" title="${esc(s.hash)}"><code>${short(s.hash)}</code></td>
      <td data-th="Max fee">${esc(s.maxFee)}</td><td data-th="Sending">${esc(s.sent)}</td><td data-th="Our node says">${esc(s.seen)}</td><td data-th="Read in your browser" class="${read.ok ? 'yes' : 'no'}">${read.ok ? '✓' : '✗'} ${esc(read.text)}</td></tr>`;
  }).join('');
  const trace = w.trace.map((t) => `<tr class="${t.failed ? 'no' : ''}"><td>${esc(t.at.slice(11, 23))}</td><td>${esc(t.name)}${t.failed ? ' (failed)' : ''}</td>
    <td>${t.ms} ms</td><td>${Object.entries(t.facts).map(([k, v]) => `${esc(k)} ${esc(v.startsWith('0x') ? short(v) : v)}`).join(', ')}</td></tr>`).join('');
  const kept = $('case').querySelector('details')?.open;
  $('case').innerHTML = `<h2>${esc(w.id)}: ${esc(w.amount)}</h2>
    <p class="hint">To <code title="${esc(w.payee)}">${short(w.payee)}</code>, nonce ${w.nonce}, requested ${w.minutes < 1 ? 'just now' : `${count(w.minutes, 'minute')} ago`}. ${esc(w.state)}.</p>
    ${noteBox()}
    <h3>What you can do</h3><ul class="moves">${moves}</ul>
    <h3>Every signature made for it</h3>
    <p class="hint">Each of these can be mined until its nonce is used. The last column is your browser reading the signed bytes itself.</p>
    <div class="scroll"><table class="stack"><thead><tr><th>Nonce</th><th>Kind</th><th>Transaction hash</th><th>Max fee</th><th>Sending</th><th>Our node says</th><th>Read in your browser</th></tr></thead><tbody>${rows}</tbody></table></div>
    <details ${kept ? 'open' : ''}><summary>Trace ${esc(w.traceId.slice(0, 8))}, ${count(w.trace.length, 'step')}</summary>
    <div class="scroll"><table><thead><tr><th>Time (UTC)</th><th>Step</th><th>Took</th><th>Facts</th></tr></thead><tbody>${trace}</tbody></table></div></details>`;
}

function noteBox() {
  if (rehearsal) {
    return `<div class="note-box bad" role="status"><b>What a second payment does</b><ol>${rehearsal.steps.map((s) => `<li>${esc(s)}</li>`).join('')}</ol>
      <p class="verdict">Payments received: ${rehearsal.payments}. Owed ${esc(rehearsal.owed)}, paid out ${esc(rehearsal.paidOut)}.</p>
      <p>This ran on the node with a throwaway wallet and was then taken back. Your queue is unchanged.</p></div>`;
  }
  if (!note) return '';
  return `<div class="note-box ${note.bad ? 'bad' : 'good'}" role="status"><b>${note.bad ? 'Refused' : 'Done'}</b> ${esc(note.text)}
    ${note.rehearse ? '<button data-rehearse class="quiet">Show what would happen</button>' : ''}</div>`;
}

function drawBooks(d: Desk) {
  const b = d.books;
  const waiting = b.onChain - b.ledger;
  $('books').innerHTML = `<h2>Is everyone paid once?</h2>
    <dl><div><dt>Payments on chain</dt><dd>${b.onChain}</dd></div><div><dt>Booked in the ledger</dt><dd>${b.ledger}</dd></div>
    <div class="${b.paidTwice.length ? 'no' : ''}"><dt>Paid twice</dt><dd>${b.paidTwice.length}</dd></div></dl>
    <p class="hint">${b.bookedNotOnChain.length ? `Booked but not on chain: ${esc(b.bookedNotOnChain.join(', '))}.`
      : waiting > 0 ? `${count(waiting, 'payment is', 'payments are')} in a block but not final, so not booked yet.`
        : `Both agree: ${esc(b.ledgerAmount)}.`} The first number is read from the token contract's own log.</p>`;
}

function drawChain(d: Desk) {
  const c = d.chain;
  $('chain').innerHTML = `<h2>The chain</h2>
    <p class="hint">Block ${c.block}. It expects nonce ${c.nextNonce} next. The hot wallet <code>${short(d.wallet.address)}</code> holds ${esc(d.wallet.dusd)} and ${esc(d.wallet.eth)} ETH for fees.</p>
    <div class="row"><button data-mine="1">Mine 1 block</button><button data-mine="${c.confirmations}">Mine until final</button>
    <button data-reorg class="quiet">Replace last block</button></div>
    <form id="settings-form">
      <label>Base fee, gwei <input name="baseFeeGwei" inputmode="decimal" value="${esc(c.baseFeeGwei)}"></label>
      <label>Fee ceiling, gwei <input name="ceilingGwei" inputmode="decimal" value="${esc(c.ceilingGwei)}"></label>
      <label>Blocks until final <input name="confirmations" inputmode="numeric" value="${c.confirmations}"></label>
      <button class="quiet">Apply</button>
    </form>`;
}

function drawEvents(d: Desk) {
  $('events').innerHTML = `<h2>Events</h2><p class="hint">Written in the same database transaction as the change they report, then published to ${esc(d.bus)}. The ledger books a withdrawal on its first "paid" event.</p>
    <div class="scroll tall"><table><thead><tr><th>Time (UTC)</th><th>Withdrawal</th><th>Event</th><th>Detail</th></tr></thead><tbody>
    ${d.events.map((e) => `<tr><td>${esc(e.at)}</td><td>${esc(e.withdrawal)}</td><td>${esc(e.type)}${e.published ? '' : ' (waiting)'}</td><td>${esc(e.detail)}</td></tr>`).join('')}
    </tbody></table></div>`;
}

const fields = (form: HTMLFormElement) => Object.fromEntries(new FormData(form)) as Record<string, string>;
const numeric = (s: string) => (s.trim() === '' ? null : Number.isFinite(Number(s)) ? Number(s) : s);

const DONE: Record<string, string> = {
  'speed-up': 'A second signature on the same nonce is out. Only one of the two can be mined. Mine a block to see which.',
  cancel: 'The cancel is out on the same nonce. Send again opens when the cancel is final.',
  rebroadcast: 'The same bytes went out again. No new signature was made. Mine a block.',
  'send-again': 'The old nonce is used up for good, so a new payment is out on a new nonce.',
};

document.addEventListener('click', (event) => {
  const b = (event.target as HTMLElement).closest('button');
  if (!b || busy) return;
  const w = selected();
  if (b.id === 'reset' || 'reset' in b.dataset) {
    if (location.hash) history.pushState(null, '', location.pathname);
    void change(() => call<Desk>('/api/reset', 'POST', {}), 'The sample data is back.');
  } else if (b.dataset.open) {
    open(b.dataset.open);
    note = null;
    rehearsal = null;
    draw();
    if (matchMedia('(max-width: 800px)').matches) $('case').scrollIntoView({ behavior: 'smooth' });
  } else if ('next' in b.dataset && desk) {
    const a = advise(desk).action!;
    if (a.open) open(a.open);
    const key = a.path.split('/').at(-1)!;
    void act(a.path, a.body, DONE[key]);
  } else if (b.dataset.move && w) {
    const id = b.dataset.for ?? w.id;
    open(id);
    void act(`/api/withdrawals/${id}/${b.dataset.move}`, {}, DONE[b.dataset.move]);
  } else if (b.dataset.mine) {
    void act('/api/chain/blocks', { blocks: Number(b.dataset.mine) });
  } else if ('reorg' in b.dataset) {
    void act('/api/chain/reorg', {}, 'The newest block was replaced by an empty one. A payment that was in it is out of the chain again.');
  } else if ('rehearse' in b.dataset && w) {
    void change(async () => { rehearsal = await call<Rehearsal>(`/api/withdrawals/${w.id}/rehearsal`, 'POST', {}); });
  }
});

document.addEventListener('submit', (event) => {
  event.preventDefault();
  if (busy) return;
  const form = event.target as HTMLFormElement;
  const f = fields(form);
  if (form.id === 'settings-form') {
    void change(() => call<Desk>('/api/settings', 'PUT', {
      baseFeeGwei: numeric(f.baseFeeGwei), ceilingGwei: numeric(f.ceilingGwei), confirmations: numeric(f.confirmations), version: desk!.version,
    }), 'The numbers changed, and every verdict was worked out again.');
  } else if (form.id === 'create-form') {
    const out = $('create-note');
    void change(async () => {
      try {
        const next = await call<Desk>('/api/withdrawals', 'POST', f, { 'Idempotency-Key': requestKey });
        requestKey = crypto.randomUUID?.() ?? `${Date.now()}-${Math.random().toString(36).slice(2)}`;
        open(next.created!);
        out.className = 'note';
        out.textContent = `${next.created} is signed and open above.`;
        return next;
      } catch (e) {
        out.className = 'note no';
        out.textContent = (e as Error).message;
      }
    });
  } else if (form.id === 'check-form') {
    void checkQueue(f);
  }
});

async function checkQueue(f: Record<string, string>) {
  const out = $('check-result');
  try {
    const r = await call<CheckResult>('/api/check', 'POST', {
      text: f.text, nextNonce: numeric(f.nextNonce), baseFeeGwei: numeric(f.baseFeeGwei), ceilingGwei: numeric(f.ceilingGwei), confirmations: numeric(f.confirmations),
    });
    out.innerHTML = `<h3>${esc(r.headline)}</h3>${r.warnings.map((w) => `<p class="note-box bad">${esc(w)}</p>`).join('')}
      <div class="scroll"><table class="stack"><thead><tr><th>Nonce</th><th>Withdrawal</th><th>State</th>${r.rows[0].moves.map((m) => `<th>${MOVES[moveKey(m.move)]}</th>`).join('')}</tr></thead>
      <tbody>${r.rows.map((row) => `<tr><td data-th="Nonce">${row.nonce}</td><td data-th="Withdrawal">${esc(row.withdrawal)}</td><td data-th="State">${esc(row.state)}</td>
      ${row.moves.map((m) => `<td data-th="${MOVES[moveKey(m.move)]}"><span class="tag ${m.answer}">${TAG[m.answer]}${m.fees ? `, at ${m.fees.max / 1e9} gwei` : ''}</span><br><small>${esc(m.reason)}</small></td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
  } catch (e) {
    out.innerHTML = `<p class="note-box bad">${esc((e as Error).message)}</p>`;
  }
}

const load = () => change(() => call<Desk>('/api/desk'));
addEventListener('popstate', () => { note = null; rehearsal = null; draw(); });
void load();
