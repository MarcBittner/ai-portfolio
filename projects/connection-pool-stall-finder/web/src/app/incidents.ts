export interface Row { id: string; version: string; bigger: boolean; name: string; code: string; }
export interface Incident { id: string; tab: string; story: string; wrongName: string; wrongWhy: string; rows: Row[]; }

const INSIDE = `@Transactional
public void approve(int id) {
  Order order = store.lock(id);
  store.decide(id, credit.check(order));   // HTTP call
}`;

const AUDIT_NEW = `@Transactional
public void approve(int id) {
  Order order = store.lock(id);
  priceOrder();
  audit.writeInOwnTransaction(id);         // REQUIRES_NEW
  if (order.blocked()) throw new Refused();
  store.decide(id, true);
}`;

export const INCIDENTS: Incident[] = [
  {
    id: 'credit',
    tab: 'The other service is slow',
    story: 'Approving an order asks a credit service over HTTP. Today that service is slow.',
    wrongName: 'Wrong approvals',
    wrongWhy: 'While order 1 is being checked, a colleague raises it from 500 to 9,000. The credit limit is 5,000, so approving it then is wrong.',
    rows: [
      { id: 'inside', version: 'inside', bigger: false, name: 'As it is now', code: INSIDE },
      { id: 'inside+', version: 'inside', bigger: true, name: 'Raise the pool', code: 'spring.datasource.hikari.maximum-pool-size={pool}' },
      { id: 'outside', version: 'outside', bigger: false, name: 'Check before the transaction', code: `public void approve(int id) {
  Order order = store.read(id);
  store.decide(id, credit.check(order));   // no transaction around it
}` },
      { id: 'compared', version: 'compared', bigger: false, name: 'Check before it, then compare the version', code: `Order order = store.read(id);
boolean yes = credit.check(order);

UPDATE orders SET status = ?, version = version + 1
 WHERE id = ? AND version = ?              -- 0 rows: read and check again` },
    ],
  },
  {
    id: 'audit',
    tab: 'The audit row has its own transaction',
    story: 'Every approval writes an audit row that must survive a refusal, so it runs in a transaction of its own.',
    wrongName: 'Audit rows lost',
    wrongWhy: 'Orders 1 to 3 belong to blocked customers and are refused. The refusal must still be in the audit log.',
    rows: [
      { id: 'audit-new', version: 'audit-new', bigger: false, name: 'As it is now', code: AUDIT_NEW },
      { id: 'audit-new+', version: 'audit-new', bigger: true, name: 'Raise the pool', code: 'spring.datasource.hikari.maximum-pool-size={pool}' },
      { id: 'audit-joined', version: 'audit-joined', bigger: false, name: 'Write it in the same transaction', code: `@Transactional                             // REQUIRED, not REQUIRES_NEW
public void write(int id) {
  store.audit(id);
}` },
      { id: 'audit-after', version: 'audit-after', bigger: false, name: 'Write it after the transaction', code: `public void approve(int id) {
  try {
    inTransaction.approve(id);
  } finally {
    audit.write(id);                       // the first connection is back
  }
}` },
    ],
  },
];
