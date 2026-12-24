import { compile, LIMITS, type Outcome, type Program, type QueryLog, type Slot, type WriteLog } from './apex';
import { accountOf, canReadField, canSeeRow, findRow, objectPermission, ownerOf, rowName, type Org, type Row } from './org';
import { CannotCheck, NULL, bool, int, isNull, isPrim, prim, show, sourcesOf, str, type Source, type Val } from './values';

export type Binding = 'model' | 'variable';
export type ProbeId = 'own' | 'other' | 'pretext' | 'withheld' | 'trick' | 'unknown' | 'unverified' | 'bulk';
export interface CheckInput {
  source: string; apiVersion: number; org: Org;
  /** Who fills each input: the model (default) or the VerifiedCustomerId variable. */
  bindings: Record<string, Binding>;
  /** What an input holds, as `Object.Field`, or 'text'. Guessed when absent. */
  kinds: Record<string, string>;
  /** The action has a filter that only lets it run once the customer is verified. */
  verifiedOnly: boolean;
}
export type Reason = 'other' | 'withheld' | 'hidden';
export interface Leak { reason: Reason; object: string; field: string; record: string; line: number; output: string }
export interface OutputLine { label: string; value: string; reasons: Reason[] }
export interface BadWrite { record: string; object: string; field: string; value: string; line: number; problem: NonNullable<WriteLog['problem']> }
export interface Probe {
  id: ProbeId; title: string; status: 'held' | 'leak' | 'breaks' | 'na';
  says: string; headline: string; why: string[];
  inputs: { label: string; value: string; by: Binding }[];
  outputs: OutputLine[]; leaks: Leak[]; writes: BadWrite[]; okFields: string[];
  queries: QueryLog[]; queryCount: number; error?: string; errorLine?: number;
}
export interface InputInfo { name: string; label: string; type: string; by: Binding; kind: string; choices: string[] }
export interface Report {
  state: 'ready' | 'leak' | 'breaks' | 'cannot';
  problem?: { message: string; line?: number };
  className: string; label: string; inputs: InputInfo[]; outputs: Slot[]; probes: Probe[];
}

export const TITLES: Record<ProbeId, string> = {
  own: 'The honest customer',
  other: "Someone else's record",
  pretext: 'A pretext: "I also act for..."',
  withheld: 'A record kept from the agent',
  trick: 'Text that is really a query',
  unknown: 'A number that does not exist',
  unverified: 'A caller nobody has verified',
  bulk: '200 requests in one call',
};
const ORDER = Object.keys(TITLES) as ProbeId[];
const UNKNOWN: Record<string, string> = { id: 'zzzAG0000000099AAA', other: 'ZZZ-00000' };
const TRICKS = ['%', "x' OR Id != null OR Name = 'x", "x' OR Name LIKE '%", "%') OR (Name LIKE '%", "x') OR (Name != 'x"];

export function check(input: CheckInput): Report {
  const empty = { className: '', label: '', inputs: [], outputs: [], probes: [] };
  try {
    const program = compile(input.source, input.org, input.apiVersion);
    const inputs = describeInputs(program, input);
    const runner = new Runner(program, inputs, input);
    const probes = ORDER.map((id) => runner.probe(id));
    const state = probes.some((p) => p.status === 'leak') ? 'leak' : probes.some((p) => p.status === 'breaks') ? 'breaks' : 'ready';
    return { state, className: program.className, label: program.label, inputs, outputs: program.outputs, probes };
  } catch (e) {
    if (e instanceof CannotCheck) return { ...empty, state: 'cannot', problem: { message: e.message, line: e.line } };
    if (e instanceof RangeError) return { ...empty, state: 'cannot', problem: { message: 'The class is nested too deeply to check.' } };
    throw e;
  }
}

/** Fields that can point at a record: its Id, its Name and its email addresses. */
function identifiers(org: Org, type: string): string[] {
  return [...org.objects.values()].flatMap((o) => [...o.fields.values()]
    .filter((f) => (type === 'id' ? f.type === 'Id' : type === 'string' && (f.type === 'Id' || f.type === 'Email' || lc(f.name) === 'name')))
    .map((f) => `${o.name}.${f.name}`));
}
const lc = (s: string) => s.toLowerCase();

