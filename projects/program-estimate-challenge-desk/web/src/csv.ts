import { usd } from './note';
import type { ContractType, Program, Work } from './rules';

export const COLUMNS = [
  'program', 'manager', 'type', 'signed_value', 'fee', 'allotted', 'billed', 'profit_booked', 'quarter_plan', 'burn_month',
  'work', 'authority', 'units', 'accepted', 'in_progress', 'spent', 'to_go', 'units_last', 'spent_last', 'change_value', 'stop_cost',
] as const;
type Column = (typeof COLUMNS)[number];
const PROGRAM_NUMBERS = ['signed_value', 'fee', 'allotted', 'billed', 'profit_booked', 'quarter_plan', 'burn_month'] as const;
const WORK_NUMBERS = ['units', 'accepted', 'in_progress', 'spent', 'to_go', 'units_last', 'spent_last', 'change_value', 'stop_cost'] as const;
const MAY_BE_NEGATIVE = new Set<string>(['profit_booked', 'quarter_plan']);
export const MAX_ROWS = 500;
const MAX_NUMBER = 1e11;

function split(text: string, sep: string): { cells: string[]; line: number }[] {
  const rows: { cells: string[]; line: number }[] = [];
  let cells: string[] = [];
  let cell = '';
  let quoted = false;
  let line = 1;
  let start = 1;
  const endRow = () => {
    cells.push(cell);
    if (cells.some((c) => c.trim())) rows.push({ cells: cells.map((c) => c.trim()), line: start });
    cells = [];
    cell = '';
  };
  for (let i = 0; i < text.length; i++) {
    const ch = text[i]!;
    if (ch === '\n') line++;
    if (quoted) {
      if (ch === '"' && text[i + 1] === '"') { cell += '"'; i++; }
      else if (ch === '"') quoted = false;
      else cell += ch;
    } else if (ch === '"' && !cell.trim()) { quoted = true; cell = ''; }
    else if (ch === sep) { cells.push(cell); cell = ''; }
    else if (ch === '\n') { endRow(); start = line; }
    else if (ch !== '\r') cell += ch;
  }
  endRow();
  return rows;
}

/** Four decimals at most, so that a figure is written back the way it can be read again. */
export function money(raw: string): number {
  const s = raw.replace(/[$,\s]/g, '');
  if (!s) return 0;
  const m = /^\((.+)\)$/.exec(s);
  const v = m ? '-' + m[1] : s;
  return /^-?\d+(\.\d+)?$/.test(v) ? Math.round(Number(v) * 1e4) / 1e4 : NaN;
}

export type Parsed = { ok: true; programs: Program[] } | { ok: false; errors: string[] };

