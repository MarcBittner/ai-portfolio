'use strict';
const $ = id => document.getElementById(id);
const el = (tag, props = {}, ...kids) => {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) k in e ? e[k] = v : e.setAttribute(k, v);
  e.append(...kids.flat().filter(k => k !== null && k !== undefined && k !== ''));
  return e;
};
const usd = c => (c < 0 ? '-$' : '$') + (Math.abs(c) / 100).toLocaleString('en-US', { minimumFractionDigits: 2 });
const day = s => s ? new Date(s + 'T00:00Z').toLocaleDateString('en-US', { timeZone: 'UTC', month: 'short', day: 'numeric' }) : '–';
const many = (n, one, more = one + 's') => `${n} ${n === 1 ? one : more}`;
const TEXTS = ['current', 'proposed', 'book'], RULES = ['pay_days', 'notice_days', 'jump'];

const STALE = 'You edited the plans, the policies or the rules. The result is still from before. Press Check again.';
let checked = null, result = null, open = null, details = null, before = [], busy = false;

const say = (text, kind = '', where = 'notice') => $(where).replaceChildren(...text ? [el('div', { className: kind }, text)] : []);
const read = () => ({ ...Object.fromEntries(TEXTS.map(t => [t, $(t).value])), rules: Object.fromEntries(RULES.map(r => [r, $(r).value === '' ? 0 : Number($(r).value)])) });
const fill = d => { TEXTS.forEach(t => { $(t).value = d[t]; }); RULES.forEach(r => { $(r).value = d.rules[r]; }); };
const remember = d => { try { localStorage.setItem('plancheck', JSON.stringify(d)); } catch { /* private mode: the page works, it only forgets */ } };

async function call(path, body, where = 'notice') {
  if (busy) return null;
  busy = true;
  document.querySelectorAll('button').forEach(b => { b.disabled = true; });
  try {
    const res = await fetch('/api' + path, { method: body ? 'POST' : 'GET', headers: { 'Content-Type': 'application/json' }, body: body && JSON.stringify(body), signal: AbortSignal.timeout(30000) });
    const data = await res.json().catch(() => ({}));
    if (res.ok) return data;
    say(data.error || `The server answered ${res.status}.`, 'err', where);
  } catch {
    say('The server did not answer. What you entered is still here. Press the button again.', 'err', where);
  } finally {
    busy = false;
    document.querySelectorAll('button').forEach(b => { b.disabled = false; });
  }
  return null;
}

async function check(input, where = 'notice') {
  const r = await call('/check', input, where);
  if (!r) return false;
  [checked, result, open, details] = [input, r, null, null];
  say(''); say('', '', 'inputNotice');
  remember(input);
  $('filter').value = r.counts.breaks ? 'breaks' : r.counts.repairs ? 'repairs' : 'all';
  draw();
  return true;
}

// An answer about the old input must not be mixed with what was typed since.
const edited = () => {
  if (JSON.stringify(read()) === JSON.stringify(checked)) return false;
  ['notice', 'inputNotice'].forEach(w => say(STALE, 'stale', w));
  $('inputNotice').scrollIntoView({ block: 'center' });
  return true;
};

async function edit(change) {
  if (edited()) return;
  const old = checked.proposed;
  const r = await call('/edit', { current: checked.current, proposed: old, ...change });
  if (!r) return;
  if (await check({ ...checked, proposed: r.proposed })) {
    before.push(old);
    $('proposed').value = r.proposed;
    draw();
    say('The new plan was changed and checked again. Its XML is at the bottom of the page.');
    scrollTo({ top: 0 });
  }
}

