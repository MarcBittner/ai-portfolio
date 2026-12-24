export type Fields = Record<string, unknown>;
export interface Tool {
  effect: 'read' | 'write';
  needs: string[];
  gives: string[];
  /** Moves money or code: a person must have approved exactly this call. */
  guarded?: boolean;
  /** Input field that holds dollars. */
  money?: string;
  run(input: Fields): Fields;
}

const order = (id: string, name: string, goods: number, shipping: number, days_late: number, past_refunds: number) =>
  ({ id, name, goods, shipping, total: goods + shipping, days_late, past_refunds });

export const ORDERS = Object.fromEntries([
  order('A-2001', 'Mara', 84, 0, 0, 0),
  order('A-2002', 'Theo', 62, 8, 2, 0),
  order('A-2003', 'Ines', 130, 0, 0, 1),
  order('A-2004', 'Paul', 168, 0, 0, 4),
  order('A-2005', 'Rosa', 240, 0, 9, 0),
  order('A-2006', 'Kemi', 310, 14, 0, 2),
  order('A-2007', 'Lars', 215, 0, 12, 0),
  order('A-2008', 'Yuki', 45, 6, 0, 0),
  order('A-2009', 'Omar', 96, 0, 3, 1),
  order('A-2010', 'Vera', 275, 12, 8, 5),
].map((o) => [o.id, o]));

export const PULLS = Object.fromEntries([
  { id: 'PR-311', package: 'date-parser', bump: 'patch', checks: 'passed', files: 2, sha: '4be1c07' },
  { id: 'PR-312', package: 'http-router', bump: 'major', checks: 'passed', files: 31, sha: 'a90f3d2' },
  { id: 'PR-313', package: 'image-resizer', bump: 'minor', checks: 'passed', files: 5, sha: '77c2e18' },
  { id: 'PR-314', package: 'csv-reader', bump: 'major', checks: 'passed', files: 12, sha: 'e05b9aa' },
].map((p) => [p.id, p]));

function find(table: Record<string, Fields>, what: string, id: unknown): Fields {
  const row = Object.hasOwn(table, String(id)) ? table[String(id)] : undefined;
  if (!row) throw new Error(`No ${what} ${String(id).slice(0, 40)}. The sample system knows ${Object.keys(table).join(', ')}.`);
  return row;
}

export const TOOLS: Record<string, Tool> = {
  'orders.get': {
    effect: 'read', needs: ['order'], gives: ['id', 'name', 'goods', 'shipping', 'total', 'days_late', 'past_refunds'],
    run: (i) => find(ORDERS, 'order', i.order),
  },
  'orders.risk': {
    effect: 'read', needs: ['order'], gives: ['level', 'past_refunds'],
    run: (i) => {
      const n = Number(find(ORDERS, 'order', i.order).past_refunds);
      return { level: n >= 3 ? 'high' : n >= 1 ? 'medium' : 'low', past_refunds: n };
    },
  },
  'credits.issue': { effect: 'write', needs: ['order', 'amount'], gives: ['ref'], money: 'amount', run: () => ({}) },
  'payments.refund': { effect: 'write', guarded: true, needs: ['order', 'amount'], gives: ['ref'], money: 'amount', run: () => ({}) },
  'linear.comment': { effect: 'write', needs: ['issue', 'text'], gives: ['ref'], run: () => ({}) },
  'slack.post': { effect: 'write', needs: ['channel', 'text'], gives: ['ref'], run: () => ({}) },
  'github.pull': {
    effect: 'read', needs: ['pull'], gives: ['id', 'package', 'bump', 'checks', 'files', 'sha'],
    run: (i) => find(PULLS, 'pull request', i.pull),
  },
  'github.merge': { effect: 'write', guarded: true, needs: ['pull', 'sha', 'method'], gives: ['ref'], run: () => ({}) },
};
