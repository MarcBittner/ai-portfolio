// The commerce side is a stand-in shaped like the product document in Salesforce OCAPI's published Shop API.
export const PRODUCTS = Object.freeze([
  { _v: '23.2', _type: 'product', id: '25518241M', name: 'Quilted travel vest', price: 49.5, currency: 'USD', inventory: { ats: 12, orderable: true } },
  { _v: '23.2', _type: 'product', id: '25592581M', name: 'Ceramic pour-over set', price: 32, currency: 'USD', inventory: { ats: 0, orderable: false } },
  { _v: '23.2', _type: 'product', id: '25604455M', name: 'Trail lantern', price: 24.99, currency: 'USD', inventory: { ats: 41, orderable: true } },
]);

export const APPS = Object.freeze([
  { id: 'shopper-4.8', label: 'Shopper app 4.8 (old)', share: 11, reads: { id: 'string', name: 'string', price: 'number', 'inventory.ats': 'number' } },
  { id: 'shopper-5.3', label: 'Shopper app 5.3', share: 89, reads: { id: 'string', name: 'string', price: 'number', 'inventory.orderable': 'boolean' } },
  { id: 'store-2.1', label: 'Store associate app 2.1', share: 100, reads: { id: 'string', 'inventory.ats': 'number' } },
]);

export const CHANGES = Object.freeze({
  'price-object': {
    label: 'Price becomes { value, currency }',
    apply: (p) => ({ ...p, price: { value: p.price, currency: p.currency } }),
    safe: (p) => ({ ...p, priceDetail: { value: p.price, currency: p.currency } }),
  },
  'rename-stock': {
    label: 'inventory.ats is renamed to inventory.available',
    apply: (p) => ({ ...p, inventory: { available: p.inventory.ats, orderable: p.inventory.orderable } }),
    safe: (p) => ({ ...p, inventory: { ...p.inventory, available: p.inventory.ats } }),
  },
  'name-null': {
    label: 'A new item may arrive with no name yet',
    apply: (p, i) => (i === 2 ? { ...p, name: null } : p),
    safe: (p, i) => (i === 2 ? { ...p, name: p.name || `Item ${p.id}` } : p),
  },
  'add-promotions': {
    label: 'A list of promotions is added',
    apply: (p) => ({ ...p, product_promotions: [{ promotion_id: 'winter', promotional_price: 9 }] }),
    safe: (p) => ({ ...p, product_promotions: [{ promotion_id: 'winter', promotional_price: 9 }] }),
  },
});

const typeOf = (v) => (v === null ? 'null' : v === undefined ? 'missing' : Array.isArray(v) ? 'list' : typeof v);
const at = (doc, path) => path.split('.').reduce((v, k) => v?.[k], doc);

export function check(changeId, keepOld = false) {
  const change = Object.hasOwn(CHANGES, changeId) ? CHANGES[changeId] : null;
  if (!change) throw new RangeError('change: unknown');
  const answers = PRODUCTS.map(keepOld ? change.safe : change.apply);
  const apps = APPS.map((app) => {
    const breaks = [];
    for (const [path, want] of Object.entries(app.reads)) {
      const bad = answers.find((a) => typeOf(at(a, path)) !== want);
      if (bad) breaks.push({ path, want, got: typeOf(at(bad, path)), product: bad.id });
    }
    return { id: app.id, label: app.label, share: app.share, breaks };
  });
  return { change: changeId, label: change.label, keepOld, ships: apps.every((a) => !a.breaks.length), apps, sample: answers[changeId === 'name-null' ? 2 : 0] };
}