function draw() {
  const { counts: c, changes } = result;
  const cut = result.accounts.filter(a => a.breaks.some(b => b.rule === 'cancelled')).length;
  const h = $('verdict');
  h.className = result.may_go ? 'yes' : 'no';
  h.textContent = !changes.length ? 'The two plans have the same settings.' : result.may_go ? `Plan ${result.title} may be released.` : `Do not release plan ${result.title} yet.`;
  $('sum').textContent = !changes.length
    ? `Nothing changes for the ${many(c.policies, 'policy', 'policies')}. Change a setting in the new plan at the bottom of the page.`
    : `${many(changes.length, 'setting')} changed, ${many(c.policies, 'policy', 'policies')} billed for the whole term. ` +
      (c.breaks ? `${many(c.breaks, 'policy breaks', 'policies break')} a house rule that ${c.breaks === 1 ? 'it keeps' : 'they keep'} today${c.worse ? (c.breaks === 1 ? ', or breaks' : ', or break') + ' one worse than today' : ''}. ` : 'No policy breaks a house rule that it keeps today, or breaks one worse. ') +
      (cut ? `${many(cut, 'customer', 'customers')} who ${cut === 1 ? 'pays' : 'pay'} every invoice in full would be cancelled. ` : '') +
      (c.repairs ? `${many(c.repairs, 'policy that breaks one today is', 'policies that break one today are')} repaired. ` : '') +
      (c.already ? `${many(c.already, 'policy breaks', 'policies break')} a rule today and still ${c.already === 1 ? 'does' : 'do'}.` : '');
  const out = result.take_out, kept = changes.length - out.length;
  $('act').replaceChildren(...[
    out.length ? el('button', { className: 'main', onclick: () => edit({ take_out: out }) }, kept ? `Take out ${out.length}, keep the other ${kept}` : out.length === 1 ? 'Take out this change' : `Take out all ${out.length}`) : null,
    out.length && kept ? el('span', { className: 'soft' }, `The policies were billed under all ${result.combinations} combinations of the changes. This one does no new harm and repairs ${many(result.safe.repairs, 'policy', 'policies')}.`) : null,
    before.length ? el('button', { onclick: undo }, 'Undo the last change') : null,
    result.may_go && changes.length ? el('button', { className: before.length ? 'main' : '', onclick: note }, 'Write the release note') : null,
  ].filter(Boolean));
  drawChanges();
  drawPolicies();
}

const undo = async () => {
  if (edited()) return;
  const old = before.at(-1);
  if (await check({ ...checked, proposed: old })) { before.pop(); $('proposed').value = old; draw(); say('The last change was undone.'); }
};

const nameOf = p => (result.changes.find(c => c.path === p) || { name: p }).name;

function drawChanges() {
  document.querySelector('#changes tbody').replaceChildren(...result.changes.length ? result.changes.map(c => {
    const pair = c.breaks_together ? el('small', { className: 'pair' }, `${many(c.breaks_together, 'policy', 'policies')} only together with "${c.breaks_with.map(nameOf).join('", "')}"`) : null;
    return el('tr', {},
      el('td', {}, el('b', {}, c.name), el('small', {}, c.path.replace('/@', ' '))),
      el('td', { 'data-l': 'In use' }, el('span', { className: 'val' }, c.now)),
      el('td', { 'data-l': 'New' }, el('span', { className: 'val' }, c.new)),
      el('td', { className: 'n', 'data-l': 'Policies it touches' }, String(c.touches)),
      el('td', { className: 'n', 'data-l': 'Repairs' }, el('span', { className: c.repairs ? 'good' : 'soft' }, String(c.repairs))),
      el('td', { 'data-l': 'Breaks', className: 'n' }, el('span', { className: c.breaks ? 'bad' : 'soft' }, String(c.breaks)), pair),
      el('td', {}, el('div', { className: 'row' },
        c.keep ? el('span', { className: 'good' }, 'Keep') : el('button', { onclick: () => edit({ take_out: [c.path] }) }, 'Take out'),
        c.nearest ? el('button', { onclick: () => edit({ use: { [c.path]: c.nearest } }) }, `Use ${c.nearest} instead`) : null)));
  }) : [el('tr', {}, el('td', { colSpan: 7 }, 'No setting differs.'))]);
}

