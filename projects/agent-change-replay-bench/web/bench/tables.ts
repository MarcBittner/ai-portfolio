import type { Contract, Product } from './rules';

export const LIMITS = { contracts: 40, products: 20 };
const CONTRACT_COLUMNS = ['account', 'sku', 'min_qty', 'unit_price', 'valid_from', 'valid_to'];
const PRODUCT_COLUMNS = ['sku', 'name', 'pack', 'list_price', 'sale_price'];

function cells(line: string): string[] {
  const out: string[] = [];
  let cell = '';
  let quoted = false;
  for (let i = 0; i < line.length; i += 1) {
    const ch = line[i]!;
    if (ch === '"' && quoted && line[i + 1] === '"') { cell += '"'; i += 1; }
    else if (ch === '"') quoted = !quoted;
    else if (ch === ',' && !quoted) { out.push(cell.trim()); cell = ''; }
    else cell += ch;
  }
  return [...out, cell.trim()];
}

function rows(csv: string, columns: string[], limit: number) {
  const lines = csv.replace(/^\uFEFF/, '').split(/\r?\n/).map((text, i) => ({ text, line: i + 1 })).filter((l) => l.text.trim());
  const header = lines[0] ? cells(lines[0].text).map((c) => c.toLowerCase()) : [];
  if (columns.some((c) => !header.includes(c))) throw new Error(`The first line must name these columns: ${columns.join(', ')}.`);
  if (lines.length < 2) throw new Error('The table has a header but no rows.');
  if (lines.length - 1 > limit) throw new Error(`The table has ${lines.length - 1} rows. This bench takes up to ${limit}.`);
  return lines.slice(1).map(({ text, line }) => {
    const values = cells(text);
    return { line, get: (column: string) => values[header.indexOf(column)] ?? '' };
  });
}

function cents(value: string, column: string, line: number): number {
  const m = /^\$?(\d{1,6})(?:\.(\d{1,2}))?$/.exec(value);
  const n = m ? Number(m[1]) * 100 + Number((m[2] ?? '').padEnd(2, '0')) : 0;
  if (n <= 0) throw new Error(`Line ${line}: ${column} "${value}" is not a price such as 12.50.`);
  return n;
}

function day(value: string, column: string, line: number): string {
  const at = /^\d{4}-\d{2}-\d{2}$/.test(value) ? Date.parse(`${value}T00:00:00Z`) : NaN;
  if (Number.isNaN(at) || new Date(at).toISOString().slice(0, 10) !== value) {
    throw new Error(`Line ${line}: ${column} "${value}" is not a date such as 2026-06-30.`);
  }
  return value;
}

export function parseProducts(csv: string): Product[] {
  const seen = new Set<string>();
  return rows(csv, PRODUCT_COLUMNS, LIMITS.products).map(({ line, get }) => {
    const sku = get('sku');
    if (!/^[\w.-]{1,30}$/.test(sku)) throw new Error(`Line ${line}: sku "${sku}" must be letters, digits, dots or hyphens.`);
    if (seen.has(sku)) throw new Error(`Line ${line}: sku ${sku} is listed twice.`);
    seen.add(sku);
    if (!get('name')) throw new Error(`Line ${line}: name is empty.`);
    return {
      sku, name: get('name').slice(0, 80), pack: get('pack').slice(0, 60),
      listCents: cents(get('list_price'), 'list_price', line),
      saleCents: get('sale_price') ? cents(get('sale_price'), 'sale_price', line) : null,
    };
  });
}

export function parseContracts(csv: string, products: Product[]): Contract[] {
  const known = new Set(products.map((p) => p.sku));
  const out: Contract[] = [];
  for (const { line, get } of rows(csv, CONTRACT_COLUMNS, LIMITS.contracts)) {
    const account = get('account').slice(0, 60);
    const accountId = account.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, '-').replace(/^-|-$/g, '');
    if (!accountId) throw new Error(`Line ${line}: account is empty.`);
    const sku = get('sku');
    if (!known.has(sku)) throw new Error(`Line ${line}: sku "${sku}" is not in the product table.`);
    const minQuantity = /^\d{1,5}$/.test(get('min_qty')) ? Number(get('min_qty')) : 0;
    if (minQuantity < 1) throw new Error(`Line ${line}: min_qty "${get('min_qty')}" must be a whole number from 1.`);
    const from = day(get('valid_from'), 'valid_from', line);
    const to = day(get('valid_to'), 'valid_to', line);
    if (to < from) throw new Error(`Line ${line}: valid_to ${to} is before valid_from ${from}.`);
    const clash = out.find((c) => c.accountId === accountId && c.sku === sku && c.minQuantity === minQuantity && c.from <= to && from <= c.to);
    if (clash) {
      throw new Error(`Line ${line} overlaps line ${clash.line}: two prices for ${account}, ${sku}, from ${minQuantity} on the same day. Ask the client which one holds.`);
    }
    out.push({ accountId, account, sku, minQuantity, cents: cents(get('unit_price'), 'unit_price', line), from, to, line });
  }
  return out;
}