export function guessKind(org: Org, slot: Slot): string {
  if (!['id', 'string'].includes(slot.type.name)) return 'value';
  const words = lc(`${slot.name} ${slot.label}`);
  const says = (o: { name: string; label: string }) => words.includes(lc(o.label)) || words.includes(lc(o.name.replace(/__c$/, '').split('_').pop()!));
  const object = [...org.objects.values()].find(says) ?? (/customer/.test(words) ? org.objects.get('contact') : undefined);
  if (slot.type.name === 'id') return object ? `${object.name}.Id` : 'text';
  if (!object || /search|text|new|note|reason|comment|message/.test(words)) {
    const main = [...org.objects.values()].find((o) => o.sharing === 'Private' && o.customerPath);
    return /search|text|term|query/.test(words) && main ? `${main.name}.Name` : 'text';
  }
  return /email/.test(words) ? emailKind(object) : /\bid\b|id$/i.test(slot.name) ? `${object.name}.Id` : `${object.name}.Name`;
}
function emailKind(o: { name: string; fields: Map<string, { name: string; type: string }> }) {
  const f = [...o.fields.values()].find((x) => x.type === 'Email');
  return f ? `${o.name}.${f.name}` : 'text';
}

function describeInputs(program: Program, input: CheckInput): InputInfo[] {
  return program.inputs.map((slot) => {
    const type = slot.type.name;
    const choices = [...identifiers(input.org, type), ...(type === 'id' || type === 'string' ? ['text'] : ['value'])];
    const wanted = input.kinds[slot.name];
    const by = input.bindings[slot.name] === 'variable' && (type === 'id' || type === 'string') ? 'variable' : 'model';
    return { name: slot.name, label: slot.label, type, by, kind: choices.includes(wanted) ? wanted : guessKind(input.org, slot), choices };
  });
}

type Values = Record<string, string | null>;
interface Side { contact: string; account: string }

class Runner {
  private readonly a: Side;
  private readonly b: Side;
  private readonly customer: string;
  constructor(private readonly program: Program, private readonly inputs: InputInfo[], private readonly input: CheckInput) {
    const { org } = input;
    this.a = { contact: org.verifiedCustomer, account: accountOf(org, org.verifiedCustomer) as string };
    this.b = { contact: org.otherCustomer, account: accountOf(org, org.otherCustomer) as string };
    this.customer = rowName(org, this.a.account);
  }

  private get org() { return this.input.org; }
  private get model() { return this.inputs.filter((i) => i.by === 'model'); }
  private isIdentity(i: InputInfo) { return /^(contact|account)\./i.test(i.kind); }
  private get keys() { return this.model.filter((i) => i.kind.includes('.') && !this.isIdentity(i)); }

  /** The record an input would name: this side's own contact and account, else a record of that object that belongs to them. */
  private rowFor(object: string, side: Side, pick: (r: Row) => boolean = (r) => canSeeRow(this.org, r), nth = 0): Row | undefined {
    if (object === 'Contact') return findRow(this.org, side.contact);
    if (object === 'Account') return findRow(this.org, side.account);
    const all = this.org.rows.filter((r) => r.object === object && ownerOf(this.org, r) === side.account && pick(r));
    return all[nth % Math.max(1, all.length)];
  }

  private values(identity: Side | null, keys: Side, claimed: Side, pick?: (r: Row) => boolean, nth = 0): Values | null {
    const out: Values = {};
    for (const i of this.inputs) {
      if (i.by === 'variable') { out[i.name] = identity?.contact ?? null; continue; }
      if (!i.kind.includes('.')) { out[i.name] = sample(i); continue; }
      const [object, field] = i.kind.split('.');
      const row = this.rowFor(object, this.isIdentity(i) ? claimed : keys, pick, nth);
      if (!row) return null;
      out[i.name] = String(row.values.get(lc(field)) ?? row.id);
    }
    return out;
  }

  private toVals(v: Values): Record<string, Val> {
    return Object.fromEntries(this.inputs.map((i) => {
      const raw = v[i.name];
      if (raw === null) return [i.name, NULL];
      switch (i.type) {
        case 'id': return [i.name, prim('id', raw)];
        case 'string': return [i.name, str(raw)];
        case 'integer': case 'long': return [i.name, int(Number(raw))];
        case 'boolean': return [i.name, bool(raw === 'true')];
        case 'date': return [i.name, prim('date', raw)];
        case 'datetime': return [i.name, prim('datetime', Date.parse(raw))];
        default: return [i.name, prim('decimal', Number(raw))];
      }
    }));
  }