function drawPolicies() {
  const f = $('filter').value;
  const list = result.accounts.filter(a => f === 'all' || a[f].length);
  const fault = (b, cls, word) => el('p', { className: 'fault' }, el('b', { className: cls }, word + result.rule_names[b.rule]), b.text);
  const rows = [];
  for (const a of list) {
    const isOpen = open === a.account;
    const because = [...new Map(a.breaks.map(b => [b.because.join(), b.because])).values()];
    const quiet = !a.breaks.length && !a.repairs.length && !a.already.length;
    rows.push(el('tr', {},
      el('td', {}, el('button', { className: 'link', type: 'button', id: 'p-' + a.account, 'aria-expanded': String(isOpen), onclick: () => show(isOpen ? null : a.account) }, a.account), el('small', { className: 'nw' }, `${usd(a.premium)} a year`)),
      el('td', { 'data-l': 'Customer pays' }, words(a.pays)),
      el('td', {}, a.breaks.map(b => fault(b.today ? { ...b, text: `${b.text} Today: ${b.today}` } : b, 'bad', b.today ? 'Worse than today: ' : '')), a.repairs.map(b => fault({ ...b, text: `Under the plan in use: ${b.text}` }, 'good', 'Repaired: ')), a.already.map(b => fault(b, 'soft', 'Already today: ')),
        quiet ? { same: 'Nothing changes.', cents: 'Only cents move between invoices.', changed: 'Dates or amounts change. No house rule is broken.' }[a.result] : null),
      el('td', { 'data-l': 'Because of' }, because.length ? because.map(p => el('div', {}, p.map(x => `"${nameOf(x)}"`).join(' together with '))) : el('span', { className: 'soft' }, '–'))));
    if (isOpen && details) rows.push(el('tr', { className: 'detail' }, el('td', { colSpan: 4 }, side(details))));
  }
  document.querySelector('#policies tbody').replaceChildren(...rows.length ? rows : [el('tr', {}, el('td', { colSpan: 4 }, f === 'breaks' ? 'No policy breaks a rule because of this change.' : 'No policy is in this group.'))]);
}

const words = p => p === 'due date' ? 'on the due date' : p.replace(/^invoice\+(\d+)/, (_, n) => `${n} days after the invoice is sent`).replace('short ', ', short by $').replace(' ,', ',');

async function show(account) {
  if (account) {
    const d = await call('/account', { ...checked, account });
    if (!d) return;
    details = d;
  }
  open = account;
  drawPolicies();
  if (account) $('p-' + account)?.focus();
}

