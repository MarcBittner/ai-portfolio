import { createHash, randomBytes } from 'node:crypto';

export const PERSON = Object.freeze({
  name: 'Dana Whitfield',
  email: 'dana.whitfield@example.com',
  phone: '+1 555 0142',
  accountId: 'A-20931',
  pushToken: 'push-7f3a9c21',
  vendorRef: 'cust_4Kp9',
});
const OTHER = { name: 'Sam Okafor', email: 'sam.okafor@example.com', phone: '+1 555 0187', accountId: 'A-31744', pushToken: 'push-b20d44e8', vendorRef: 'cust_9Qm2' };
const IDENTIFIERS = Object.values(PERSON);
const BACKOFF = ['1 minute', '5 minutes', '30 minutes', '2 hours'];
const VENDOR_SILENT_TRIES = 2;

const records = (p) => ({
  accounts: [{ accountId: p.accountId, name: p.name, email: p.email, phone: p.phone }],
  orders: [
    { order: `${p.accountId}-1`, accountId: p.accountId, name: p.name, email: p.email, total: 84.5, tax: 6.97 },
    { order: `${p.accountId}-2`, accountId: p.accountId, name: p.name, email: p.email, total: 29.0, tax: 2.39 },
  ],
  push: [{ pushToken: p.pushToken, accountId: p.accountId }],
  cms: [
    { doc: 'preferences', accountId: p.accountId, sizes: 'M', store: 'made-up store 12' },
    { doc: 'delivery-cache', accountId: p.accountId, email: p.email, greeting: `Hi ${p.name}` },
  ],
  payments: [
    { kind: 'saved card', vendorRef: p.vendorRef, email: p.email, last4: '4242' },
    { kind: 'payment record', vendorRef: p.vendorRef, amount: 84.5 },
  ],
  logs: [
    { at: '21:02', line: `login ok ${p.email} account ${p.accountId}` },
    { at: '21:07', line: `push sent ${p.pushToken}` },
    { at: '21:15', line: `order placed account ${p.accountId} phone ${p.phone}` },
  ],
});

export const SYSTEMS = Object.freeze({
  accounts: { label: 'Accounts', keep: null },
  orders: { label: 'Orders', keep: 'Bookkeeping and tax: the sale stays 7 years, without the name or email.' },
  push: { label: 'Push tokens', keep: null },
  cms: { label: 'CMS preferences', keep: null },
  payments: { label: 'Payment vendor', keep: 'Card network rules: the payment record stays, cut off from the person.' },
  logs: { label: 'Security logs', keep: 'Fraud and security: lines stay 90 days with every identifier replaced.' },
});

export function newRequest() {
  const data = records(PERSON);
  const other = records(OTHER);
  for (const k of Object.keys(data)) data[k].push(...other[k]);
  return {
    id: `DEL-${randomBytes(3).toString('hex').toUpperCase()}`,
    alias: `deleted-${randomBytes(4).toString('hex')}`,
    round: 0,
    data,
    systems: Object.fromEntries(Object.keys(SYSTEMS).map((k) => [k, { state: 'waiting', tries: 0, removed: 0, anonymised: 0, left: null, note: 'Not asked yet.' }])),
    events: [],
  };
}

export const found = (rows) => rows.filter((row) => IDENTIFIERS.some((id) => JSON.stringify(row).includes(id))).length;

const owns = (row) => IDENTIFIERS.some((id) => JSON.stringify(row).includes(id));

const scrub = (value, alias) => IDENTIFIERS.reduce((s, id) => s.replaceAll(id, alias), value);
const anonymise = (row, alias) => Object.fromEntries(Object.entries(row).map(([k, v]) => [k, typeof v === 'string' ? scrub(v, alias) : v]));

const ACTIONS = {
  accounts: (rows) => rows.filter((r) => !owns(r)),
  push: (rows) => rows.filter((r) => !owns(r)),
  orders: (rows, alias) => rows.map((r) => (owns(r) ? anonymise(r, alias) : r)),
  logs: (rows, alias) => rows.map((r) => (owns(r) ? anonymise(r, alias) : r)),
  payments: (rows, alias) => rows.flatMap((r) => (!owns(r) ? [r] : r.kind === 'payment record' ? [anonymise(r, alias)] : [])),
  // The first purge misses the CMS delivery cache, as a real edge copy can: only the search afterwards shows it.
  cms: (rows, alias, tries) => rows.filter((r) => !owns(r) || (tries === 1 && r.doc === 'delivery-cache')),
};

export function advance(req) {
  if (done(req)) return req;
  req.round++;
  for (const [name, s] of Object.entries(req.systems)) {
    if (s.state === 'proved') continue;
    s.tries++;
    if (name === 'payments' && s.tries <= VENDOR_SILENT_TRIES) {
      s.state = 'retry';
      s.note = `No answer within 5 s. Next try in ${BACKOFF[s.tries - 1]}.`;
      req.events.push({ round: req.round, system: name, text: s.note });
      continue;
    }
    const before = req.data[name];
    const mine = before.filter(owns).length;
    const after = ACTIONS[name](before, req.alias, s.tries);
    req.data[name] = after;
    s.left = found(after);
    const kept = after.filter((r) => JSON.stringify(r).includes(req.alias)).length;
    s.anonymised += kept;
    s.removed += mine - kept - s.left;
    s.state = s.left === 0 ? 'proved' : 'retry';
    s.note = s.left === 0
      ? `Searched again: nothing of this person found.`
      : `It answered "done", but a search still finds ${s.left} record. It will be asked again.`;
    req.events.push({ round: req.round, system: name, text: s.note });
  }
  return req;
}

export const done = (req) => Object.values(req.systems).every((s) => s.state === 'proved');

export function view(req) {
  return {
    id: req.id,
    round: req.round,
    closed: done(req),
    person: PERSON,
    systems: Object.entries(req.systems).map(([name, s]) => ({ name, label: SYSTEMS[name].label, keeps: SYSTEMS[name].keep, holds: found(req.data[name]), ...s })),
  };
}

export function proofPaper(req) {
  if (!done(req)) return null;
  const lines = [
    `PROOF OF DELETION ${req.id}`,
    'Made-up person, made-up systems. A demonstration, not legal advice.',
    '',
    `The person is called "${req.alias}" from here on. This paper holds no name, email or phone.`,
    `Rounds needed: ${req.round}`,
    '',
  ];
  for (const [name, s] of Object.entries(req.systems)) {
    lines.push(`${SYSTEMS[name].label}: ${s.removed} removed, ${s.anonymised} kept without identity, ${found(req.data[name])} still identifiable, ${s.tries} ${s.tries === 1 ? 'try' : 'tries'}`);
    if (SYSTEMS[name].keep) lines.push(`  kept because: ${SYSTEMS[name].keep}`);
  }
  const body = lines.join('\n');
  return `${body}\n\nSHA-256 of the text above: ${createHash('sha256').update(body).digest('hex')}\n`;
}
