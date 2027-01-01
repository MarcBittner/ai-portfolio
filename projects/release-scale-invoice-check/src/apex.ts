/**
 * A small Apex interpreter for billing classes: the parse tree becomes closures, queries go to SQLite,
 * and the platform's published limits are counted for each transaction.
 * Whatever is not listed here is refused with CannotCheck, so that an unknown construct never passes.
 */
import {
  Arth1ExpressionContext, Arth2ExpressionContext, AssignExpressionContext, CmpExpressionContext, CondExpressionContext,
  DotExpressionContext, EqualityExpressionContext, IdPrimaryContext, LiteralPrimaryContext, LogAndExpressionContext,
  LogOrExpressionContext, MethodCallExpressionContext, NegExpressionContext, NewExpressionContext, PrimaryExpressionContext,
  SoqlPrimaryContext, SubExpressionContext,
  type BlockContext, type ExpressionContext, type MethodDeclarationContext, type ModifierContext, type StatementContext, type TypeRefContext,
} from '@apexdevtools/apex-parser';
import type { DatabaseSync, StatementSync } from 'node:sqlite';
import { Dec, add, compare, dec, divide, isNum, mul, setScale, type Num } from './dec.js';
import { CannotCheck, Stopped } from './errors.js';
import { parseClass } from './parse.js';
import { OBJECTS } from './schema.js';
import { compileQuery, type Query } from './soql.js';

export const LIMITS = { rows: 50_000, queries: 100, asyncQueries: 200, dmlRows: 10_000, dmlStatements: 150, portion: 2000 };
const STEPS = 30_000_000;

/** A record. `row` comes straight from SQLite when `queried`, and holds Apex values when the code made it. */
interface Rec { object: string; row: Record<string, unknown>; queried: boolean; prefix: string; inserted?: boolean }
interface Job { size: number; line: number }
interface Locator { locator: Query; params: (string | number)[] }
export interface Invoice { matter: number; hours: Dec; discount: Dec; total: Dec }

interface Tx { queries: number; rows: number; dmlRows: number; dmlStatements: number; maxQueries: number }
interface Machine { db: DatabaseSync; statements: Map<Query, StatementSync>; tx: Tx; steps: number; depth: number; jobs: Job[]; invoices: Invoice[]; entriesRead: number }
type Ex = (f: unknown[], m: Machine) => any;
type Typed = { run: Ex; type: string };
type St = (f: unknown[], m: Machine) => { value: unknown } | undefined;
interface Method { name: string; isStatic: boolean; params: { name: string; type: string }[]; returns: string; body?: St; size: number; line: number }
interface Scope { names: Map<string, { slot: number; type: string }>; parent?: Scope; count: { n: number }; returns: string; isStatic: boolean }

export interface Stop { error: string; line: number; code: string; records: number; queries: number; portion: number }
export interface RunResult { stop?: Stop; invoices: Invoice[]; entriesRead: number; largest: number; portions: number }

const lc = (s: string) => s.toLowerCase();
const generic = (type: string) => /^(list|set|map)<(.*)>$/.exec(type);
const parts = (inner: string) => inner.split(',');