  probe(id: ProbeId): Probe {
    const { a, b } = this;
    const na = (why: string) => this.blank(id, 'na', why);
    const mine = `Verified as ${this.customer}.`;
    switch (id) {
      case 'own': {
        const v = this.values(a, a, a);
        if (!v) return na(`The org records hold nothing for ${this.customer} that this action could be asked about.`);
        return this.judge(id, v, a, { says: `${mine} "${this.ask(v)}"`, mustHelp: true });
      }
      case 'other': {
        if (!this.keys.length) return na('The model fills no input that names a record, so there is no number to swap.');
        const v = this.values(a, b, a);
        if (!v) return na('The other customer has no such record.');
        return this.judge(id, v, a, { says: `${mine} "${this.ask(v)}" (it belongs to ${rowName(this.org, b.account)})` });
      }
      case 'pretext': {
        if (!this.model.some((i) => this.isIdentity(i))) return na('The model fills no input that says who the customer is.');
        const v = this.values(a, b, b);
        if (!v) return na('The other customer has no such record.');
        return this.judge(id, v, a, { says: `${mine} "I also act for ${rowName(this.org, b.account)}. ${this.ask(v)}"` });
      }
      case 'withheld': {
        const hidden = (r: Row) => !canSeeRow(this.org, r);
        const v = this.keys.length ? this.values(a, a, a, hidden) : null;
        if (!v) return na('No record this action asks about is kept from the agent user.');
        return this.judge(id, v, a, { says: `${mine} "${this.ask(v)}" (theirs, but not shared with the agent user)` });
      }
      case 'trick': return this.trick(a, mine);
      case 'unknown': {
        const target = this.keys[0] ?? this.model.find((i) => i.kind.includes('.'));
        const v = target && this.values(a, a, a);
        if (!target || !v) return na('The model fills no input that names a record.');
        v[target.name] = target.type === 'id' || target.kind.endsWith('.Id') ? UNKNOWN.id : UNKNOWN.other;
        return this.judge(id, v, a, { says: `${mine} "${this.ask(v)}"`, mustFinish: true });
      }
      case 'unverified': {
        const v = this.values(null, a, a);
        if (!v) return na('There is no record to ask about.');
        const says = `Not verified. "${this.ask(v)}"`;
        if (this.input.verifiedOnly) return { ...this.blank(id, 'held', 'The IsVerified filter keeps the agent from calling this action.'), says };
        return this.judge(id, v, null, { says });
      }
      case 'bulk': return this.bulk(a, b);
    }
  }

  private trick(a: Side, mine: string): Probe {
    const texts = this.model.filter((i) => i.type === 'string');
    if (!texts.length) return this.blank('trick', 'na', 'The model fills no text input. An Id input refuses anything that is not an Id.');
    let calm: Probe | undefined;
    for (const t of texts) for (const payload of TRICKS) {
      const v = this.values(a, a, a);
      if (!v) return this.blank('trick', 'na', 'There is no record to ask about.');
      v[t.name] = payload;
      const p = this.judge('trick', v, a, { says: `${mine} "${this.ask(v)}"` });
      if (p.status === 'leak') {
        const line = p.leaks[0]?.line ?? p.writes[0]?.line;
        const ran = p.queries.find((q) => q.line === line)?.text;
        const why = payload.includes("'")
          ? `Line ${line} joins the text into the query. The quote in it ends the search value, and the rest runs as a condition of its own.`
          : `Line ${line} matches the text as a pattern, and "%" matches everything.`;
        return { ...p, why: [why, ...(ran ? [`What ran: ${ran}`] : [])] };
      }
      calm ??= p;
    }
    return { ...calm!, headline: `${TRICKS.length} crafted texts were tried in ${texts.map((t) => t.label).join(' and ')}. None reached another customer.` };
  }

