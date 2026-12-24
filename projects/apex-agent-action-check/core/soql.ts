import {
  BoundExpressionContext, ConditionalExpressionContext, FieldExpressionContext, LogicalExpressionContext, QueryContext,
  SubQueryContext, ValueContext, WhereClauseContext, WhereConditionalExpressionContext, WhereLogicalExpressionContext,
  type ExpressionContext, type LimitClauseContext, type OffsetClauseContext, type OrderByClauseContext,
} from '@apexdevtools/apex-parser';
import { canReadField, canSeeRow, findRow, objectPermission, toPrim, type FieldDef, type ObjectDef, type Org, type Row } from './org';
import { NULL, Thrown, isPrim, list, type ListV, type Prim, type Rec, type Source, type Val } from './values';

export type Bind<F> = (frame: F) => Val;
interface Path { object: ObjectDef; steps: { lookup: FieldDef; target: ObjectDef }[]; field: FieldDef; text: string }
type Test<F> = (row: Row, run: Run<F>) => boolean;
interface Condition<F> { test: Test<F>; paths: Path[] }

export interface Plan<F> {
  object: ObjectDef; paths: Path[]; children: { name: string; via: FieldDef; plan: Plan<F> }[]; count: boolean;
  where?: Condition<F>; subPlans: Plan<F>[]; mode?: 'user' | 'system' | 'enforced';
  order: { path: Path; desc: boolean; nullsLast: boolean }[];
  limit?: Bind<F>; offset?: Bind<F>; line: number;
}
export interface Access { user: boolean; sharing: boolean; enforced: boolean }
interface Run<F> { org: Org; frame: F; access: Access; cache: Map<unknown, unknown>; tick(): void }
type Fail = (message: string, line: number) => never;

export interface PlanInput<F> { org: Org; bind: (e: ExpressionContext) => Bind<F>; fail: Fail; line?: number }

