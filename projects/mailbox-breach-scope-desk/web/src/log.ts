import { norm, readCsv } from './csv';

export type Event = {
  time: number;
  op: string;
  user: string;
  ip: string;
  session: string;
  device: string;
  client: string;
} & (
  | { kind: 'signin' }
  | { kind: 'bind'; ids: string[]; throttled: boolean }
  | { kind: 'sync'; folder: string; throttled: boolean }
  | { kind: 'rule'; name: string; to: string; words: string[]; otherLimits: string[] }
  | { kind: 'ruleOff'; name: string }
  | { kind: 'other' }
);

export interface Mail {
  id: string;
  folder: string;
  received: number;
  subject: string;
  /** Empty for the organization's own patients, else the health plan the data is held for. */
  heldFor: string;
  people: string[];
  data: string[];
  locked: boolean;
  passwordIn: string;
}

export type Read<T> = { ok: true; value: T; notes: string[] } | { ok: false; errors: string[] };

type Json = Record<string, unknown>;
const text = (v: unknown) => (typeof v === 'string' ? v : typeof v === 'number' || typeof v === 'boolean' ? String(v) : '');
const list = (v: unknown): Json[] => (Array.isArray(v) ? v.filter((x) => x && typeof x === 'object') : []);
const named = (v: unknown, name: string) => text(list(v).find((x) => text(x.Name).toLowerCase() === name.toLowerCase())?.Value);

export const folderName = (s: string) => s.trim().replace(/\\/g, '/').replace(/^\/+|\/+$/g, '').toLowerCase();
export const mailId = (s: string) => s.trim().replace(/^<|>$/g, '').toLowerCase();

/** Audit times are UTC and usually written without a zone. */
export function utc(s: string): number {
  const t = s.trim();
  // Other orders, such as 12/9/2026, would be read in the time zone of the browser.
  const m = /^(\d{4}-\d\d-\d\d)[T ](\d\d:\d\d(?::\d\d(?:\.\d+)?)?)(Z|[+-]\d\d:\d\d)?$/i.exec(t);
  return m ? Date.parse(`${m[1]}T${m[2]}${m[3] ?? 'Z'}`) : NaN;
}

export function cleanIp(s: string): string {
  const v6 = /^\[(.+)\](:\d+)?$/.exec(s.trim());
  if (v6) return v6[1]!;
  return s.trim().replace(/^(\d+\.\d+\.\d+\.\d+):\d+$/, '$1');
}