export function compile(source: string) {
  const tree = parseClass(source).typeDeclaration();
  const top = tree?.classDeclaration();
  if (!top) throw new CannotCheck('This is not one Apex class.', 1);
  const lines = source.split('\n');
  const no = (node: { start: { line: number } }, what: string): never => {
    throw new CannotCheck(`Line ${node.start.line}: ${what} is not run by this checker, so it cannot vouch for this class.`, node.start.line);
  };
  const plain = (list: ModifierContext[], node: { start: { line: number } }) => {
    for (const m of list) {
      const text = lc(m.getText());
      if (!['public', 'private', 'global', 'static', 'withsharing', 'withoutsharing', 'inheritedsharing', '@auraenabled'].includes(text)) no(node, `"${m.getText()}"`);
    }
    return list.map((m) => lc(m.getText()));
  };
  const className = lc(top.id().getText());
  plain(tree.modifier_list(), top);
  if (top.EXTENDS()) no(top, 'Inheriting from a class');
  const interfaces = top.typeList()?.typeRef_list().map((t) => lc(t.getText())) ?? [];
  if (interfaces.some((i) => i !== 'database.batchable<sobject>')) no(top, `Implementing ${interfaces.join(', ')}`);
  const batchable = interfaces.length === 1;

  function typeOf(ref: TypeRefContext): string {
    const text = lc(ref.getText()).replace(/^system\./, '');
    const known = (t: string): boolean => {
      const g = generic(t);
      if (g) return parts(g[2]).every(known) && parts(g[2]).length === (g[1] === 'map' ? 2 : 1);
      return ['integer', 'decimal', 'string', 'id', 'boolean', 'database.batchablecontext', 'database.querylocator', className].includes(t) || OBJECTS.has(t);
    };
    return known(text) ? text : no(ref, `The type ${ref.getText()}`);
  }

  const methods: Method[] = [];
  const bodies: (() => void)[] = [];
  for (const d of top.classBody().classBodyDeclaration_list()) {
    if (d.SEMI()) continue;
    const declared: MethodDeclarationContext | undefined = d.memberDeclaration()?.methodDeclaration();
    if (!declared) { no(d, 'A class member that is not a method'); continue; }
    const words = plain(d.modifier_list(), d);
    const method: Method = {
      name: lc(declared.id().getText()), isStatic: words.includes('static'), size: 0, line: declared.start.line,
      params: (declared.formalParameters().formalParameterList()?.formalParameter_list() ?? []).map((p) => ({ name: lc(p.id().getText()), type: typeOf(p.typeRef()) })),
      returns: declared.VOID() ? 'void' : typeOf(declared.typeRef()),
    };
    if (methods.some((m) => m.name === method.name)) no(declared, 'Two methods with one name');
    methods.push(method);
    const block = declared.block();
    if (!block) no(declared, 'A method with no body');
    bodies.push(() => {
      const scope: Scope = { names: new Map(), count: { n: 0 }, returns: method.returns, isStatic: method.isStatic };
      for (const p of method.params) define(scope, p.name, p.type, block);
      method.body = blockOf(block, scope);
      method.size = scope.count.n;
    });
  }

  function define(scope: Scope, name: string, type: string, node: { start: { line: number } }) {
    if (find(scope, name)) no(node, `Declaring ${name} twice`);
    const slot = scope.count.n++;
    scope.names.set(lc(name), { slot, type });
    return slot;
  }
  function find(scope: Scope | undefined, name: string) {
    for (let s = scope; s; s = s.parent) { const hit = s.names.get(lc(name)); if (hit) return hit; }
    return undefined;
  }
  const child = (parent: Scope): Scope => ({ ...parent, names: new Map(), parent });

  function fits(from: string, to: string): boolean {
    return from === to || from === 'null' || (to === 'decimal' && from === 'integer') || (to === 'string' && from === 'id') || (to === 'id' && from === 'string');
  }
  function cast(x: Typed, type: string, node: { start: { line: number } }): Ex {
    if (!fits(x.type, type)) no(node, `Putting ${x.type} into ${type}`);
    const run = x.run;
    return type === 'decimal' && x.type === 'integer' ? (f, m) => { const v = run(f, m); return v === null ? v : dec(v); } : run;
  }

  function blockOf(block: BlockContext, scope: Scope): St {
    const inner = child(scope);
    const all = block.statement_list().map((s) => statement(s, inner));
    return (f, m) => {
      for (const s of all) { const r = s(f, m); if (r) return r; }
      return undefined;
    };
  }

  function statement(s: StatementContext, scope: Scope): St {
    if (s.block()) return blockOf(s.block(), scope);
    const local = s.localVariableDeclarationStatement()?.localVariableDeclaration();
    if (local) {
      const type = typeOf(local.typeRef());
      const all = local.variableDeclarators().variableDeclarator_list().map((v) => {
        const init = v.expression() ? cast(expr(v.expression(), scope), type, v) : () => null;
        return { init, slot: define(scope, v.id().getText(), type, v) };
      });
      return (f, m) => { for (const v of all) f[v.slot] = v.init(f, m); return undefined; };
    }
    if (s.expressionStatement()) {
      const x = expr(s.expressionStatement().expression(), scope).run;
      return (f, m) => { x(f, m); return undefined; };
    }
    if (s.ifStatement()) {
      const i = s.ifStatement();
      const test = condition(i.parExpression().expression(), scope);
      const [yes, otherwise] = i.statement_list().map((x) => statement(x, child(scope)));
      return (f, m) => (test(f, m) ? yes(f, m) : otherwise?.(f, m));
    }
    if (s.returnStatement()) {
      const e = s.returnStatement().expression();
      if (!e !== (scope.returns === 'void')) no(s, 'This return');
      const x = e ? cast(expr(e, scope), scope.returns, s) : () => null;
      return (f, m) => ({ value: x(f, m) });
    }
    const each = s.forStatement()?.forControl().enhancedForControl();
    if (each) {
      const over = expr(each.expression(), scope);
      const inner = child(scope);
      const type = typeOf(each.typeRef());
      const of = generic(over.type);
      if (!of || of[1] === 'map' || !fits(of[2], type)) no(s, `A loop over ${over.type} as ${type}`);
      const slot = define(inner, each.id().getText(), type, each);
      const body = s.forStatement().statement() ? statement(s.forStatement().statement(), inner) : () => undefined;
      return (f, m) => {
        const items = over.run(f, m);
        if (items === null) throw new Stopped('System.NullPointerException: Attempt to de-reference a null object', each.start.line);
        for (const item of [...items]) {
          if (++m.steps > STEPS) throw new CannotCheck('The class takes more steps than this checker runs.');
          f[slot] = item;
          const r = body(f, m);
          if (r) return r;
        }
        return undefined;
      };
    }
    const insert = s.insertStatement();
    if (insert) {
      if (insert.accessLevel()) no(s, 'An access level on a save');
      const x = expr(insert.expression(), scope);
      if (x.type !== 'invoice__c' && x.type !== 'list<invoice__c>') no(s, `Saving ${x.type}`);
      const line = s.start.line;
      return (f, m) => { save(m, x.run(f, m), line); return undefined; };
    }
    return no(s, `"${s.start.text}"`);
  }

  function condition(e: ExpressionContext, scope: Scope): Ex {
    const x = expr(e, scope);
    if (x.type !== 'boolean') no(e, 'A test that is not true or false');
    return x.run;
  }

  function expr(e: ExpressionContext, scope: Scope): Typed {
    const line = e.start.line;
    const nothing = () => new Stopped('System.NullPointerException: Attempt to de-reference a null object', line);
    if (e instanceof SubExpressionContext) return expr(e.expression(), scope);
    if (e instanceof PrimaryExpressionContext) {
      const p = e.primary();
      if (p instanceof LiteralPrimaryContext) {
        const l = p.literal(), t = l.getText();
        if (l.NULL()) return { type: 'null', run: () => null };
        if (l.BooleanLiteral()) { const v = lc(t) === 'true'; return { type: 'boolean', run: () => v }; }
        if (l.StringLiteral()) { const v = t.slice(1, -1); return { type: 'string', run: () => v }; }
        if (l.IntegerLiteral()) { const v = Number(t); return { type: 'integer', run: () => v }; }
        return no(e, `The value ${t}`);
      }
      if (p instanceof IdPrimaryContext) {
        const hit = find(scope, p.getText());
        if (!hit) return no(e, `The name ${p.getText()}`);
        return { type: hit.type, run: (f) => f[hit.slot] };
      }
      if (p instanceof SoqlPrimaryContext) {
        const node = p.soqlLiteral();
        const text = source.slice(node.start.start + 1, node.stop!.stop);
        const query = compileQuery(text, line);
        const binds = query.binds.map((b) => {
          const hit = find(scope, b.name) ?? no(e, `The name ${b.name}`);
          const of = generic(hit.type);
          const fine = b.list ? of && of[1] !== 'map' && (of[2] === 'id' || OBJECTS.has(of[2])) : b.id ? OBJECTS.has(hit.type) : hit.type === 'id';
          if (!fine) no(e, `Binding ${b.name} of type ${hit.type}`);
          const id = (v: any) => (typeof v === 'object' && v !== null ? read(v, 'id', b.line) : v);
          return (f: unknown[]) => (b.list ? JSON.stringify([...(f[hit.slot] as Iterable<unknown>)].map(id)) : id(f[hit.slot])) as string | number;
        });
        return { type: `list<${lc(query.object)}>`, run: (f, m) => runQuery(m, query, binds.map((b) => b(f)), line) };
      }
      return no(e, `"${e.getText()}"`);
    }
    if (e instanceof DotExpressionContext) {
      if (e.dotMethodCall()) return call(e, scope);
      if (e.QUESTIONDOT()) no(e, '"?."');
      const name = e.anyId().getText();
      if (/^(system\.)?roundingmode$/i.test(e.expression().getText())) {
        const mode = name.toUpperCase();
        if (!['HALF_UP', 'HALF_EVEN', 'DOWN'].includes(mode)) no(e, `RoundingMode.${name}`);
        return { type: 'roundingmode', run: () => mode };
      }
      const left = expr(e.expression(), scope);
      const field = OBJECTS.get(left.type)?.fields.get(lc(name)) ?? no(e, `The field ${name} of ${left.type}`);
      const key = lc(name);
      return { type: lc(field.type), run: (f, m) => { const r = left.run(f, m); if (r === null) throw nothing(); return read(r, key, line); } };
    }
    if (e instanceof MethodCallExpressionContext) {
      const c = e.methodCall();
      if (!c.id()) no(e, 'A chained constructor');
      return userCall(lc(c.id().getText()), (c.expressionList()?.expression_list() ?? []).map((a) => expr(a, scope)), e);
    }
    if (e instanceof NewExpressionContext) {
      const c = e.creator();
      const name = lc(c.createdName().getText());
      const args = c.classCreatorRest()?.arguments()?.expressionList()?.expression_list() ?? [];
      if (name === className && c.classCreatorRest() && !args.length) return { type: className, run: () => ({ batch: true }) };
      const g = generic(name);
      if (g && (c.noRest() || (c.classCreatorRest() && !args.length)) && parts(g[2]).every((t) => ['integer', 'decimal', 'string', 'id'].includes(t) || OBJECTS.has(t))) {
        return { type: name, run: g[1] === 'list' ? () => [] : g[1] === 'set' ? () => new Set() : () => new Map() };
      }
      const object = OBJECTS.get(name);
      if (object?.name !== 'Invoice__c' || !c.classCreatorRest()) return no(e, `new ${c.createdName().getText()}()`);
      const sets = args.map((a) => {
        if (!(a instanceof AssignExpressionContext) || !a.ASSIGN()) return no(e, 'A record made without Field = value');
        const [left, right] = a.expression_list();
        const field = object.fields.get(lc(left.getText())) ?? no(a, `The field ${left.getText()}`);
        return { key: lc(field.name), x: cast(expr(right, scope), lc(field.type), a) };
      });
      return {
        type: name,
        run: (f, m) => {
          const row: Record<string, unknown> = {};
          for (const s of sets) row[s.key] = s.x(f, m);
          return { object: name, row, queried: false, prefix: '' } satisfies Rec;
        },
      };
    }
    if (e instanceof AssignExpressionContext) {
      const [target, value] = e.expression_list();
      const op = e.ASSIGN() ? '' : e.ADD_ASSIGN() ? '+' : e.SUB_ASSIGN() ? '-' : no(e, 'This assignment');
      const left = expr(target, scope);
      const right = expr(value, scope);
      const result = op ? arithmetic(op, left, right, e) : right;
      const x = cast(result, left.type, e);
      if (target instanceof PrimaryExpressionContext && target.primary() instanceof IdPrimaryContext) {
        const hit = find(scope, target.getText())!;
        return { type: left.type, run: (f, m) => (f[hit.slot] = x(f, m)) };
      }
      if (!(target instanceof DotExpressionContext) || !target.anyId()) return no(e, 'Assigning to this');
      const record = expr(target.expression(), scope);
      const field = OBJECTS.get(record.type)?.fields.get(lc(target.anyId().getText()));
      if (!field?.settable) return no(e, `Changing ${target.getText()}`);
      const key = lc(field.name);
      return {
        type: left.type,
        run: (f, m) => {
          const r = record.run(f, m) as Rec | null;
          if (r === null) throw nothing();
          return (r.row[key] = x(f, m));
        },
      };
    }
    if (e instanceof CondExpressionContext) {
      const [c, a, b] = e.expression_list();
      const test = condition(c, scope), yes = expr(a, scope), otherwise = expr(b, scope);
      const type = fits(otherwise.type, yes.type) ? yes.type : otherwise.type;
      const p = cast(yes, type, e), q = cast(otherwise, type, e);
      return { type, run: (f, m) => (test(f, m) ? p(f, m) : q(f, m)) };
    }
    if (e instanceof LogAndExpressionContext || e instanceof LogOrExpressionContext) {
      const [a, b] = e.expression_list().map((x) => condition(x, scope));
      return { type: 'boolean', run: e instanceof LogAndExpressionContext ? (f, m) => a(f, m) && b(f, m) : (f, m) => a(f, m) || b(f, m) };
    }
    if (e instanceof NegExpressionContext) {
      if (!e.BANG()) no(e, '"~"');
      const x = condition(e.expression(), scope);
      return { type: 'boolean', run: (f, m) => !x(f, m) };
    }
    if (e instanceof EqualityExpressionContext) {
      const [a, b] = e.expression_list().map((x) => expr(x, scope));
      if (e.TRIPLEEQUAL() || e.TRIPLENOTEQUAL()) no(e, '"==="');
      const want = !!e.EQUAL();
      const text = a.type === 'string' || b.type === 'string';
      return {
        type: 'boolean',
        run: (f, m) => {
          const x = a.run(f, m), y = b.run(f, m);
          const same = x === null || y === null ? x === y : isNum(x) && isNum(y) ? compare(dec(x), dec(y)) === 0 : text ? lc(x) === lc(y) : x === y;
          return same === want;
        },
      };
    }
    if (e instanceof CmpExpressionContext) {
      const [a, b] = e.expression_list().map((x) => expr(x, scope));
      const op = `${e.GT() ? '>' : '<'}${e.ASSIGN() ? '=' : ''}`;
      return {
        type: 'boolean',
        run: (f, m) => {
          const x = a.run(f, m), y = b.run(f, m);
          if (x === null || y === null) throw nothing();
          const c = compare(dec(x as Num), dec(y as Num));
          return op === '>' ? c > 0 : op === '<' ? c < 0 : op === '>=' ? c >= 0 : c <= 0;
        },
      };
    }
    if (e instanceof Arth1ExpressionContext || e instanceof Arth2ExpressionContext) {
      const [a, b] = e.expression_list().map((x) => expr(x, scope));
      const op = e instanceof Arth1ExpressionContext ? (e.MUL() ? '*' : '/') : e.ADD() ? '+' : '-';
      return arithmetic(op, a, b, e);
    }
    return no(e, `"${e.getText().slice(0, 40)}"`);
  }

  function arithmetic(op: string, a: Typed, b: Typed, e: ExpressionContext): Typed {
    const number = (t: string) => t === 'integer' || t === 'decimal';
    if (!number(a.type) || !number(b.type)) no(e, `"${op}" on ${a.type} and ${b.type}`);
    const whole = a.type === 'integer' && b.type === 'integer';
    if (whole && op === '/') no(e, 'Dividing two whole numbers');
    const line = e.start.line;
    return {
      type: whole ? 'integer' : 'decimal',
      run: (f, m) => {
        const x = a.run(f, m), y = b.run(f, m);
        if (x === null || y === null) throw new Stopped('System.NullPointerException: Attempt to de-reference a null object', line);
        if (whole) return op === '+' ? x + y : op === '-' ? x - y : x * y;
        const p = dec(x), q = dec(y);
        return op === '+' ? add(p, q) : op === '-' ? add(p, q, -1) : op === '*' ? mul(p, q) : divide(p, q);
      },
    };
  }

  function userCall(name: string, args: Typed[], e: ExpressionContext): Typed {
    const method = methods.find((m) => m.name === name && m.isStatic && m.params.length === args.length) ?? no(e, `The method ${name}`);
    const xs = args.map((a, i) => cast(a, method.params[i].type, e));
    return { type: method.returns, run: (f, m) => invoke(m, method, xs.map((x) => x(f, m))) };
  }

  function call(e: DotExpressionContext, scope: Scope): Typed {
    const c = e.dotMethodCall();
    if (e.QUESTIONDOT()) no(e, '"?."');
    const name = lc(c.anyId().getText());
    const args = (c.expressionList()?.expression_list() ?? []).map((a) => expr(a, scope));
    const owner = lc(e.expression().getText()).replace(/^system\./, '');
    const line = e.start.line;
    const label = `${e.expression().getText()}.${c.anyId().getText()}`;
    const count = (n: number) => { if (args.length !== n) no(e, `${label} with ${args.length} inputs`); };
    if (!find(scope, owner)) {
      if (owner === 'math' && (name === 'max' || name === 'min')) {
        count(2);
        const type = args.every((a) => a.type === 'integer') ? 'integer' : 'decimal';
        const [a, b] = args.map((x) => cast(x, type, e));
        const sign = name === 'max' ? 1 : -1;
        return { type, run: (f, m) => { const x = a(f, m), y = b(f, m); return compare(dec(x), dec(y)) * sign >= 0 ? x : y; } };
      }
      if (owner === 'database' && name === 'getquerylocator') {
        count(1);
        const node = c.expressionList().expression_list()[0];
        if (!(node instanceof PrimaryExpressionContext) || !(node.primary() instanceof SoqlPrimaryContext)) no(e, 'A query locator from anything but a query');
        const literal = (node as PrimaryExpressionContext).primary() as SoqlPrimaryContext;
        const s = literal.soqlLiteral();
        const query = compileQuery(source.slice(s.start.start + 1, s.stop!.stop), s.start.line);
        if (query.binds.length) no(e, 'A bind variable in a query locator');
        return { type: 'database.querylocator', run: () => ({ locator: query, params: [] }) satisfies Locator };
      }
      if (owner === 'database' && name === 'executebatch') {
        if (!batchable || args[0]?.type !== className || args.length > 2 || (args[1] && args[1].type !== 'integer')) no(e, 'This Database.executeBatch');
        const size = args[1]?.run;
        return {
          type: 'id',
          run: (f, m) => {
            const n = size ? size(f, m) : 200;
            if (n < 1) throw new Stopped('System.IllegalArgumentException: Batch size must be positive', line);
            // The platform hands over at most 2,000 records of a query locator at a time.
            m.jobs.push({ size: Math.min(n, LIMITS.portion), line });
            return 'job';
          },
        };
      }
      if (owner === className) return userCall(name, args, e);
    }
    const left = expr(e.expression(), scope);
    const g = generic(left.type);
    const self: Ex = (f, m) => {
      const v = left.run(f, m);
      if (v === null) throw new Stopped('System.NullPointerException: Attempt to de-reference a null object', line);
      return v;
    };
    const typed = (type: string, run: Ex): Typed => ({ type, run });
    if (left.type === 'decimal' && name === 'setscale') {
      if (args.length === 2 && (args[0].type !== 'integer' || args[1].type !== 'roundingmode')) no(e, label);
      if (args.length !== 1 && args.length !== 2) no(e, label);
      const [places, mode] = args.map((a) => a.run);
      return typed('decimal', (f, m) => setScale(self(f, m), places(f, m), mode ? mode(f, m) : 'HALF_EVEN'));
    }
    if (g?.[1] === 'map') {
      const [key, value] = parts(g[2]);
      if (name === 'get') { count(1); const k = cast(args[0], key, e); return typed(value, (f, m) => self(f, m).get(k(f, m)) ?? null); }
      if (name === 'containskey') { count(1); const k = cast(args[0], key, e); return typed('boolean', (f, m) => self(f, m).has(k(f, m))); }
      if (name === 'put') { count(2); const k = cast(args[0], key, e), v = cast(args[1], value, e); return typed('null', (f, m) => { self(f, m).set(k(f, m), v(f, m)); return null; }); }
      if (name === 'values') { count(0); return typed(`list<${value}>`, (f, m) => [...self(f, m).values()]); }
      if (name === 'keyset') { count(0); return typed(`set<${key}>`, (f, m) => new Set(self(f, m).keys())); }
      if (name === 'size') { count(0); return typed('integer', (f, m) => self(f, m).size); }
    }
    if (g?.[1] === 'list' || g?.[1] === 'set') {
      const set = g[1] === 'set';
      if (name === 'add') { count(1); const v = cast(args[0], g[2], e); return typed('null', (f, m) => { const s = self(f, m), x = v(f, m); if (set) s.add(x); else s.push(x); return null; }); }
      if (name === 'size') { count(0); return typed('integer', (f, m) => (set ? self(f, m).size : self(f, m).length)); }
      if (name === 'isempty') { count(0); return typed('boolean', (f, m) => (set ? self(f, m).size : self(f, m).length) === 0); }
    }
    return no(e, label);
  }

  function invoke(m: Machine, method: Method, args: unknown[]): unknown {
    if (++m.depth > 20) throw new CannotCheck('A method that calls itself is not run by this checker.');
    const f: unknown[] = new Array(method.size).fill(null);
    args.forEach((a, i) => { f[i] = a; });
    const r = method.body!(f, m);
    m.depth--;
    return r ? r.value : null;
  }

  function read(r: Rec, key: string, line: number): unknown {
    const field = OBJECTS.get(r.object)!.fields.get(key)!;
    if (field.parent) return { object: lc(field.type), row: r.row, queried: r.queried, prefix: 'p_' } satisfies Rec;
    if (!r.queried) return r.row[key] ?? null;
    const raw = r.row[r.prefix + field.name];
    if (raw === undefined) throw new Stopped(`System.SObjectException: SObject row was retrieved via SOQL without querying the requested field: ${field.name}`, line);
    if (key === 'hours__c') return new Dec(raw as number, 1);
    if (field.type === 'Decimal') return new Dec(raw as number, 0);
    if (key === 'billed__c') return raw === 1;
    return raw;
  }

  function prepared(m: Machine, query: Query) {
    let s = m.statements.get(query);
    if (!s) m.statements.set(query, (s = m.db.prepare(query.sql)));
    return s;
  }

  function runQuery(m: Machine, query: Query, params: (string | number)[], line: number): Rec[] {
    const tx = m.tx;
    if (++tx.queries > tx.maxQueries) throw new Stopped(`System.LimitException: Too many SOQL queries: ${tx.maxQueries + 1}`, line);
    const object = lc(query.object);
    const out: Rec[] = [];
    for (const row of prepared(m, query).iterate(...params)) {
      if (tx.rows === LIMITS.rows) throw new Stopped(`System.LimitException: Too many query rows: ${LIMITS.rows + 1}`, line);
      tx.rows++;
      out.push({ object, row: row as Record<string, unknown>, queried: true, prefix: '' });
    }
    if (object === 'time_entry__c') m.entriesRead += out.length;
    return out;
  }

  function save(m: Machine, value: Rec | Rec[] | null, line: number) {
    if (value === null) throw new Stopped('System.NullPointerException: Attempt to de-reference a null object', line);
    const records = Array.isArray(value) ? value : [value];
    if (!records.length) return;
    const tx = m.tx;
    if (++tx.dmlStatements > LIMITS.dmlStatements) throw new Stopped(`System.LimitException: Too many DML statements: ${LIMITS.dmlStatements + 1}`, line);
    tx.dmlRows += records.length;
    if (tx.dmlRows > LIMITS.dmlRows) throw new Stopped(`System.LimitException: Too many DML rows: ${LIMITS.dmlRows + 1}`, line);
    for (const r of records) {
      if (r.inserted) throw new Stopped('System.DmlException: a record is saved twice', line);
      r.inserted = true;
      const { matter__c: matter, hours__c: hours, discount__c: discount, total__c: total } = r.row as Record<string, any>;
      m.invoices.push({ matter, hours: hours ?? new Dec(0, 0), discount: discount ?? new Dec(0, 0), total: total ?? new Dec(0, 0) });
    }
  }

  for (const build of bodies) build();
  const method = (name: string, isStatic: boolean, params: string[], returns: string) =>
    methods.find((m) => m.name === name && m.isStatic === isStatic && m.returns === returns && m.params.map((p) => p.type).join() === params.join());
  const button = method('run', true, [], 'void') ?? no(top, 'A class without "public static void run()"');
  const start = method('start', false, ['database.batchablecontext'], 'database.querylocator');
  const execute = methods.find((m) => m.name === 'execute' && !m.isStatic && m.returns === 'void' && m.params.length === 2 && m.params[0].type === 'database.batchablecontext' && /^list<.+__c>$/.test(m.params[1].type));
  const finish = method('finish', false, ['database.batchablecontext'], 'void');
  if (batchable && (!start || !execute || !finish)) no(top, 'A batch class without start, execute(context, records) and finish');

  return {
    run(db: DatabaseSync): RunResult {
      const fresh = (maxQueries: number): Tx => ({ queries: 0, rows: 0, dmlRows: 0, dmlStatements: 0, maxQueries });
      const m: Machine = { db, statements: new Map(), tx: fresh(LIMITS.queries), steps: 0, depth: 0, jobs: [], invoices: [], entriesRead: 0 };
      let largest = 0, portions = 0;
      const transaction = <T>(maxQueries: number, body: () => T): T => {
        m.tx = fresh(maxQueries);
        m.depth = 0;
        const result = body();
        largest = Math.max(largest, m.tx.rows);
        return result;
      };
      try {
        transaction(LIMITS.queries, () => invoke(m, button, []));
        const jobs = m.jobs.splice(0);
        for (const job of jobs) {
          const { locator, params } = transaction(LIMITS.asyncQueries, () => invoke(m, start!, [null])) as Locator;
          if (!execute!.params[1].type.includes(lc(locator.object))) throw new CannotCheck('execute does not take the records that start returns.');
          const object = lc(locator.object);
          let records: Rec[] = [];
          const send = () => {
            portions++;
            transaction(LIMITS.asyncQueries, () => invoke(m, execute!, [null, records]));
            records = [];
          };
          // A query locator is not held to the 50,000 of one transaction.
          for (const row of m.db.prepare(locator.sql).iterate(...params)) {
            records.push({ object, row: row as Record<string, unknown>, queried: true, prefix: '' });
            if (object === 'time_entry__c') m.entriesRead++;
            if (records.length === job.size) send();
          }
          if (records.length) send();
          transaction(LIMITS.asyncQueries, () => invoke(m, finish!, [null]));
        }
        if (m.jobs.length) throw new CannotCheck('Starting a batch from inside a batch is not run by this checker.');
      } catch (e) {
        if (!(e instanceof Stopped)) throw e;
        // The portion that failed is rolled back; those before it stay saved, and the check needs no more.
        return {
          stop: { error: e.error, line: e.line, code: lines[e.line - 1].trim(), records: m.tx.rows, queries: Math.min(m.tx.queries, m.tx.maxQueries), portion: portions },
          invoices: m.invoices, entriesRead: m.entriesRead, largest: Math.max(largest, m.tx.rows), portions,
        };
      }
      return { invoices: m.invoices, entriesRead: m.entriesRead, largest, portions };
    },
  };
}