export function planQuery<F>(q: QueryContext | SubQueryContext, input: PlanInput<F>, from?: ObjectDef): Plan<F> {
  const { org, bind } = input;
  const line = input.line ?? q.start.line;
  const fail = (m: string): never => input.fail(m, line);
  const isQuery = q instanceof QueryContext;
  if (isQuery && (q.groupByClause() || q.usingScope() || q.allRowsClause() || q.setOptionsClause())) fail('GROUP BY, USING SCOPE and ALL ROWS are not run by this checker.');

  const names = q.fromNameList().fieldName_list();
  if (names.length !== 1 || q.fromNameList().soqlId_list().length) fail('Only one object without an alias can be queried here.');
  const object: ObjectDef = from ?? org.objects.get(names[0].getText().toLowerCase()) ?? fail(`The object ${names[0].getText()} is not in the org records.`);

  const path = (text: string): Path => {
    const parts = text.split('.');
    if (parts.length > 1 && parts[0].toLowerCase() === object.name.toLowerCase()) parts.shift();
    let at = object;
    const steps: Path['steps'] = [];
    for (const part of parts.slice(0, -1)) {
      const lookup = [...at.fields.values()].find((f) => f.relationship?.toLowerCase() === part.toLowerCase());
      if (!lookup) return fail(`${at.name} has no relationship ${part}.`);
      at = org.objects.get(lookup.target!.toLowerCase())!;
      steps.push({ lookup, target: at });
    }
    const field = at.fields.get(parts[parts.length - 1].toLowerCase());
    if (!field) return fail(`No such column '${parts[parts.length - 1]}' on ${at.name}.`);
    return { object, steps, field, text };
  };

  const plan: Plan<F> = { object, paths: [], children: [], count: false, subPlans: [], order: [], line };
  const entries = isQuery ? q.selectList().selectEntry_list() : q.subFieldList().subFieldEntry_list();
  for (const entry of entries) {
    const sub = entry.subQuery();
    const fn = entry.soqlFunction();
    if (sub) {
      const name = sub.fromNameList().getText();
      const owner = [...org.objects.values()].flatMap((o) => [...o.fields.values()].map((f) => ({ o, f })))
        .find(({ o, f }) => f.target?.toLowerCase() === object.name.toLowerCase() && (f.childName ?? `${o.name}s`).toLowerCase() === name.toLowerCase());
      if (!owner) { fail(`${object.name} has no child relationship ${name}.`); continue; }
      plan.children.push({ name, via: owner.f, plan: planQuery(sub, input, owner.o) });
    } else if (fn) {
      if (fn.getText().toUpperCase() !== 'COUNT()' || entries.length > 1) fail(`${fn.getText()} is not run by this checker.`);
      plan.count = true;
    } else if (entry.fieldName() && !entry.soqlId()) plan.paths.push(path(entry.fieldName().getText()));
    else fail(`${entry.getText()} is not run by this checker.`);
  }

  const value = (v: ValueContext): ((run: Run<F>) => Val[]) => {
    const once = (make: (run: Run<F>) => Val[]) => (run: Run<F>) => {
      if (!run.cache.has(v)) run.cache.set(v, make(run));
      return run.cache.get(v) as Val[];
    };
    const bound = v.boundExpression();
    if (bound) { const b = bind(bound.expression()); return once((run) => spread(b(run.frame))); }
    if (v.subQuery()) {
      const sub = planQuery(v.subQuery(), input);
      if (sub.object === object) fail('The inner and outer selects of a semi-join cannot be on the same object.');
      if (sub.paths.length !== 1 || sub.count) fail('A semi-join must select exactly one field.');
      plan.subPlans.push(sub);
      return once((run) => matching(sub, { ...run, cache: new Map() }).map((r) => read(run.org, sub.paths[0], r, sub.line)));
    }
    if (v.valueList()) { const all = v.valueList().value_list().map(value); return once((run) => all.flatMap((f) => f(run))); }
    if (v.NULL()) return () => [NULL];
    if (v.BooleanLiteral()) return () => [{ k: 'boolean', v: v.getText().toLowerCase() === 'true', src: [] }];
    if (v.signedNumber()) return () => [{ k: 'decimal', v: Number(v.getText()), src: [] }];
    if (v.StringLiteral()) return () => [{ k: 'string', v: unquote(v.getText()), src: [] }];
    if (v.DateLiteral()) return () => [{ k: 'date', v: v.getText(), src: [] }];
    const formula = v.dateFormula()?.getText().toUpperCase();
    const days = formula && { TODAY: 0, YESTERDAY: -1, TOMORROW: 1 }[formula];
    if (typeof days === 'number') return (run) => [{ k: 'date', v: addDays(run.org.today, days), src: [] }];
    return fail(`${v.getText()} is not run by this checker.`);
  };

  const compare = (f: FieldExpressionContext): Condition<F> => {
    if (!f.fieldName()) return fail(`${f.getText()} is not run by this checker.`);
    const p = path(f.fieldName().getText());
    const op = f.comparisonOperator().getText().toUpperCase();
    const v = f.value();
    const get = value(v);
    const isSet = op === 'IN' || op === 'NOTIN';
    if (isSet && !v.boundExpression() && !v.subQuery() && !v.valueList()) fail(`${op} needs a list, a bind variable or a sub-query.`);
    const test = comparison(op, fail);
    const wantsString = ['Text', 'AutoNumber', 'Picklist', 'Email', 'Phone', 'Url', 'Id', 'Lookup'].includes(p.field.type);
    if ((v.StringLiteral() && !wantsString) || (v.signedNumber() && wantsString)) fail(`The value for ${p.text} has the wrong type.`);
    return { paths: [p], test: (row, run) => test(read(run.org, p, row, line), get(run)) };
  };

  const logical = (w: WhereLogicalExpressionContext | LogicalExpressionContext): Condition<F> => {
    const parts = (w instanceof WhereLogicalExpressionContext ? w.whereConditionalExpression_list() : w.conditionalExpression_list()).map(condition);
    const paths = parts.flatMap((c) => c.paths);
    if (w.NOT()) return { paths, test: (r, run) => !parts[0].test(r, run) };
    if (w.SOQLOR_list().length) return { paths, test: (r, run) => parts.some((c) => c.test(r, run)) };
    return { paths, test: (r, run) => parts.every((c) => c.test(r, run)) };
  };
  const condition = (c: WhereConditionalExpressionContext | ConditionalExpressionContext): Condition<F> => {
    if (c instanceof ConditionalExpressionContext) return c.logicalExpression() ? logical(c.logicalExpression()) : compare(c.fieldExpression());
    if (c.whereLogicalExpression()) return logical(c.whereLogicalExpression());
    const w = c.whereFieldExpression();
    if (!w.fieldExpression()) return fail(`${w.getText()} is not run by this checker.`);
    return compare(w.fieldExpression());
  };
  const where: WhereClauseContext | null = q.whereClause();
  if (where) plan.where = logical(where.whereLogicalExpression());

  const withClause = isQuery ? q.withClause() : null;
  if (withClause) {
    if (withClause.USER_MODE()) plan.mode = 'user';
    else if (withClause.SYSTEM_MODE()) plan.mode = 'system';
    else if (withClause.SECURITY_ENFORCED()) plan.mode = 'enforced';
    else fail(`${withClause.getText()} is not run by this checker.`);
  }
  const order: OrderByClauseContext | null = q.orderByClause();
  for (const o of order?.fieldOrderList().fieldOrder_list() ?? []) {
    if (!o.fieldName()) fail(`${o.getText()} is not run by this checker.`);
    plan.order.push({ path: path(o.fieldName().getText()), desc: !!o.DESC(), nullsLast: !!o.LAST() });
  }
  const number = (c: LimitClauseContext | OffsetClauseContext | null): Bind<F> | undefined => {
    const b: BoundExpressionContext | null | undefined = c?.boundExpression();
    if (b) return bind(b.expression());
    return c ? () => ({ k: 'integer', v: Number(c.IntegerLiteral().getText()), src: [] }) : undefined;
  };
  plan.limit = number(q.limitClause());
  if (isQuery) plan.offset = number(q.offsetClause());
  return plan;
}

