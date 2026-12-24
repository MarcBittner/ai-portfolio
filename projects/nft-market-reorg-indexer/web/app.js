const $ = id => document.getElementById(id)
const bnb = wei => wei == null ? '-' : `${Number(BigInt(wei) / 10n ** 14n) / 10000} BNB`
const el = (tag, text, props = {}) => Object.assign(document.createElement(tag), { textContent: text ?? '', ...props })
const row = (...cells) => { const tr = el('tr'); for (const c of cells) { const td = el('td'); td.append(c); tr.append(td) } return tr }
const say = text => { $('message').textContent = text }

async function api(path, method = 'GET') {
  const res = await fetch(path, { method })
  const body = await res.json()
  if (!res.ok) throw new Error(body.error)
  return body
}

const MESSAGES = {
  reorg: r => `Chain reorganised: ${r.depth} blocks replaced, ${r.droppedTransactions} of your transactions left out of the new branch. Check the order status.`,
  mine: () => '10 blocks mined.',
  redeliver: r => `${r.delivered} events delivered a second time, ${r.ignored} ignored. Nothing was counted twice.`,
  pause: s => `Indexer paused. It is now ${s.lag} blocks behind.`,
  resume: s => `Indexer resumed and backfilled to block ${s.indexed}.`,
  pay: o => `Order ${o.id} paid on chain: ${o.confirmations} of 10 confirmations.`,
  ship: o => `Order ${o.id} shipped.`,
  buy: () => 'Bought. The listing is gone and ownership moved. Reorganise the chain now to undo it.',
  orders: () => 'New order created, awaiting payment.',
  reset: () => 'Demo reset.',
}

async function act(path) {
  try {
    const out = await api(path, 'POST')
    say(MESSAGES[path.split('/').pop()]?.(out) ?? 'Done.')
  } catch (e) { say(e.message) }
  await refresh()
}

const button = (label, path, primary) => el('button', label, { onclick: () => act(path), className: primary ? 'primary' : '' })

async function refresh() {
  const params = new URLSearchParams(['search', 'collection', 'sort', 'maxPrice'].map(id => [id, $(id).value]))
  const [s, orders, listings] = await Promise.all([api('/api/status'), api('/api/orders'), api(`/api/listings?${params}`)])
  $('stats').replaceChildren(...[
    ['chain head', s.head], ['indexed', s.indexed], ['blocks behind', s.lag],
    ['reorgs handled', s.reorgs], ['duplicates ignored', s.duplicatesIgnored],
  ].map(([label, value]) => { const d = el('div', null, { className: 'stat' }); d.append(el('b', value), el('span', label)); return d }))
  $('alert').hidden = !s.alert
  $('alert').textContent = s.alert ?? ''
  $('orders').replaceChildren(...orders.map(o => {
    const tag = el('span', o.status, { className: `tag ${o.status === 'ready to ship' || o.status === 'shipped' ? 'ok' : o.status === 'confirming' ? 'wait' : ''}` })
    const actions = el('span')
    if (o.status === 'awaiting payment') actions.append(button('Pay', `/api/orders/${o.id}/pay`, true))
    else if (o.status !== 'shipped') actions.append(button('Ship', `/api/orders/${o.id}/ship`))
    return row(`#${o.id} ${o.item}`, bnb(o.amountDue), tag, `${o.confirmations} of ${s.confirmationsNeeded}`, actions)
  }))
  $('notes').replaceChildren(...s.notes.map(n => el('li', `${n.at.slice(11, 19)} UTC  ${n.text}`)))
  $('meta').textContent = `${listings.items.length} active listings. Redis cache ${listings.cache}, answered in ${listings.ms} ms.`
  $('listings').replaceChildren(...listings.items.map(l => {
    const actions = el('span')
    actions.append(el('button', 'History', { onclick: () => history(l.token_id) }), ' ', button('Buy', `/api/listings/${l.listing_id}/buy`))
    return row(`${l.name} (#${l.token_id})`, l.collection, bnb(l.price), bnb(l.top_bid), actions)
  }))
}

async function history(id) {
  const n = await api(`/api/nfts/${id}`)
  const list = el('ul', null, { className: 'notes' })
  list.append(...n.history.map(h => el('li', `block ${h.block_number}: ${h.name}`)))
  $('detail').hidden = false
  $('detail').replaceChildren(el('h2', `${n.name}: chain history`), el('code', `owner ${n.owner}`), el('p', `metadata ${n.uri}`, { className: 'muted' }), list)
}

for (const b of document.querySelectorAll('[data-post]')) b.onclick = () => act(b.dataset.post)
$('audit').onclick = async () => {
  try {
    const r = await api('/api/audit')
    say(r.differences.length ? `${r.differences.length} records differ from the chain.` : `Checked ${r.checked} records against the chain's own logs: 0 differences.`)
  } catch (e) { say(e.message) }
}
for (const id of ['search', 'collection', 'sort', 'maxPrice']) $(id).oninput = () => refresh()
refresh()
setInterval(() => refresh().catch(() => {}), 3000)