export function readLog(csv: string): Read<Event[]> {
  const t = readCsv(csv);
  if (!t.ok) return { ok: false, errors: [`Audit log: ${t.error}`] };
  if (!('auditdata' in t.rows[0]!.cells)) return { ok: false, errors: ['Audit log: there is no AuditData column. Export the full results from the audit search, not the summary.'] };
  const errors: string[] = [];
  const out: Event[] = [];
  const seen = new Set<string>();
  for (const { line, cells } of t.rows) {
    let d: Json;
    try {
      d = JSON.parse(cells.auditdata!) as Json;
      if (!d || typeof d !== 'object') throw new Error();
    } catch {
      errors.push(`Audit log, line ${line}: AuditData is not complete JSON. Spreadsheets cut long cells; load the file as it was exported.`);
      continue;
    }
    const id = text(d.Id);
    if (id && seen.has(id)) continue;
    if (id) seen.add(id);
    const time = utc(text(d.CreationTime) || cells.creationdate || '');
    if (Number.isNaN(time)) { errors.push(`Audit log, line ${line}: no readable CreationTime.`); continue; }
    const op = text(d.Operation) || cells.operations || cells.operation || '';
    const context = (d.AppAccessContext ?? {}) as Json;
    const base = {
      time, op,
      user: (text(d.MailboxOwnerUPN) || text(d.UserId) || cells.userids || '').toLowerCase(),
      ip: cleanIp(text(d.ClientIPAddress) || text(d.ClientIP) || text(d.ActorIpAddress)) || 'no address',
      session: text(d.SessionId) || text(context.AADSessionId) || named(d.DeviceProperties, 'SessionId'),
      device: named(d.DeviceProperties, 'Id'),
      client: text(d.ClientInfoString) || named(d.DeviceProperties, 'OS') || named(d.ExtendedProperties, 'UserAgent'),
    };
    const params = d.Parameters;
    if (op === 'UserLoggedIn') out.push({ ...base, kind: 'signin' });
    else if (op === 'MailItemsAccessed') {
      const throttled = named(d.OperationProperties, 'IsThrottled').toLowerCase() === 'true';
      if (named(d.OperationProperties, 'MailAccessType').toLowerCase() === 'sync') {
        const parent = ((d.Item as Json)?.ParentFolder ?? {}) as Json;
        const folder = text(parent.Path) || text(list(d.Folders)[0]?.Path);
        if (!folder) { errors.push(`Audit log, line ${line}: a Sync record names no folder.`); continue; }
        out.push({ ...base, kind: 'sync', folder: folderName(folder), throttled });
      } else {
        // A record that names no message is still an opened message, so it goes to the ones missing from the mail list.
        const none = `no message id, audit record ${id.toLowerCase() || `on line ${line}`}`;
        const items = list(d.Folders).flatMap((f) => list(f.FolderItems));
        const ids = [...new Set(items.length ? items.map((x) => mailId(text(x.InternetMessageId)) || none) : [none])];
        out.push({ ...base, kind: 'bind', ids, throttled });
      }
    } else if (['New-InboxRule', 'Set-InboxRule'].includes(op)) {
      const to = ['ForwardTo', 'ForwardAsAttachmentTo', 'RedirectTo'].map((n) => named(params, n)).filter(Boolean).join('; ');
      const name = named(params, 'Name') || named(params, 'Identity');
      const known = ['SubjectContainsWords', 'Name', 'Identity', 'ForwardTo', 'ForwardAsAttachmentTo', 'RedirectTo', 'DeleteMessage', 'MarkAsRead', 'MoveToFolder', 'StopProcessingRules', 'Force', 'AlwaysDeleteOutlookRulesBlob', 'Mailbox', 'Priority', 'Enabled'];
      const otherLimits = list(params).map((x) => text(x.Name)).filter((n) => n && !known.includes(n));
      if (to) out.push({ ...base, kind: 'rule', name, to, words: named(params, 'SubjectContainsWords').split(/[;,]/).map((w) => w.trim().toLowerCase()).filter(Boolean), otherLimits });
      else out.push({ ...base, kind: 'other' });
    } else if (op === 'UpdateInboxRules') {
      // Outlook writes its rules in a format of its own: the conditions are not read, so what the rule sent on stays in doubt.
      const actions = JSON.stringify(d.OperationProperties ?? '');
      if (/forward|redirect/i.test(actions) || !named(d.OperationProperties, 'RuleActions')) {
        out.push({ ...base, kind: 'rule', name: named(d.OperationProperties, 'RuleName') || 'set in Outlook', to: 'an address this desk cannot read', words: [], otherLimits: ['conditions in the format of Outlook'] });
      } else out.push({ ...base, kind: 'other' });
    } else if (op === 'Set-Mailbox' && (named(params, 'ForwardingSmtpAddress') || named(params, 'ForwardingAddress'))) {
      out.push({ ...base, kind: 'rule', name: 'mailbox forwarding', to: named(params, 'ForwardingSmtpAddress') || named(params, 'ForwardingAddress'), words: [], otherLimits: [] });
    } else if (op === 'Set-Mailbox' && list(params).some((x) => /^Forwarding(Smtp)?Address$/i.test(text(x.Name)))) {
      out.push({ ...base, kind: 'ruleOff', name: 'mailbox forwarding' });
    } else if (['Remove-InboxRule', 'Disable-InboxRule'].includes(op)) {
      // The Identity can carry the mailbox in front of the rule's name.
      out.push({ ...base, kind: 'ruleOff', name: (named(params, 'Identity') || named(params, 'Name')).split('\\').pop()! });
    } else out.push({ ...base, kind: 'other' });
  }
  if (errors.length) return { ok: false, errors };
  const users = [...new Set(out.map((e) => e.user).filter(Boolean))];
  if (users.length > 1) return { ok: false, errors: [`Audit log: it covers ${users.length} mailboxes (${users.slice(0, 3).join(', ')}). Load one mailbox at a time, so people are not mixed up.`] };
  const notes = t.rows.length - out.length > 0 ? [`${t.rows.length - out.length} repeated audit records were left out.`] : [];
  if (!out.some((e) => e.kind === 'bind' || e.kind === 'sync')) notes.push('The log holds no MailItemsAccessed records. Without them it cannot show which mail was opened.');
  return { ok: true, value: out.sort((a, b) => a.time - b.time), notes };
}

export const MAX_PEOPLE = 200_000;
const MAX_NAMED = 1_000_000;
export const DATA_WORDS = ['name', 'dob', 'address', 'phone', 'email', 'ssn', 'medical', 'diagnosis', 'medication', 'insurance', 'license', 'bank', 'biometric', 'genetic', 'login'];