export interface QueryResult { value: Val; rows: number }

export function runQuery<F>(plan: Plan<F>, org: Org, frame: F, access: Access, tick: () => void): QueryResult {
  if (access.user || access.enforced) checkAccess(plan, org, access.user);
  const run: Run<F> = { org, frame, access, cache: new Map(), tick };
  const rows = matching(plan, run);
  if (plan.count) return { value: { k: 'integer', v: rows.length, src: rows.map((r) => ({ object: r.object, id: r.id, field: 'Id', line: plan.line })) }, rows: rows.length };
  let total = rows.length;
  const items = rows.map((row) => {
    const rec = toRecord(plan, row, org);
    for (const child of plan.children) {
      const kids = matching(child.plan, { ...run, cache: new Map() }, (k) => k.values.get(child.via.name.toLowerCase()) === row.id);
      total += kids.length;
      rec.children.set(child.name.toLowerCase(), list(kids.map((k) => toRecord(child.plan, k, org))));
    }
    return rec;
  });
  const out: ListV = { ...list(items, { name: plan.object.name.toLowerCase(), label: plan.object.name, args: [] }), fromQuery: plan.object.name };
  return { value: out, rows: total };
}

function matching<F>(plan: Plan<F>, run: Run<F>, also: (r: Row) => boolean = () => true): Row[] {
  let rows = run.org.rows.filter((r) => {
    run.tick();
    return r.object === plan.object.name && also(r) && (!run.access.sharing || canSeeRow(run.org, r)) && (!plan.where || plan.where.test(r, run));
  });
  if (plan.order.length) {
    rows = [...rows].sort((a, b) => {
      for (const o of plan.order) {
        const x = read(run.org, o.path, a, plan.line).v;
        const y = read(run.org, o.path, b, plan.line).v;
        if (x === y) continue;
        if (x === null) return o.nullsLast ? 1 : -1;
        if (y === null) return o.nullsLast ? -1 : 1;
        const c = typeof x === 'string' ? x.localeCompare(String(y), 'en', { sensitivity: 'base' }) : Number(x) - Number(y);
        if (c) return o.desc ? -c : c;
      }
      return 0;
    });
  }
  const number = (b: Bind<F> | undefined) => {
    const v = b?.(run.frame);
    if (!v) return undefined;
    if (v.k !== 'integer' || (v.v as number) < 0) throw new Thrown('QueryException', 'LIMIT and OFFSET need a whole number of zero or more.', plan.line);
    return v.v as number;
  };
  const from = number(plan.offset) ?? 0;
  const limit = number(plan.limit);
  return rows.slice(from, limit === undefined ? undefined : from + limit);
}

function checkAccess<F>(plan: Plan<F>, org: Org, user: boolean) {
  const refuse = (what: string) => {
    throw new Thrown('QueryException', `The agent user may not read ${what} (${user ? 'user mode' : 'WITH SECURITY_ENFORCED'}).`, plan.line);
  };
  if (!objectPermission(org, plan.object.name).read) refuse(plan.object.name);
  const paths = user ? [...plan.paths, ...(plan.where?.paths ?? []), ...plan.order.map((o) => o.path)] : plan.paths;
  for (const p of paths) {
    let at = p.object.name;
    for (const s of p.steps) {
      if (!canReadField(org, at, s.lookup.name)) refuse(`${at}.${s.lookup.name}`);
      at = s.target.name;
    }
    if (!canReadField(org, at, p.field.name)) refuse(`${at}.${p.field.name}`);
  }
  for (const c of plan.children) checkAccess(c.plan, org, user);
  if (user) for (const s of plan.subPlans) checkAccess(s, org, user);
}

function read(org: Org, path: Path, row: Row, line: number): Prim {
  let at: Row | undefined = row;
  for (const s of path.steps) at = at && findRow(org, at.values.get(s.lookup.name.toLowerCase()));
  if (!at) return NULL;
  const src: Source[] = [{ object: at.object, id: at.id, field: path.field.name, line }];
  return toPrim(path.field, at.values.get(path.field.name.toLowerCase()), src);
}

