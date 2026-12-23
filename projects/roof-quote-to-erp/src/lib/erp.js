export const SCENARIOS = {
  ok: 'Everything works',
  lostReply: 'ERP saves the order, the reply is lost',
  outage: 'ERP is down for two attempts',
  badPart: 'ERP does not know one part number',
};

export const OWNERSHIP = [
  { data: 'Account, contact, opportunity, quote', owner: 'Salesforce', rule: 'ERP receives a copy and never writes back to the quote.' },
  { data: 'Price book and discount approvals', owner: 'Salesforce', rule: 'ERP books the price on the order. It does not reprice.' },
  { data: 'Item numbers, stock, ship date', owner: 'ERP', rule: 'Salesforce reads them. An unknown part stops the order.' },
  { data: 'Sales order number, invoice, credit', owner: 'ERP', rule: 'Returned to the Salesforce order by the same message that confirms it.' },
];

const MAX_ATTEMPTS = 4;

export function newLedger() {
  return { orders: [], erp: [], log: [] };
}

function note(ledger, key, text, tone = '') {
  ledger.log.push({ id: ledger.log.length + 1, key, text, tone });
}

function createInErp(ledger, order, matchOnKey) {
  const existing = matchOnKey && ledger.erp.find((e) => e.key === order.key);
  if (existing) {
    note(ledger, order.key, `ERP already holds ${existing.number} for this key, so it returns that number.`, 'good');
    return existing;
  }
  const record = { number: `${order.system === 'SAP' ? 'SO' : 'JD'}-${40001 + ledger.erp.length}`, key: order.key, system: order.system, total: order.total };
  ledger.erp.push(record);
  return record;
}

function confirm(ledger, order, record) {
  order.status = 'Booked';
  order.erpNumber = record.number;
  note(ledger, order.key, `Order ${order.key} booked as ${record.number}.`, 'good');
}

export function submit(ledger, quote, { scenario = 'ok', matchOnKey = true } = {}) {
  const key = `Q-${1001 + ledger.orders.length}-v1`;
  const order = { key, system: quote.account.erp, total: quote.net, status: 'Sending', erpNumber: '', skus: quote.lines.map((l) => l.sku) };
  ledger.orders.push(order);
  note(ledger, key, `Salesforce saves the order and publishes Order_Submitted__e after commit. Target: ${order.system}.`);
  if (scenario === 'badPart') {
    order.status = 'Needs a person';
    note(ledger, key, `${order.system} rejects part ${order.skus[0]}: not in its item master. Retrying will not help, so it goes to the failed queue.`, 'bad');
    return order;
  }
  for (let attempt = 1; attempt <= MAX_ATTEMPTS; attempt += 1) {
    if (scenario === 'outage' && attempt <= 2) {
      note(ledger, key, `Attempt ${attempt}: ${order.system} is unavailable. Wait ${2 ** attempt} s and retry.`, 'warn');
      continue;
    }
    const record = createInErp(ledger, order, matchOnKey);
    if (scenario === 'lostReply' && attempt === 1) {
      note(ledger, key, `Attempt 1: ${order.system} saves ${record.number} but the reply times out. Salesforce cannot tell whether it exists.`, 'warn');
      continue;
    }
    confirm(ledger, order, record);
    return order;
  }
  return order;
}

export function mapAndResend(ledger, key) {
  const order = ledger.orders.find((o) => o.key === key);
  if (!order || order.status !== 'Needs a person') return order;
  note(ledger, key, `Part ${order.skus[0]} mapped to its ${order.system} item number. Same key resent.`);
  confirm(ledger, order, createInErp(ledger, order, true));
  return order;
}

export function reconcile(ledger) {
  const issues = [];
  for (const order of ledger.orders) {
    const found = ledger.erp.filter((e) => e.key === order.key);
    if (found.length === 0) issues.push(`${order.key}: in Salesforce, not in ${order.system}.`);
    if (found.length > 1) issues.push(`${order.key}: ${found.length} sales orders in ${order.system} (${found.map((f) => f.number).join(', ')}). The customer would be shipped twice.`);
    for (const record of found) {
      if (record.total !== order.total) issues.push(`${order.key}: price differs between Salesforce and ${record.number}.`);
    }
  }
  return { checked: ledger.orders.length, issues };
}
