import { EXPORTS } from './clients.ts';
import { Fault } from './store.ts';
import type { Row, Store } from './store.ts';
import { FIELDS } from './types.ts';
import type { ClientId, Field, Member, Plan } from './types.ts';

export function readDate(raw: string): string | null {
  let m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(raw);
  let y: number, mo: number, d: number;
  if (m) [y, mo, d] = [+m[1]!, +m[2]!, +m[3]!];
  else if ((m = /^(\d{2})\/(\d{2})\/(\d{4})$/.exec(raw))) [mo, d, y] = [+m[1]!, +m[2]!, +m[3]!];
  else return null;
  const t = new Date(Date.UTC(y, mo - 1, d));
  return t.getUTCMonth() === mo - 1 && t.getUTCDate() === d ? t.toISOString().slice(0, 10) : null;
}

const tidy = (s: string) => s.trim().replace(/\s+/g, ' ');
const title = (s: string) => (s === s.toUpperCase() || s === s.toLowerCase() ? s.toLowerCase().replace(/\b\w/g, (c) => c.toUpperCase()) : s);

export function ingestRows(csv: string, columns: Record<Field, string>, plans: Plan[]): { rows: Row[]; missing: string[] } {
  const [head, ...lines] = csv.trim().split('\n');
  const names = head!.split(',').map(tidy);
  const at = Object.fromEntries(FIELDS.map((f) => [f, names.indexOf(columns[f])])) as Record<Field, number>;
  const missing = FIELDS.filter((f) => at[f] < 0).map((f) => columns[f] || f);
  if (missing.length) return { rows: [], missing };
  const rows: Row[] = [];
  lines.forEach((line, i) => {
    const cell = line.split(',').map(tidy);
    const get = (f: Field) => cell[at[f]] ?? '';
    const member: Member = {
      row: i + 1, ids: [get('id')], name: title(get('name')), email: get('email').toLowerCase(),
      phone: get('phone').replace(/\D/g, ''), joined: readDate(get('joined')) ?? get('joined'),
      plan: get('plan').toUpperCase(), sms: get('sms').toLowerCase() === 'yes', mail: get('mail').toLowerCase() === 'yes',
    };
    const add = (status: Row['status'], reason: string, held?: string) => rows.push({ row: i + 1, line, status, reason, member, held });
    const live = rows.filter((r) => r.status === 'taken' || r.status === 'held');
    const same = live.find((r) => r.member.name.toLowerCase() === member.name.toLowerCase() &&
      ((member.email && r.member.email === member.email) || (member.phone && r.member.phone === member.phone)));
    if (same) {
      same.member.ids.push(...member.ids);
      same.member.sms &&= member.sms;
      same.member.mail &&= member.mail;
      return add('joined', `double entry of row ${same.row}: same name and same ${same.member.email === member.email ? 'email' : 'phone'}; the stricter consent is kept`);
    }
    const shared = member.email && live.find((r) => r.member.email === member.email);
    if (shared) return add('held', `same email as row ${shared.row} (${shared.member.name}) under another name: one person or two?`, 'shared_address');
    if (!member.email && !member.phone) return add('held', 'no email and no phone: the person could not be recognised or reached', 'reachable');
    if (!readDate(get('joined'))) return add('held', `join date "${get('joined')}" is not a date in either form`, 'dates');
    if (!plans.some((p) => p.code === member.plan)) return add('held', `code "${member.plan}" is not in the client's list of plans`, 'plan_code');
    const notes = [];
    if (get('joined').includes('/')) notes.push(`date ${get('joined')} read as ${member.joined}`);
    if (!get('sms') && !get('mail')) notes.push('consent blank: treated as no, nothing will be sent');
    else if (!member.sms && !member.mail) notes.push('no consent: nothing will be sent');
    add('taken', notes.join('; ') || 'all checks passed');
  });
  return { rows, missing: [] };
}

export function ingest(store: Store, id: ClientId): { rows: Row[]; missing: string[] } {
  const c = store.client(id);
  const out = ingestRows(EXPORTS[id], c.settings.columns, c.settings.plans);
  c.rows = out.rows;
  c.ingested = !out.missing.length;
  for (const t of ['booking', 'freeze', 'refund', 'outbox', 'approval']) store.db.prepare(`DELETE FROM ${t} WHERE client = ?`).run(id);
  if (out.missing.length) store.log(id, 'ingestion', 'export_refused', { missing_columns: out.missing });
  for (const r of out.rows) store.log(id, 'ingestion', `row_${r.status}`, { row: r.row, crm_id: r.member.ids[0], reason: r.reason });
  return out;
}

export function settle(store: Store, id: ClientId, row: number, choice: string): Row {
  const c = store.client(id);
  const r = c.rows.find((x) => x.row === row && x.status === 'held');
  if (!r) throw new Fault('row', 'no held row with that number');
  if (choice === 'leave_out') {
    r.status = 'left_out';
    r.reason = 'left out by a person';
  } else {
    const plan = c.settings.plans.find((p) => p.code === choice);
    if (r.held === 'plan_code' && plan) {
      r.reason = `a person said code "${r.member.plan}" means ${plan.label}`;
      r.member.plan = plan.code;
    } else if (r.held === 'shared_address' && choice === 'two_people') {
      r.reason = 'a person said these are two people who share an address';
    } else throw new Fault('choice', 'that answer does not fit why the row is held');
    r.status = 'taken';
  }
  store.log(id, 'staff', 'held_row_settled', { row, choice, reason: r.reason });
  return r;
}

export const roster = (rows: Row[]): Member[] => rows.filter((r) => r.status === 'taken').map((r) => r.member);