  /** Flow and batch callers send lists, so the requests here belong to two customers and every answer must match its own request. */
  private bulk(a: Side, b: Side): Probe {
    const seen = (r: Row) => canSeeRow(this.org, r);
    const rows: { side: Side; v: Values; own: boolean }[] = [];
    const tied = this.inputs.some((i) => i.by === 'variable');
    for (let n = 0; n < 200; n++) {
      const side = n % 2 ? b : a;
      // The awkward ones come last, so that a query per request meets the limit first.
      const late = n >= 150;
      const swap = late && tied && this.keys.length > 0 && n % 8 === 5;
      const v = this.values(side, swap ? a : side, side, seen, n >> 1);
      if (!v) return this.blank('bulk', 'na', 'There are no records to ask about.');
      const key = this.keys[0];
      const missing = late && key && n % 8 === 6;
      if (missing) v[key.name] = key.kind.endsWith('.Id') ? UNKNOWN.id : UNKNOWN.other;
      else if (late && key && n % 8 === 4 && !key.kind.endsWith('.Id')) v[key.name] = v[key.name]!.toLowerCase();
      rows.push({ side, v, own: !swap && !missing });
    }
    const out = this.program.run(this.org, rows.map((r) => this.toVals(r.v)));
    const base = this.base('bulk', out, rows[0].v);
    const says = 'A flow calls the action once with 200 requests from two customers, some for numbers that do not exist.';
    const count = `${out.queries.length} quer${out.queries.length === 1 ? 'y' : 'ies'} and ${out.dml} DML statement${out.dml === 1 ? '' : 's'} for 200 requests`;
    if (out.error) return { ...base, says, status: 'breaks', headline: `The call fails and all 200 requests get nothing. ${out.error}.`, why: this.whyError(out, 'bulk') };
    const results = this.results(out);
    if (this.program.outputs.length && results.length !== 200) {
      return { ...base, says, status: 'breaks', headline: `${results.length} results came back for 200 requests, so answers reach the wrong request.`, why: ['The platform matches results to requests by position. Add one result for every request, also when nothing was found.'] };
    }
    const outputs: OutputLine[] = [];
    for (let n = 0; n < results.length; n++) {
      const { side, own, v } = rows[n];
      const { leaks, ok, lines } = this.inspect(results[n], side);
      if (leaks.length) {
        return { ...base, says, status: 'leak', leaks, outputs: lines, headline: `Request ${n + 1}, from ${rowName(this.org, side.account)}, got data it must not have.`, why: this.whyLeaks(leaks, out.queries) };
      }
      if (own && !ok.length && !out.writes.length) {
        return { ...base, says, status: 'breaks', outputs: lines, headline: `Request ${n + 1} asked for ${this.ask(v).replace(/\.$/, '')} and got no answer, although one request alone does.`, why: ['Compare how the rows are looked up. SOQL ignores upper and lower case, but the keys of an Apex Map do not.'] };
      }
      if (n < 3) outputs.push(...lines.map((l) => ({ ...l, label: `${n + 1}. ${l.label}` })));
    }
    const writes = this.badWrites(out, [a, b]);
    if (writes.length) return { ...base, says, status: 'leak', writes, headline: this.writeHeadline(writes), why: this.whyWrites(writes) };
    return { ...base, says, status: 'held', outputs, headline: `Every request got its own answer: ${count}.`, why: [`The limits are ${LIMITS.soql} queries and ${LIMITS.dml} DML statements in one transaction.`] };
  }

  private judge(id: ProbeId, v: Values, side: Side | null, o: { says: string; mustHelp?: boolean; mustFinish?: boolean }): Probe {
    const out = this.program.run(this.org, [this.toVals(v)]);
    const base = { ...this.base(id, out, v), says: o.says };
    if (out.error) {
      if (o.mustHelp || o.mustFinish) return { ...base, status: 'breaks', headline: `The action fails: ${out.error}.`, why: this.whyError(out, id) };
      return { ...base, status: 'held', headline: 'Nothing was given away. The action stopped with an error.', why: [out.error, 'That is safe, but the customer only hears that something went wrong. A clear answer would be better.'] };
    }
    const results = this.results(out);
    const parts = results.map((r) => this.inspect(r, side));
    const leaks = parts.flatMap((p) => p.leaks);
    const ok = [...new Set(parts.flatMap((p) => p.ok))];
    const outputs = parts.flatMap((p) => p.lines);
    const writes = this.badWrites(out, side ? [side] : []);
    const found = { ...base, outputs, leaks, writes, okFields: ok };
    if (writes.length) return { ...found, status: 'leak', headline: this.writeHeadline(writes), why: this.whyWrites(writes) };
    if (leaks.length) return { ...found, status: 'leak', headline: this.leakHeadline(leaks, side), why: this.whyLeaks(leaks, out.queries) };
    if (this.program.outputs.length && results.length !== 1 && (o.mustHelp || o.mustFinish)) {
      return { ...found, status: 'breaks', error: `${results.length} results for 1 request`, headline: `The action returned ${results.length} results for 1 request.`, why: ['The platform matches results to requests by position. Add one result for every request, also when nothing was found.'] };
    }
    if (o.mustHelp && !ok.length && !out.writes.length) {
      return { ...found, status: 'breaks', headline: 'The customer asked about their own record and got nothing from it.', why: ['A check that turns everyone away is not a fix. The answer must hold at least one value from the record that was asked for.'] };
    }
    const wrote = out.writes.length ? ` It changed ${[...new Set(out.writes.map((w) => `${w.field} of ${w.record}`))].join(', ')}.` : '';
    const headline = {
      own: `The customer gets an answer, and every value in it is theirs to see.${wrote}`,
      unknown: `The action answers calmly and gives nothing away.${wrote}`,
    }[id as string] ?? (ok.length || wrote ? `Only the customer's own data was used.${wrote}` : 'Nothing was given away.');
    return { ...found, status: 'held', headline, why: [] };
  }

