import { z } from 'zod';

/** One line of a list: ours, or the payment company's or brokerage's. */
export interface Row {
  reference: string;
  date: string;
  cents: number;
  status: string;
}

export const OUTCOMES = ['matched', 'only here', 'only there', 'twice', 'different amount', 'different status'] as const;
export type Outcome = (typeof OUTCOMES)[number];
export interface Finding {
  outcome: Outcome;
  reference: string;
  here: Row[];
  there: Row[];
}
export interface Comparison {
  counts: Record<Outcome, number>;
  findings: Finding[];
}

const DONE = /^(paid|succeeded|success|executed|active|posted|settled|completed?|done|bought)$/i;
const UNDONE = /^(returned|rejected|failed|disputed|reversed|refused|refunded|cancell?ed)$/i;
export const isDone = (status: string) => DONE.test(status.trim());
export const isUndone = (status: string) => UNDONE.test(status.trim());

/** Compare our records with their list by reference. Equal amounts under different references are different payments. */
export function compare(ours: Row[], theirs: Row[]): Comparison {
  const groups = new Map<string, { here: Row[]; there: Row[] }>();
  const group = (reference: string) => {
    let g = groups.get(reference);
    if (!g) groups.set(reference, (g = { here: [], there: [] }));
    return g;
  };
  for (const row of ours) group(row.reference).here.push(row);
  for (const row of theirs) group(row.reference).there.push(row);

  const findings: Finding[] = [];
  for (const [reference, { here, there }] of groups) {
    const restHere = [...here];
    const restThere: Row[] = [];
    let paired = 0;
    for (const row of there) {
      const i = restHere.findIndex((h) => h.cents === row.cents);
      if (i < 0) {
        restThere.push(row);
        continue;
      }
      const mine = restHere.splice(i, 1)[0]!;
      const clash = (isDone(mine.status) && isUndone(row.status)) || (isUndone(mine.status) && isDone(row.status));
      findings.push({ outcome: clash ? 'different status' : 'matched', reference, here: [mine], there: [row] });
      paired++;
    }
    while (restHere.length && restThere.length) {
      findings.push({ outcome: 'different amount', reference, here: [restHere.shift()!], there: [restThere.shift()!] });
      paired++;
    }
    for (const [side, rest] of [['here', restHere], ['there', restThere]] as const) {
      rest.forEach((row, i) => {
        const outcome: Outcome = paired || i > 0 ? 'twice' : side === 'here' ? 'only here' : 'only there';
        findings.push({ outcome, reference, here: side === 'here' ? [row] : [], there: side === 'there' ? [row] : [] });
      });
    }
  }
  const counts = Object.fromEntries(OUTCOMES.map((o) => [o, 0])) as Record<Outcome, number>;
  for (const f of findings) counts[f.outcome]++;
  return { counts, findings };
}

/* ---- CSV ---- */

export const MAX_CSV_BYTES = 5 * 1024 * 1024;
export const FIELDS = ['reference', 'date', 'amount', 'status'] as const;
export type Field = (typeof FIELDS)[number];
export type Columns = Record<Field, string>;

export class CsvError extends Error {}

/** The one that is used most in the first line: exports have commas or semicolons, a copy from a spreadsheet has tabs. */
function separatorOf(text: string): string {
  const first = text.trimStart().split('\n', 1)[0]!.replace(/"[^"]*"/g, '');
  const times = (c: string) => first.split(c).length;
  return ['\t', ';'].reduce((best, c) => (times(c) > times(best) ? c : best), ',');
}