/** "M1001; M1005..M1010" names seven people. */
export function people(cell: string): string[] | null {
  const out: string[] = [];
  for (const p of cell.split(/[;\s]+/).filter(Boolean)) {
    const r = /^([A-Za-z-]*)(\d+)\.\.([A-Za-z-]*)(\d+)$/.exec(p);
    if (!r) { out.push(p.toUpperCase()); continue; }
    const [from, to] = [Number(r[2]), Number(r[4])];
    if (r[1] !== r[3] || to < from || to - from > MAX_PEOPLE) return null;
    for (let n = from; n <= to; n++) out.push((r[1]! + String(n).padStart(r[2]!.length, '0')).toUpperCase());
  }
  return [...new Set(out)];
}

const MAIL_COLUMNS = { message_id: 'messageid', folder: 'folder', received: 'received', subject: 'subject', held_for: 'heldfor', people: 'people', data: 'data', locked: 'locked', password_in: 'passwordin' };

export function readMail(csv: string): Read<Mail[]> {
  const t = readCsv(csv);
  if (!t.ok) return { ok: false, errors: [`Mail list: ${t.error}`] };
  const missing = Object.entries(MAIL_COLUMNS).filter(([, k]) => !(k in t.rows[0]!.cells)).map(([n]) => n);
  if (missing.length) return { ok: false, errors: [`Mail list: missing columns ${missing.join(', ')}.`] };
  const errors: string[] = [];
  const out: Mail[] = [];
  const ids = new Set<string>();
  let total = 0;
  for (const { line, cells } of t.rows) {
    const c = (k: keyof typeof MAIL_COLUMNS) => cells[MAIL_COLUMNS[k]] ?? '';
    const id = mailId(c('message_id'));
    const received = utc(c('received'));
    const who = people(c('people'));
    total += who?.length ?? 0;
    if (total > MAX_NAMED) return { ok: false, errors: [`Mail list, line ${line}: the list names people more than ${MAX_NAMED.toLocaleString('en-US')} times. Split it into smaller cases.`] };
    const data = c('data').toLowerCase().split(/[;,]/).map((x) => x.trim()).filter(Boolean);
    const odd = data.find((x) => !DATA_WORDS.includes(x));
    if (!id) errors.push(`Mail list, line ${line}: message_id is empty.`);
    else if (ids.has(id)) errors.push(`Mail list, line ${line}: message_id is listed twice.`);
    if (Number.isNaN(received)) errors.push(`Mail list, line ${line}: received "${c('received').slice(0, 30)}" is not a date. Use 2026-12-09 17:42, in UTC.`);
    if (!who) errors.push(`Mail list, line ${line}: people "${c('people').slice(0, 30)}" has a range that cannot be read.`);
    if (!c('folder')) errors.push(`Mail list, line ${line}: folder is empty.`);
    if (!/^(yes|no|)$/i.test(c('locked'))) errors.push(`Mail list, line ${line}: locked must be yes or no.`);
    if (odd) errors.push(`Mail list, line ${line}: data "${odd.slice(0, 30)}" is not a word this desk knows. Use ${DATA_WORDS.join(', ')}.`);
    if (who?.length && !data.length) errors.push(`Mail list, line ${line}: data is empty, but the message names people.`);
    ids.add(id);
    out.push({
      id, folder: folderName(c('folder')), received, subject: c('subject'), heldFor: c('held_for'), people: who ?? [],
      data, locked: /^yes$/i.test(c('locked')), passwordIn: mailId(c('password_in')),
    });
  }
  for (const m of out) if (m.passwordIn && !ids.has(m.passwordIn)) errors.push(`Mail list: the password_in of "${m.subject.slice(0, 40)}" is not in the list.`);
  return errors.length ? { ok: false, errors } : { ok: true, value: out, notes: [] };
}

export interface Contract { name: string; hours: number }

export function readContracts(src: string): Read<Contract[]> {
  const out: Contract[] = [];
  const errors: string[] = [];
  src.split('\n').forEach((raw, i) => {
    if (!raw.trim()) return;
    const m = /^(.+?)[,\t]\s*(\d+(?:\.\d+)?)\s*(hours?|h|days?|d)?\s*$/i.exec(raw.trim());
    if (!m || Number(m[2]) <= 0) errors.push(`Contracts, line ${i + 1}: write the name, a comma and the hours, for example "Bayline Health Plan, 24 hours".`);
    else out.push({ name: m[1]!.trim(), hours: Number(m[2]) * (/^d/i.test(m[3] ?? '') ? 24 : 1) });
  });
  const twice = out.find((c, i) => out.findIndex((x) => norm(x.name) === norm(c.name)) !== i);
  if (twice) errors.push(`Contracts: ${twice.name} is listed twice.`);
  return errors.length ? { ok: false, errors } : { ok: true, value: out, notes: [] };
}