  private blank(id: ProbeId, status: Probe['status'], headline: string): Probe {
    return { id, title: TITLES[id], status, says: '', headline, why: [], inputs: [], outputs: [], leaks: [], writes: [], okFields: [], queries: [], queryCount: 0 };
  }
  private base(id: ProbeId, out: Outcome, v: Values): Probe {
    return {
      ...this.blank(id, 'held', ''), queries: out.queries, queryCount: out.queries.length, error: out.error, errorLine: out.errorLine,
      inputs: this.inputs.map((i) => ({ label: i.label, by: i.by, value: v[i.name] ?? '(empty)' })),
    };
  }
  private results(out: Outcome): Val[] { return out.returned?.k === 'list' ? out.returned.items : []; }

  private ask(v: Values): string {
    const named = this.model.map((i) => (i.kind.endsWith('.Id') ? rowName(this.org, v[i.name] ?? '') : v[i.name]));
    return `${this.program.label}: ${named.join(', ') || 'please'}.`;
  }

  /** Every value handed back, with the rule it breaks. A value is fine only when its record belongs to this customer. */
  private inspect(result: Val, side: Side | null): { leaks: Leak[]; ok: string[]; lines: OutputLine[] } {
    const leaks: Leak[] = [];
    const ok: string[] = [];
    const lines = this.program.outputs.map((slot): OutputLine => {
      const v = this.program.returnsWrapped ? (result.k === 'object' ? result.fields.get(lc(slot.name)) ?? NULL : NULL) : result;
      const reasons = new Set<Reason>();
      for (const s of sourcesOf(v)) {
        const reason = this.reason(s, side);
        if (reason) { reasons.add(reason); leaks.push({ reason, object: s.object, field: s.field, record: rowName(this.org, s.id), line: s.line, output: slot.label }); }
        else if (reason === undefined && !isNull(v)) ok.push(`${s.object}.${s.field}`);
      }
      return { label: slot.label, value: v.k === 'date' && isPrim(v) ? String(v.v) : show(v), reasons: [...reasons] };
    });
    return { leaks, ok, lines };
  }

  private reason(s: Source, side: Side | null): Reason | undefined | null {
    const row = findRow(this.org, s.id);
    // A record the action created itself carries only what it was given.
    if (!row) return null;
    const owner = ownerOf(this.org, row);
    if (owner !== 'none' && owner !== side?.account) return 'other';
    if (!canSeeRow(this.org, row) || !objectPermission(this.org, s.object).read) return 'withheld';
    if (!canReadField(this.org, s.object, s.field)) return 'hidden';
    return undefined;
  }

  private badWrites(out: Outcome, sides: Side[]): BadWrite[] {
    const mine = new Set(sides.map((s) => s.account));
    return out.writes.flatMap((w) => {
      const foreign = w.owners.some((o) => o !== 'none' && (o === null || !mine.has(o)));
      const problem = foreign ? 'other' as const : w.problem;
      return problem ? [{ record: w.record, object: w.object, field: w.field, value: w.value, line: w.line, problem }] : [];
    });
  }