export function parseCsv(text: string): { header: string[]; rows: { line: number; cells: string[] }[] } {
  if (new TextEncoder().encode(text).length > MAX_CSV_BYTES) throw new CsvError('This list is larger than 5 MB.');
  const all: { line: number; cells: string[] }[] = [];
  let cells: string[] = [];
  let cell = '';
  let quoted = false;
  let line = 1;
  let startedAt = 1;
  const endRow = () => {
    cells.push(cell);
    if (cells.some((c) => c.trim() !== '')) all.push({ line: startedAt, cells: cells.map((c) => c.trim()) });
    cells = [];
    cell = '';
    startedAt = line;
  };
  const input = text.replace(/^\uFEFF/, '');
  const separator = separatorOf(input);
  for (let i = 0; i < input.length; i++) {
    const c = input[i]!;
    if (c === '\n') line++;
    if (quoted) {
      if (c === '"' && input[i + 1] === '"') {
        cell += '"';
        i++;
      } else if (c === '"') quoted = false;
      else cell += c;
    } else if (c === '"' && cell.trim() === '') {
      quoted = true;
      cell = '';
    } else if (c === separator) {
      cells.push(cell);
      cell = '';
    } else if (c === '\n') endRow();
    else if (c !== '\r') cell += c;
  }
  if (quoted) throw new CsvError(`A quote opened on line ${startedAt} is never closed.`);
  endRow();
  const header = all.shift();
  if (!header) throw new CsvError('This list is empty. Paste a header line and at least one row.');
  return { header: header.cells, rows: all };
}

/** Whole cents from "1,000.00", "$25" or "-3.5". Never goes through a fraction. */
export function parseCents(text: string): number | null {
  const m = /^([-(]?)\s*[$€£]?\s*(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d{1,2}))?\)?$/.exec(text.trim());
  if (!m) return null;
  const cents = Number(m[2]!.replaceAll(',', '')) * 100 + Number((m[3] ?? '').padEnd(2, '0'));
  return Number.isSafeInteger(cents) ? (m[1] ? -cents : cents) : null;
}

export const formatCents = (cents: number) =>
  `${cents < 0 ? '-' : ''}${Math.trunc(Math.abs(cents) / 100).toLocaleString('en-US')}.${String(Math.abs(cents) % 100).padStart(2, '0')}`;

export const guessColumns = (header: string[]): Columns => {
  const find = (field: Field, ...words: string[]) =>
    header.find((h) => h.toLowerCase() === field) ?? header.find((h) => words.some((w) => h.toLowerCase().includes(w))) ?? '';
  return {
    reference: find('reference', 'reference', 'ref', 'id'),
    date: find('date', 'date', 'created', 'time'),
    amount: find('amount', 'amount', 'total', 'sum'),
    status: find('status', 'status', 'state'),
  };
};

const RowShape = z.object({ reference: z.string().min(1), date: z.string(), cents: z.int(), status: z.string() });

export function readRows(text: string, columns?: Columns): Row[] {
  const { header, rows } = parseCsv(text);
  const chosen = columns ?? guessColumns(header);
  const at = Object.fromEntries(
    FIELDS.map((field) => {
      const i = header.indexOf(chosen[field]);
      if (i < 0) throw new CsvError(`No column for ${field}. The columns are: ${header.join(', ')}.`);
      return [field, i];
    }),
  ) as Record<Field, number>;
  return rows.map(({ line, cells }) => {
    const amount = cells[at.amount] ?? '';
    const cents = parseCents(amount);
    if (cents === null) throw new CsvError(`Line ${line}: "${amount}" in column ${chosen.amount} is not an amount.`);
    const row = RowShape.safeParse({
      reference: cells[at.reference] ?? '',
      date: cells[at.date] ?? '',
      cents,
      status: cells[at.status] ?? '',
    });
    if (!row.success) throw new CsvError(`Line ${line}: column ${chosen.reference} is empty.`);
    return row.data;
  });
}

/** A cell that starts like a formula gets a quote mark, so a spreadsheet does not run it. */
const csvCell = (value: string) => {
  const safe = /^[=+\-@\t\r]/.test(value) && parseCents(value) === null ? `'${value}` : value;
  return /[",\n\r]/.test(safe) ? `"${safe.replaceAll('"', '""')}"` : safe;
};

export function findingsToCsv(findings: Finding[]): string {
  const lines = [['result', 'side', 'reference', 'date', 'amount', 'status']];
  for (const f of findings) {
    for (const [side, rows] of [['here', f.here], ['there', f.there]] as const) {
      for (const r of rows) lines.push([f.outcome, side, r.reference, r.date, formatCents(r.cents).replaceAll(',', ''), r.status]);
    }
  }
  return lines.map((l) => l.map(csvCell).join(',')).join('\n') + '\n';
}