function toRecord<F>(plan: Plan<F>, row: Row, org: Org): Rec {
  const make = (object: string): Rec => ({ k: 'record', object, fields: new Map(), queried: new Set(), children: new Map() });
  const put = (rec: Rec, name: string, v: Val) => { rec.fields.set(name.toLowerCase(), v); rec.queried!.add(name.toLowerCase()); };
  const root = make(plan.object.name);
  put(root, 'Id', toPrim(plan.object.fields.get('id')!, row.id, [{ object: row.object, id: row.id, field: 'Id', line: plan.line }]));
  for (const path of plan.paths) {
    let rec = root;
    let at: Row | undefined = row;
    for (const s of path.steps) {
      at = at && findRow(org, at.values.get(s.lookup.name.toLowerCase()));
      const name = s.lookup.relationship!;
      const existing = rec.fields.get(name.toLowerCase());
      if (!at) { put(rec, name, NULL); break; }
      if (existing?.k === 'record') rec = existing;
      else { const next = make(s.target.name); put(rec, name, next); rec = next; }
    }
    if (at) put(rec, path.field.name, toPrim(path.field, at.values.get(path.field.name.toLowerCase()), [{ object: at.object, id: at.id, field: path.field.name, line: plan.line }]));
  }
  return root;
}

function spread(v: Val): Val[] {
  if (v.k === 'list') return v.items.flatMap(spread);
  if (v.k === 'set') return [...v.items.values()];
  if (v.k === 'record') return [v.fields.get('id') ?? NULL];
  if (!isPrim(v)) throw new Thrown('QueryException', 'Only single values, lists and sets can be bound into a query.');
  return [v];
}

const fold = (v: Val) => {
  const raw = isPrim(v) ? v.v : null;
  return typeof raw === 'string' && v.k === 'string' ? raw.toLowerCase() : typeof raw === 'string' && v.k === 'id' ? raw.toLowerCase() : raw;
};

function comparison(op: string, fail: (m: string) => never): (field: Prim, values: Val[]) => boolean {
  const one = (values: Val[]) => {
    if (values.length !== 1) throw new Thrown('QueryException', `${op} compares with a single value; use IN for a list.`);
    return fold(values[0]);
  };
  switch (op) {
    case '=': return (f, v) => fold(f) === one(v);
    case '!=': case '<>': return (f, v) => fold(f) !== one(v);
    case '<': case '>': case '<=': case '>=': return (f, v) => {
      const a = fold(f), b = one(v);
      if (a === null || b === null) return false;
      return op === '<' ? a < b : op === '>' ? a > b : op === '<=' ? a <= b : a >= b;
    };
    case 'LIKE': return (f, v) => {
      const a = fold(f);
      return typeof a === 'string' && v.some((x) => { const b = fold(x); return typeof b === 'string' && like(a, b); });
    };
    case 'IN': return (f, v) => v.some((x) => fold(x) === fold(f));
    case 'NOTIN': return (f, v) => !v.some((x) => fold(x) === fold(f));
    default: return fail(`${op} is not run by this checker.`);
  }
}

/** Two-pointer match, so that a pattern full of % cannot run for long. */
export function like(text: string, pattern: string): boolean {
  const p: { any?: boolean; one?: boolean; ch?: string }[] = [];
  for (let i = 0; i < pattern.length; i++) {
    const c = pattern[i];
    if (c === '\\' && i + 1 < pattern.length) p.push({ ch: pattern[++i] });
    else p.push(c === '%' ? { any: true } : c === '_' ? { one: true } : { ch: c });
  }
  let t = 0, i = 0, star = -1, mark = 0;
  while (t < text.length) {
    if (i < p.length && !p[i].any && (p[i].one || p[i].ch === text[t])) { t++; i++; }
    else if (i < p.length && p[i].any) { star = i++; mark = t; }
    else if (star >= 0) { i = star + 1; t = ++mark; }
    else return false;
  }
  while (i < p.length && p[i].any) i++;
  return i === p.length;
}

export function unquote(text: string): string {
  return text.slice(1, -1).replace(/\\(u[0-9a-fA-F]{4}|.)/g, (_m, c: string) =>
    c.length > 1 ? String.fromCharCode(parseInt(c.slice(1), 16)) : ({ n: '\n', t: '\t', r: '\r', b: '\b', f: '\f' }[c] ?? (c === '%' || c === '_' ? `\\${c}` : c)));
}

export function addDays(day: string, n: number): string {
  const d = new Date(`${day}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
}
