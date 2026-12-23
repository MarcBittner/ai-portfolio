export const MEMBRANES = {
  tpo60: { label: 'TPO 60 mil', perSquare: 118, thick: false },
  tpo80: { label: 'TPO 80 mil', perSquare: 151, thick: true },
  epdm60: { label: 'EPDM 60 mil', perSquare: 104, thick: false },
  pvc80: { label: 'PVC 80 mil', perSquare: 186, thick: true },
};
export const ATTACHMENTS = { adhered: 'Fully adhered', fastened: 'Mechanically fastened' };
export const INSULATION = { iso2: { label: 'Polyiso 2.0 in', perBoard: 41 }, iso3: { label: 'Polyiso 3.0 in', perBoard: 58 } };
export const WARRANTIES = [10, 20, 30];
export const ACCOUNTS = {
  dist: { label: 'Northfield Supply (distributor)', tier: 0.12, division: 'Single-ply', erp: 'JD Edwards' },
  contractor: { label: 'Keel Roofing (contractor)', tier: 0.06, division: 'Single-ply', erp: 'JD Edwards' },
  national: { label: 'Harbor Retail Group (national account)', tier: 0.1, division: 'Insulation and systems', erp: 'SAP' },
};

const money = (n) => Math.round(n * 100) / 100;

export function configure({ area, membrane, attachment, insulation, warranty, account, repDiscount }) {
  const errors = [];
  const sqft = Number(area);
  const rep = Number(repDiscount) / 100;
  const years = Number(warranty);
  const m = MEMBRANES[membrane];
  if (!(sqft >= 1000 && sqft <= 500000)) errors.push('Roof area must be between 1,000 and 500,000 sq ft.');
  if (!(rep >= 0 && rep <= 0.3)) errors.push('Rep discount must be between 0 and 30%.');
  if (years === 30 && !m.thick) errors.push(`A 30 year warranty needs an 80 mil membrane. ${m.label} stops at 20 years.`);
  if (membrane === 'epdm60' && attachment === 'fastened') errors.push('EPDM is only sold fully adhered in this price book.');
  if (errors.length) return { errors, lines: [], waterfall: [], approvals: [] };

  const squares = Math.ceil((sqft / 100) * 1.1);
  const lines = [
    { sku: membrane.toUpperCase(), name: `${m.label} membrane`, qty: squares, unit: 'square', price: m.perSquare },
    { sku: insulation.toUpperCase(), name: `${INSULATION[insulation].label} board, 4x8`, qty: Math.ceil((sqft / 32) * 1.05), unit: 'board', price: INSULATION[insulation].perBoard },
  ];
  if (attachment === 'adhered') {
    lines.push({ sku: 'ADH-5G', name: 'Bonding adhesive, 5 gal', qty: Math.ceil(squares / 3), unit: 'pail', price: 164 });
  } else {
    lines.push({ sku: 'FAST-1K', name: 'Fasteners and plates, 1,000', qty: Math.ceil((squares * 30) / 1000), unit: 'box', price: 298 });
  }
  lines.push({ sku: 'SEAM-100', name: 'Seam tape and detail kit', qty: Math.ceil(squares / 10), unit: 'kit', price: 92 });
  if (years === 30) lines.push({ sku: 'WALK-PAD', name: 'Walkway pads (required for 30 years)', qty: Math.ceil(squares / 20), unit: 'roll', price: 137 });
  for (const line of lines) line.total = money(line.qty * line.price);

  const acct = ACCOUNTS[account];
  const list = money(lines.reduce((sum, l) => sum + l.total, 0));
  const volume = squares >= 500 ? 0.06 : squares >= 200 ? 0.03 : 0;
  let running = list;
  const waterfall = [{ label: 'List price', amount: list, running }];
  for (const [label, rate] of [['Account tier', acct.tier], ['Volume', volume], ['Rep discount', rep]]) {
    const off = money(running * rate);
    running = money(running - off);
    waterfall.push({ label: `${label} ${Math.round(rate * 100)}%`, amount: -off, running });
  }
  const discount = 1 - running / list;
  const approvals = [];
  if (discount > 0.15) approvals.push('Sales manager: total discount is over 15%');
  if (discount > 0.22) approvals.push('Finance: total discount is over 22%');

  return { errors, lines, waterfall, approvals, squares, list, net: running, discountPercent: Math.round(discount * 1000) / 10, account: acct };
}