function side(d) {
  const cells = (x, i, split) => {
    const c = (k, text) => el('td', { className: [k === 'sent' && split ? 'split' : '', k === 'notice' && x?.notice ? 'alarm' : i.differs.includes(k) && split ? 'diff' : '', ['billed', 'paid'].includes(k) ? 'n' : ''].join(' ') }, text);
    if (!x) return [el('td', { colSpan: 6, className: split ? 'split soft' : 'soft' }, 'not sent')];
    return [c('sent', day(x.sent)), c('due', day(x.due)),
      c('billed', usd(x.billed)), el('td', { className: 'n ' + (x.asks !== x.billed ? 'alarm' : '') }, usd(x.asks)),
      c('paid_on', x.paid_on ? `${usd(x.paid)}, ${day(x.paid_on)}` : 'not paid'), c('notice', day(x.notice))];
  };
  const heads = split => ['Sent', 'Due', 'Printed', 'Now asked', 'Customer paid', 'Notice'].map((h, n) => el('th', { className: (n === 0 && split ? 'split ' : '') + (n === 2 || n === 3 ? 'n' : '') }, h));
  const story = (o, title) => el('div', {}, el('h3', {}, title), o.story.length ? el('ul', {}, o.story.map(s => el('li', {}, el('b', {}, day(s.day) + ' '), s.text))) : el('p', {}, 'The invoices went out and were dealt with as planned.'));
  // On a phone twelve columns would hide the new plan off the screen, so each invoice is a card with two lines.
  const line = (x, word) => {
    const p = el('p', { className: x?.notice || x && x.asks !== x.billed ? 'alarm' : '' }, el('b', {}, word + ': '));
    p.append(x ? `sent ${day(x.sent)}, due ${day(x.due)}, ${usd(x.billed)}` + (x.asks !== x.billed ? `, later ${usd(x.asks)}` : '') + (x.paid_on ? `. Paid ${usd(x.paid)} on ${day(x.paid_on)}.` : '. Not paid.') + (x.notice ? ` Notice on ${day(x.notice)}.` : '') : 'not sent');
    return p;
  };
  return el('div', { className: 'side' },
    el('p', { style: 'margin:0 0 8px' }, `${d.account}: ${usd(d.premium)} from ${day(d.effective)}. The customer pays ${words(d.pays)}. ` + (d.endorsements.length ? `Premium changes: ${d.endorsements.map(e => `${e.amount > 0 ? '+' : ''}${usd(e.amount)} on ${day(e.day)}`).join(', ')}.` : 'No premium changes in the term.')),
    el('div', { className: 'scroll' }, el('table', {},
      el('thead', {}, el('tr', {}, el('th'), el('th', { colSpan: 6 }, 'Plan in use'), el('th', { colSpan: 6, className: 'split' }, 'New plan')), el('tr', {}, el('th', {}, 'No.'), heads(false), heads(true))),
      el('tbody', {}, d.invoices.map(i => el('tr', {}, el('td', {}, i.number ? String(i.number) : 'Down'), cells(i.now, i, false), cells(i.new, i, true)))))),
    el('div', { className: 'cards' }, d.invoices.map(i => el('div', {}, el('h3', {}, i.number ? `Invoice ${i.number}` : 'Down payment'), line(i.now, 'In use'), line(i.new, 'New')))),
    el('div', { className: 'two' }, story(d.now, 'What happens under the plan in use'), story(d.new, 'What happens under the new plan')));
}

function note() {
  if (edited()) return;
  const c = result.counts;
  const text = [`Billing plan ${result.title}, replaces ${result.current_title}`, '',
    ...result.changes.map(x => `- ${x.name}: ${x.now} -> ${x.new} (${x.path.replace('/@', ' ')}). Touches ${x.touches} of ${c.policies} policies on its own.`), '',
    `Checked on ${c.policies} policies over their whole term. No policy breaks a house rule that it keeps today, or breaks one worse than today. Repaired: ${result.accounts.filter(a => a.repairs.length).map(a => a.account).join(', ') || 'none'}.`,
    `Break a rule today and still do: ${result.accounts.filter(a => a.already.length).map(a => a.account).join(', ') || 'none'}.`,
    `Limits used: at least ${checked.rules.pay_days} days to pay, at least ${checked.rules.notice_days} days of notice, no invoice more than ${checked.rules.jump} times the one before.`].join('\n');
  $('notice').replaceChildren(el('div', {}, 'Release note, ready to copy:', el('textarea', { id: 'note', readOnly: true, value: text, 'aria-label': 'Release note' })));
  $('note').select();
}

$('filter').onchange = () => { open = null; drawPolicies(); };
$('check').onclick = async () => { const input = read(); if (await check(input, 'inputNotice')) { before = []; draw(); scrollTo({ top: 0 }); } };
$('reset').onclick = async () => { const s = await call('/sample'); if (s) { fill(s); before = []; if (await check(s)) say('The sample is back as it was.'); } };
[...TEXTS, ...RULES].forEach(i => $(i).addEventListener('input', () => { if (checked) ['notice', 'inputNotice'].forEach(w => say(STALE, 'stale', w)); }));

(async () => {
  let saved = null;
  try { saved = JSON.parse(localStorage.getItem('plancheck')); } catch { /* nothing usable was kept */ }
  if (saved && TEXTS.every(t => typeof saved[t] === 'string') && saved.rules) {
    fill(saved);
    if (await check(saved)) return;
  }
  const s = await call('/sample');
  if (s) fill(s);
  if (!s || !await check(s)) $('verdict').textContent = 'The check could not be loaded. Reload the page.';
})();