/** Reads a table pasted from a spreadsheet or a .csv file. Any fault rejects the whole table. */
export function parse(input: string): Parsed {
  const text = input.replace(/^\uFEFF/, '');
  const first = text.trimStart().split('\n')[0] ?? '';
  const rows = split(text, first.includes('\t') ? '\t' : first.includes(';') && !first.includes(',') ? ';' : ',');
  if (!rows.length) return { ok: false, errors: ['The table is empty.'] };
  const head = rows[0]!.cells.map((c) => c.toLowerCase().replace(/[\s-]+/g, '_'));
  const missing = COLUMNS.filter((c) => !head.includes(c));
  if (missing.length) return { ok: false, errors: [`The first line must name the columns. Missing: ${missing.join(', ')}.`] };
  if (rows.length === 1) return { ok: false, errors: ['There are column names but no rows under them.'] };
  if (rows.length - 1 > MAX_ROWS) return { ok: false, errors: [`${rows.length - 1} rows; the desk takes at most ${MAX_ROWS}.`] };

  const errors: string[] = [];
  const programs = new Map<string, { p: Program; line: number; raw: Record<string, string | number> }>();
  for (const { cells, line } of rows.slice(1)) {
    const at = (c: Column) => cells[head.indexOf(c)] ?? '';
    const bad = (why: string) => errors.push(`Line ${line}: ${why}`);
    const num: Record<string, number> = {};
    for (const c of [...PROGRAM_NUMBERS, ...WORK_NUMBERS]) {
      const v = money(at(c));
      if (Number.isNaN(v)) bad(`${c} "${at(c).slice(0, 30)}" is not a number.`);
      else if (v < 0 && !MAY_BE_NEGATIVE.has(c)) bad(`${c} cannot be below zero.`);
      else if (Math.abs(v) > MAX_NUMBER) bad(`${c} is too large.`);
      num[c] = Number.isNaN(v) ? 0 : v;
    }
    const n = (c: string) => num[c]!;
    const name = at('program').slice(0, 80);
    const workName = at('work').slice(0, 80);
    if (!name) bad('program is empty.');
    if (!workName) bad('work is empty.');
    const type = at('type').toUpperCase().replace(/^TM$|^T AND M$/, 'T&M');
    if (!['FFP', 'T&M', 'CPFF'].includes(type)) bad(`type "${at('type').slice(0, 30)}" must be FFP, T&M or CPFF.`);
    const authority = at('authority').toLowerCase() || 'signed';
    if (authority !== 'signed' && authority !== 'unsigned') bad(`authority "${authority.slice(0, 30)}" must be signed or unsigned.`);
    if (n('signed_value') <= 0) bad('signed_value must be above zero.');
    if (type === 'T&M' && n('billed') <= 0 && n('spent') > 0) bad('a T&M program needs billed, the amount billed to date.');
    if (type === 'CPFF' && n('fee') <= 0) bad('a CPFF program needs fee, the fixed fee.');
    if (authority === 'signed' && n('units') <= 0) bad('signed work needs units, the number planned.');
    if (n('accepted') + n('in_progress') > n('units') && authority === 'signed') bad('accepted plus in_progress is more than units.');
    if (n('units_last') > n('accepted') + n('in_progress') / 2) bad('units_last is more than the units earned by now.');
    if (n('spent_last') > n('spent')) bad('spent_last is more than spent.');

    const raw: Record<string, string | number> = { manager: at('manager'), type };
    for (const c of PROGRAM_NUMBERS) raw[c] = n(c);
    let entry = programs.get(name);
    if (!entry) {
      entry = {
        line, raw,
        p: {
          id: `p${programs.size + 1}`, name, manager: at('manager').slice(0, 60) || 'No manager named', type: type as ContractType,
          signedValue: n('signed_value'), fee: n('fee'), allotted: n('allotted'), billed: n('billed'),
          profitBooked: n('profit_booked'), quarterPlan: n('quarter_plan'), burnMonth: n('burn_month'), work: [],
        },
      };
      programs.set(name, entry);
    } else {
      for (const c of Object.keys(raw)) {
        if (raw[c] !== entry.raw[c]) bad(`${c} for "${name}" differs from line ${entry.line}.`);
      }
    }
    if (entry.p.work.some((w) => w.name === workName)) bad(`"${workName}" is listed twice for "${name}".`);
    entry.p.work.push({
      id: `w${entry.p.work.length + 1}`, name: workName, authority: authority as Work['authority'], units: n('units'),
      accepted: n('accepted'), inProgress: n('in_progress'), spent: n('spent'), toGo: n('to_go'), unitsLast: n('units_last'),
      spentLast: n('spent_last'), changeValue: n('change_value'), stopCost: n('stop_cost'),
    });
  }
  return errors.length ? { ok: false, errors } : { ok: true, programs: [...programs.values()].map((e) => e.p) };
}

const quote = (s: string) => (/[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s);

export function toCsv(programs: Program[]): string {
  const rows = programs.flatMap((p) =>
    p.work.map((w) => [
      quote(p.name), quote(p.manager), p.type, p.signedValue, p.fee, p.allotted, p.billed, p.profitBooked, p.quarterPlan, p.burnMonth,
      quote(w.name), w.authority, w.units, w.accepted, w.inProgress, w.spent, w.toGo, w.unitsLast, w.spentLast, w.changeValue, w.stopCost,
    ].join(',')),
  );
  return [COLUMNS.join(','), ...rows].join('\n') + '\n';
}

export type EditField = 'units' | 'accepted' | 'inProgress' | 'spent' | 'toGo';

/** Why a typed figure cannot be used, or ''. Ends with the reader itself: what it refuses would be lost on reload. */
export function editFault(p: Program, w: Work, field: EditField, typed: string): string {
  const v = money(typed);
  if (!typed.trim() || Number.isNaN(v)) return 'Not a number';
  if (v < 0) return 'Must not be below zero';
  if (field === 'units' && v === 0) return 'Must be above zero';
  const next = { ...w, [field]: v };
  if (w.authority === 'signed') {
    if (next.accepted + next.inProgress > next.units) return 'More than planned';
    if (next.accepted + next.inProgress / 2 < next.unitsLast) return `${next.unitsLast} were earned by last close`;
  }
  if (next.spent < next.spentLast) return `${usd(next.spentLast)} was spent by last close`;
  const r = parse(toCsv([{ ...p, work: p.work.map((x) => (x.id === w.id ? next : x)) }]));
  const why = r.ok ? '' : r.errors[0]!.replace(/^Line \d+: (\w+ is (?=too large))?/, '');
  return why && why[0]!.toUpperCase() + why.slice(1);
}
