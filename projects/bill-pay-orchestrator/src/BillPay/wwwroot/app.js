const $ = id => document.getElementById(id);
const money = (n, c) => `${c} ${n.toLocaleString('en', { minimumFractionDigits: 2 })}`;
const labels = { Up: 'Up', Down: 'Down', LosesReplies: 'Loses replies' };
let state, selected;

function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children);
  return node;
}
const tag = value => el('span', { className: `tag ${value}` }, labels[value] ?? value);
const button = (text, onclick, className = '') => el('button', { type: 'button', textContent: text, onclick, className });
const row = (cells, kind = 'td') => el('tr', {}, ...cells.map(c => el(kind, {}, c ?? '')));
const table = (id, head, rows) => $(id).replaceChildren(row(head, 'th'), ...rows);

async function call(url, body) {
  const response = await fetch(url, { method: 'POST', headers: { 'content-type': 'application/json' }, body: body && JSON.stringify(body) });
  if (!response.ok) throw new Error((await response.json().catch(() => ({}))).error ?? `Request failed (${response.status})`);
  return response.headers.get('content-type')?.includes('json') ? response.json() : null;
}

async function act(work) {
  $('message').textContent = '';
  try { await work(); } catch (error) { $('message').textContent = error.message; }
  await load();
}

const pay = (billId, approved) => act(async () => {
  const result = await call('/api/pay', { billId, product: $('product').value, rail: $('rail').value, approved });
  selected = result.payment.id;
  if (result.duplicate) $('message').textContent = `${billId} already has payment ${result.payment.id}. Nothing was sent again.`;
});

function render() {
  const chosen = $('product').value;
  $('product').replaceChildren(...state.products.map(p => el('option', { value: p.id, textContent: `${p.name} (${p.markets.join(', ')})` })));
  if (state.products.some(p => p.id === chosen)) $('product').value = chosen;

  table('bills', ['Bill', 'Supplier', 'Amount', 'Status', ''], state.bills.map(b => {
    const payment = state.payments.find(p => p.billId === b.id);
    const actions = el('span', {}, button(payment ? 'Pay again' : 'Pay', () => pay(b.id, false)));
    if (payment?.status === 'Held') actions.append(' ', button('Approve', () => pay(b.id, true)));
    if (payment?.status === 'Unconfirmed') actions.append(' ', button('Check status', () => act(async () => {
      selected = payment.id;
      await call(`/api/payments/${payment.id}/check`);
    })));
    return row([`${b.id} ${b.reference}`, `${b.supplier} (${b.market})`, money(b.amount, b.currency),
      payment ? tag(payment.status) : 'Due ' + b.due, actions]);
  }));

  const p = state.payments.find(x => x.id === selected);
  $('detail').replaceChildren(...(p ? [
    el('p', {}, `${p.id}: ${money(p.amount, p.currency)} to ${p.supplier} `, tag(p.status)),
    el('ol', {}, ...p.steps.map(s => el('li', {}, el('strong', {}, `${s.stage}: ${s.outcome}. `), s.detail))),
    ...(p.signals.length ? [el('p', {}, el('strong', {}, `Risk signals (score ${p.riskScore})`)),
      el('ul', {}, ...p.signals.map(s => el('li', {}, `+${s.points} ${s.why}`)))] : []),
  ] : [el('p', { className: 'muted' }, 'Press Pay on a bill.')]));

  table('providers', ['Provider', 'Markets', 'Fee', 'Now', 'Set to'], state.providers.map(v => {
    const set = health => act(() => call(`/api/providers/${v.name}/${health}`));
    const now = el('span', {}, tag(v.health), v.circuitOpen ? ' circuit open' : '');
    return row([`${v.name} (${v.rails.join(', ')})`, v.markets.join(' '), v.fee.toFixed(2), now,
      el('span', {}, ...Object.keys(labels).filter(h => h !== v.health).map(h => button(labels[h], () => set(h), 'quiet')))]);
  }));

  const r = state.reconciliation;
  $('reconciliation').replaceChildren(
    el('span', { className: `tag ${r.matches ? 'good' : 'Failed'}` }, r.matches ? 'Books match providers' : 'Mismatch'),
    ` ${r.providerMovements} money movements at providers, ${r.paid} posted as paid, ${r.unconfirmed} waiting for a status check.`);
  table('balances', ['Account', 'Currency', 'Debit', 'Credit'],
    state.balances.map(b => row([b.account, b.currency, b.debit.toFixed(2), b.credit.toFixed(2)])));
}

async function load() {
  state = await (await fetch('/api/state')).json();
  render();
}

$('launch').onsubmit = event => {
  event.preventDefault();
  act(async () => {
    const product = await call('/api/products', {
      name: $('name').value,
      markets: [...document.querySelectorAll('[name=market]:checked')].map(c => c.value),
      reviewAt: Number($('reviewAt').value), blockAt: Number($('blockAt').value),
    });
    await load();
    $('product').value = product.id;
    $('message').textContent = `${product.name} is live and selected. Pay a bill with it.`;
  });
};

$('load').onclick = async () => {
  $('load').disabled = true;
  await act(async () => {
    const r = await call('/api/load');
    const rows = [['Payment requests', r.requests], ['Distinct payments', r.payments], ['Repeats absorbed', r.repeatsAbsorbed],
      ['Paid', r.paid], ['Lost replies settled by status check', r.confirmedByStatusCheck], ['Still unconfirmed', r.unconfirmed],
      ['Failed', r.failed], ['Paid twice', r.doublePayments], ['Ledger matches providers', r.matches ? 'yes' : 'NO'],
      ['Requests per second', r.perSecond.toLocaleString('en')], ['Latency p50 / p99 (ms)', `${r.p50Ms} / ${r.p99Ms}`]];
    table('report', ['Measure', 'Result'], rows.map(x => row(x)));
  });
  $('load').disabled = false;
};

$('reset').onclick = () => act(async () => { selected = undefined; $('report').replaceChildren(); await call('/api/reset'); });

load();