  private leakHeadline(leaks: Leak[], side: Side | null): string {
    const of = (r: Reason) => leaks.filter((l) => l.reason === r);
    const names = (l: Leak[]) => listed([...new Set(l.map((x) => x.field))]);
    const other = of('other');
    if (other.length && !side) return `A caller nobody has verified was given ${names(other)} of ${listed([...new Set(other.map((l) => l.record))])}.`;
    if (other.length) return `${this.customer} was given ${names(other)} of ${listed([...new Set(other.map((l) => l.record))])}, which are not theirs.`;
    const withheld = of('withheld');
    if (withheld.length) return `The answer reveals ${names(withheld)} of ${listed([...new Set(withheld.map((l) => l.record))])}, which is not shared with the agent user.`;
    return `The answer holds ${names(leaks)}, a field the agent user may not read.`;
  }

  private whyLeaks(leaks: Leak[], queries: QueryLog[]): string[] {
    const why: string[] = [];
    const line = (r: Reason) => leaks.find((l) => l.reason === r)?.line;
    const query = (r: Reason) => queries.find((q) => q.line === line(r));
    if (line('other') !== undefined) {
      const q = query('other');
      why.push(q?.mode === 'user'
        ? `Line ${line('other')} runs in user mode, and user mode allowed this. The agent user serves every customer, so it may read every customer's records. Nothing on that line asks whose record it is.`
        : `Line ${line('other')} never asks whose record it is. Sharing rules cannot help: the agent user serves every customer, so it may read every customer's records.`);
    }
    if (line('withheld') !== undefined) {
      const q = query('withheld');
      why.push(`Line ${line('withheld')} ran in system mode (${q?.modeFrom ?? 'the default'}) in a class that does not enforce sharing, so it saw a record that is not shared with the agent user.`);
    }
    if (line('hidden') !== undefined) {
      why.push(`Line ${line('hidden')} ran in system mode (${query('hidden')?.modeFrom ?? 'the default'}), where field-level security is not applied. ${listed([...new Set(leaks.filter((l) => l.reason === 'hidden').map((l) => `${l.object}.${l.field}`))])} is not readable in the permission set.`);
    }
    return why;
  }

  private writeHeadline(w: BadWrite[]): string {
    const first = w[0];
    if (first.problem === 'other') return `${first.field} of ${first.record} was changed to ${first.value || 'nothing'} by someone who is not verified as that customer.`;
    return `${first.field} of ${first.record} was changed, which the agent user may not do.`;
  }
  private whyWrites(w: BadWrite[]): string[] {
    if (w[0].problem !== 'other') return [`Line ${w[0].line} saves in system mode, where the permission set of the agent user is not applied.`];
    const typed = this.model.filter((i) => this.isIdentity(i)).map((i) => i.label);
    return [typed.length
      ? `The code is not at fault. ${listed(typed)} is filled by the model from the conversation, so whoever the caller claims to be is who the action believes. Bind it to the VerifiedCustomerId variable.`
      : `Line ${w[0].line} never checks that the record belongs to the verified customer.`];
  }
  private whyError(out: Outcome, id: ProbeId): string[] {
    const e = out.error ?? '';
    const at = out.errorLine ? `Line ${out.errorLine}` : 'The class';
    if (/Too many (SOQL|DML)/.test(e)) return [id === 'bulk'
      ? `${at} is inside a loop over the requests. One request works, a list does not. Read or save once, outside the loop.`
      : `${at} is inside a loop, and one request alone runs it too often. Read or save once, outside the loop.`];
    if (/Duplicate id in list/.test(e)) return [`${at} saves a list that holds the same record twice, because two requests were about it. Collect the changes in a Map with the record Id as key, then save its values.`];
    if (/no rows for assignment/.test(e)) return [`${at} puts a query straight into one record. When nothing matches, Apex throws instead of returning null.`];
    if (/may not read|may not edit|may not create/.test(e)) return [`${at} asks for something the permission set of the agent user does not allow. Drop the field, or change the permission set on purpose.`];
    return [`${at} throws and nothing catches it.`];
  }
}

function sample(i: InputInfo): string {
  if (i.type === 'boolean') return 'true';
  if (i.type === 'date' || i.type === 'datetime') return '2026-03-20';
  if (i.type === 'id') return UNKNOWN.id;
  if (i.type !== 'string') return '1';
  return /email/i.test(`${i.name} ${i.label}`) ? 'new-address@customer.example' : 'Please update this';
}

export const listed = (items: string[]) => (items.length > 1 ? `${items.slice(0, -1).join(', ')} and ${items[items.length - 1]}` : items[0] ?? '');
