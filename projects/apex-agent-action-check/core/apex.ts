import {
  Arth1ExpressionContext, Arth2ExpressionContext, ArrayExpressionContext, AssignExpressionContext, CastExpressionContext,
  CmpExpressionContext, CoalExpressionContext, CondExpressionContext, DotExpressionContext, EqualityExpressionContext,
  IdPrimaryContext, LiteralPrimaryContext, LogAndExpressionContext, LogOrExpressionContext, MethodCallExpressionContext,
  NegExpressionContext, NewExpressionContext, PostOpExpressionContext, PreOpExpressionContext, PrimaryExpressionContext,
  SoqlPrimaryContext, SubExpressionContext, ThisPrimaryContext,
  type AccessLevelContext, type BlockContext, type ClassDeclarationContext, type ExpressionContext, type FormalParametersContext, type LiteralContext,
  type LocalVariableDeclarationContext, type MethodDeclarationContext, type ModifierContext, type StatementContext, type TypeRefContext,
} from '@apexdevtools/apex-parser';
import { MAX_TEXT, STATIC, callMethod, each, fillMap, knownMethod, num, text, toId } from './builtins';
import { canEditField, canEditRow, canReadField, copyOrg, findRow, objectPermission, ownerOf, rowName, type Org, type Row } from './org';
import { parse, parseClass } from './parse';
import { planQuery, runQuery, unquote, type Access } from './soql';
import {
  CannotCheck, NULL, Thrown, bool, int, isNull, isPrim, list, mergeSources, prim, show, str,
  type Inst, type Rec, type Source, type Type, type Val,
} from './values';

export const LIMITS = { soql: 100, dml: 150, rows: 50_000, steps: 400_000, depth: 1000 };

export interface QueryLog { line: number; text: string; mode: 'user' | 'system'; modeFrom: string; sharing: boolean; rows: number }
export interface WriteLog { line: number; object: string; id: string; record: string; field: string; value: string; owners: (string | null | 'none')[]; problem?: 'other' | 'field' | 'record' | 'object' }
export interface Slot { name: string; label: string; type: Type; line: number }
export interface Outcome { returned?: Val; error?: string; errorLine?: number; queries: QueryLog[]; writes: WriteLog[]; dml: number }
export interface Program {
  className: string; label: string; line: number; wrapped: boolean; inputs: Slot[]; outputs: Slot[]; returnsWrapped: boolean;
  run(org: Org, requests: Record<string, Val>[]): Outcome;
}

interface Machine { org: Org; steps: number; depth: number; queryCount: number; rowCount: number; dmlCount: number; queries: QueryLog[]; writes: WriteLog[]; statics: Map<string, Map<string, Val>>; uid: number }
interface Frame { m: Machine; v: Val[]; self: Inst | null; sharing: boolean }
interface Ex { (f: Frame): Val; t?: Type }
type Signal = undefined | 'break' | 'continue' | { ret: Val };
type St = (f: Frame) => Signal;
interface Field { name: string; label: string; type: Type; isStatic: boolean; init?: Ex; line: number; invocable?: { label?: string } }
interface Method { name: string; params: { name: string; type: Type }[]; ret: Type | null; isStatic: boolean; body?: (f: Frame) => Signal; size: number; line: number }
interface Cls {
  name: string; key: string; outer?: Cls; sharing: 'with' | 'without' | 'inherited' | 'omitted'; exception: boolean;
  fields: Map<string, Field>; methods: Method[]; ctors: Method[]; inner: Map<string, Cls>; values?: Set<string>;
}
interface Scope { names: Map<string, { slot: number; type?: Type }>; parent?: Scope; cls: Cls; isStatic: boolean; count: { n: number } }

const PRIMITIVE = new Set(['string', 'id', 'integer', 'long', 'decimal', 'double', 'boolean', 'date', 'datetime', 'object', 'sobject']);
const EXCEPTIONS = new Set(['exception', 'queryexception', 'dmlexception', 'nullpointerexception', 'listexception', 'mathexception', 'stringexception',
  'sobjectexception', 'typeexception', 'limitexception', 'noaccessexception', 'illegalargumentexception', 'aurahandledexception']);
const TOKENS = new Set(['accesslevel', 'logginglevel', 'sobjectaccessdecision', 'accesstype']);
const RECORD_METHODS = new Set(['get', 'put', 'isset']);
const OTHER_METHODS = new Set(['getmessage', 'gettypename', 'getlinenumber', 'getrecords', 'isaccessible', 'isupdateable', 'iscreateable', 'isdeletable', 'getdescribe', 'name', 'tostring', 'ordinal']);

const lc = (s: string) => s.toLowerCase();
const simple = (name: string): Type => ({ name: lc(name), label: name, args: [] });
const recordFrom = (object: string): Rec => ({ k: 'record', object, fields: new Map(), dirty: new Set(), children: new Map() });

export function compile(source: string, org: Org, apiVersion: number): Program {
  if (!source.trim()) throw new CannotCheck('The class is empty. Paste an Apex class with an @InvocableMethod.');
  const tree = parseClass(source).typeDeclaration();
  const top = tree.classDeclaration();
  if (!top) throw new CannotCheck('Paste an Apex class. Triggers and interfaces are not agent actions.', 1);
  const lines = source.split('\n');
  const bodies: (() => void)[] = [];
  let entry: { cls: Cls; method: Method; label: string } | undefined;
  const stop = (node: { start: { line: number } }, message: string): never => {
    throw new CannotCheck(`Line ${node.start.line}: ${message}`, node.start.line);
  };
  const notRun = (node: { start: { line: number } }, what: string) => stop(node, `${what} is not run by this checker, so it cannot vouch for this class.`);

  const main = declare(top, tree.modifier_list());
  const all = new Map<string, Cls>();
  for (const c of [main, ...main.inner.values()]) all.set(c.key, c);
  for (const build of bodies) build();

  function mods(list: ModifierContext[]) { return list.filter((m) => !m.annotation()).map((m) => lc(m.getText())); }
  function annotation(list: ModifierContext[], name: string) {
    const a = list.map((m) => m.annotation()).find((x) => x && lc(x.id().getText()) === name);
    if (!a) return undefined;
    const pairs = Object.fromEntries((a.elementValuePairs()?.elementValuePair_list() ?? []).map((p) => {
      const raw = p.elementValue().getText();
      return [lc(p.id().getText()), raw.startsWith("'") ? unquote(raw) : raw];
    }));
    return pairs as Record<string, string | undefined>;
  }

  function declare(c: ClassDeclarationContext, modifiers: ModifierContext[], outer?: Cls): Cls {
    const name = c.id().getText();
    const words = mods(modifiers);
    const parent = c.EXTENDS() ? lc(c.typeRef().getText()).replace(/^system\./, '') : '';
    if (parent && !EXCEPTIONS.has(parent)) notRun(c, `Inheriting from ${c.typeRef().getText()}`);
    const cls: Cls = {
      name, key: outer ? `${outer.key}.${lc(name)}` : lc(name), outer, exception: !!parent,
      sharing: words.includes('withsharing') ? 'with' : words.includes('withoutsharing') ? 'without' : words.includes('inheritedsharing') ? 'inherited' : 'omitted',
      fields: new Map(), methods: [], ctors: [], inner: new Map(),
    };
    for (const d of c.classBody().classBodyDeclaration_list()) {
      if (d.SEMI()) continue;
      const m = d.memberDeclaration();
      if (!m) { notRun(d, 'An initialiser block'); continue; }
      const w = mods(d.modifier_list());
      const isStatic = w.includes('static');
      if (m.classDeclaration()) {
        if (outer) notRun(m, 'A class inside an inner class');
        const inner = declare(m.classDeclaration(), d.modifier_list(), cls);
        cls.inner.set(lc(inner.name), inner);
      } else if (m.enumDeclaration()) {
        const e = m.enumDeclaration();
        const key = lc(e.id().getText());
        cls.inner.set(key, { name: e.id().getText(), key: `${cls.key}.${key}`, outer: cls, exception: false, sharing: 'omitted', fields: new Map(), methods: [], ctors: [], inner: new Map(), values: new Set((e.enumConstants()?.id_list() ?? []).map((i) => i.getText().toUpperCase())) });
      } else if (m.methodDeclaration()) bodies.push(() => method(cls, m.methodDeclaration(), isStatic, d.modifier_list()));
      else if (m.constructorDeclaration()) {
        const k = m.constructorDeclaration();
        bodies.push(() => {
          const params = parameters(k.formalParameters());
          const ctor: Method = { name: '<init>', params, ret: null, isStatic: false, size: 0, line: k.start.line };
          cls.ctors.push(ctor);
          bodies.push(() => fill(ctor, cls, k.block()));
        });
      } else if (m.fieldDeclaration() || m.propertyDeclaration()) {
        const p = m.propertyDeclaration();
        if (p && p.propertyBlock_list().some((b) => b.getter()?.block() || b.setter()?.block())) notRun(p, 'A property with its own code');
        const inv = annotation(d.modifier_list(), 'invocablevariable');
        bodies.push(() => {
          const items = p ? [{ id: p.id().getText(), init: null, at: p }] : m.fieldDeclaration().variableDeclarators().variableDeclarator_list()
            .map((v) => ({ id: v.id().getText(), init: v.expression(), at: v }));
          const type = typeOf(p ? p.typeRef() : m.fieldDeclaration().typeRef(), cls);
          for (const it of items) {
            const field: Field = { name: it.id, label: inv?.label ?? it.id, type, isStatic, line: it.at.start.line, invocable: inv && { label: inv.label } };
            cls.fields.set(lc(it.id), field);
            if (it.init) bodies.push(() => { field.init = cast(expr(it.init!, rootScope(cls, isStatic)), type, it.at); });
          }
        });
      } else notRun(m, 'This member');
    }
    return cls;
  }

  function parameters(p: FormalParametersContext) {
    return (p.formalParameterList()?.formalParameter_list() ?? []).map((x) => ({ name: x.id().getText(), ref: x.typeRef() }))
      .map(({ name, ref }) => ({ name, type: typeOf(ref, main) }));
  }

  function method(cls: Cls, d: MethodDeclarationContext, isStatic: boolean, modifiers: ModifierContext[]) {
    const m: Method = { name: lc(d.id().getText()), params: parameters(d.formalParameters()), ret: d.VOID() ? null : typeOf(d.typeRef(), cls), isStatic, size: 0, line: d.start.line };
    cls.methods.push(m);
    if (!d.block()) stop(d, 'the method has no body.');
    if (annotation(modifiers, 'future')) notRun(d, 'An @future method');
    const inv = annotation(modifiers, 'invocablemethod');
    if (inv) {
      if (entry) stop(d, 'a class may have only one @InvocableMethod.');
      if (inv.callout === 'true') notRun(d, 'A callout');
      if (!isStatic || cls.outer) stop(d, '@InvocableMethod must be on a static method of the outer class.');
      entry = { cls, method: m, label: inv.label ?? d.id().getText() };
    }
    bodies.push(() => fill(m, cls, d.block()));
  }

  function fill(m: Method, cls: Cls, block: BlockContext) {
    const scope = rootScope(cls, m.isStatic);
    for (const p of m.params) define(scope, p.name, p.type, block);
    const body = blockOf(block, scope, m.ret);
    m.size = scope.count.n;
    m.body = body;
  }

  // ---- types and scopes

  function findClass(name: string, from: Cls): Cls | undefined {
    const parts = lc(name).split('.');
    if (parts.length === 2) return parts[0] === main.key ? main.inner.get(parts[1]) : undefined;
    if (parts.length > 2) return undefined;
    return from.inner.get(parts[0]) ?? from.outer?.inner.get(parts[0]) ?? main.inner.get(parts[0]) ?? (main.key === parts[0] ? main : undefined);
  }

  function typeOf(ref: TypeRefContext, cls: Cls): Type {
    const names = ref.typeName_list();
    const last = names[names.length - 1];
    let type: Type;
    if (last.LIST() || last.SET() || last.MAP()) {
      const args = last.typeArguments()?.typeList().typeRef_list().map((t) => typeOf(t, cls)) ?? [];
      const base = last.LIST() ? 'List' : last.SET() ? 'Set' : 'Map';
      if (args.length !== (base === 'Map' ? 2 : 1)) stop(ref, `${base} needs its element types.`);
      type = { name: lc(base), label: `${base}<${args.map((a) => a.label).join(', ')}>`, args };
    } else type = namedType(names.map((n) => n.getText()).join('.'), cls, ref);
    if (ref.arraySubscripts()?.LBRACK_list().length) return { name: 'list', label: `List<${type.label}>`, args: [type] };
    return type;
  }

  function namedType(raw: string, cls: Cls, node: { start: { line: number } }): Type {
    const name = raw.replace(/^(System|Schema)\./i, '');
    const own = findClass(raw, cls);
    if (own) return { name: `class:${own.key}`, label: own.name, args: [] };
    const object = org.objects.get(lc(name));
    if (object) return simple(object.name);
    if (PRIMITIVE.has(lc(name)) || EXCEPTIONS.has(lc(name)) || TOKENS.has(lc(name))) return simple(name);
    if (/__(c|mdt|e|b|x)$/i.test(name)) return stop(node, `the object ${name} is not in the org records. Add it under Org records.`);
    return notRun(node, `The type ${raw}`);
  }

  function rootScope(cls: Cls, isStatic: boolean): Scope { return { names: new Map(), cls, isStatic, count: { n: 0 } }; }
  function child(parent: Scope): Scope { return { ...parent, names: new Map(), parent }; }
  function define(scope: Scope, name: string, type: Type | undefined, node: { start: { line: number } }) {
    if (find(scope, name)) stop(node, `the variable ${name} is declared twice.`);
    const slot = scope.count.n++;
    scope.names.set(lc(name), { slot, type });
    return slot;
  }
  function find(scope: Scope | undefined, name: string): { slot: number; type?: Type } | undefined {
    for (let s = scope; s; s = s.parent) { const hit = s.names.get(lc(name)); if (hit) return hit; }
    return undefined;
  }
  /** A field reached by its bare name: from the class itself or, when static, from the outer class. */
  function findField(scope: Scope, name: string): { cls: Cls; field: Field } | undefined {
    const own = scope.cls.fields.get(lc(name));
    if (own) return { cls: scope.cls, field: own };
    const outer = scope.cls.outer?.fields.get(lc(name));
    return outer?.isStatic ? { cls: scope.cls.outer!, field: outer } : undefined;
  }

  // ---- statements

  function blockOf(b: BlockContext, scope: Scope, ret: Type | null): St {
    const inner = child(scope);
    return sequence(b.statement_list().map((s) => statement(s, inner, ret)));
  }
  function sequence(all: St[]): St {
    return (f) => {
      for (const s of all) { const r = s(f); if (r) return r; }
      return undefined;
    };
  }
  function statement(s: StatementContext, scope: Scope, ret: Type | null): St {
    const line = s.start.line;
    const run = rawStatement(s, scope, ret);
    return (f) => {
      tick(f.m);
      try { return run(f); } catch (e) {
        if (e instanceof Thrown) e.line ??= line;
        throw e;
      }
    };
  }
  function local(d: LocalVariableDeclarationContext, scope: Scope): St {
    const type = typeOf(d.typeRef(), scope.cls);
    return sequence(d.variableDeclarators().variableDeclarator_list().map((v) => {
      const init = v.expression() ? cast(expr(v.expression(), scope), type, v) : () => NULL;
      const slot = define(scope, v.id().getText(), type, v);
      return (f) => { f.v[slot] = init(f); return undefined; };
    }));
  }
  function truth(e: ExpressionContext, scope: Scope): (f: Frame) => boolean {
    const x = expr(e, scope);
    return (f) => isTrue(x(f));
  }
  function loop(test: (f: Frame) => boolean, body: St, after?: St, first = false): St {
    return (f) => {
      for (let start = first; start || test(f); start = false) {
        tick(f.m);
        const r = body(f);
        if (r === 'break') break;
        if (r && r !== 'continue') return r;
        after?.(f);
      }
      return undefined;
    };
  }

  function rawStatement(s: StatementContext, scope: Scope, ret: Type | null): St {
    if (s.block()) return blockOf(s.block(), scope, ret);
    if (s.localVariableDeclarationStatement()) return local(s.localVariableDeclarationStatement().localVariableDeclaration(), scope);
    if (s.expressionStatement()) { const x = expr(s.expressionStatement().expression(), scope); return (f) => { x(f); return undefined; }; }
    if (s.ifStatement()) {
      const i = s.ifStatement();
      const test = truth(i.parExpression().expression(), scope);
      const [yes, no] = i.statement_list().map((x) => statement(x, child(scope), ret));
      return (f) => (test(f) ? yes(f) : no?.(f));
    }
    if (s.returnStatement()) {
      const e = s.returnStatement().expression();
      if (e && !ret) stop(s, 'a void method returns a value.');
      if (!e && ret) stop(s, 'the return needs a value.');
      const x = e ? cast(expr(e, scope), ret!, s) : () => NULL;
      return (f) => ({ ret: x(f) });
    }
    if (s.breakStatement()) return () => 'break';
    if (s.continueStatement()) return () => 'continue';
    if (s.whileStatement()) {
      const w = s.whileStatement();
      return loop(truth(w.parExpression().expression(), scope), w.statement() ? statement(w.statement(), child(scope), ret) : () => undefined);
    }
    if (s.doWhileStatement()) {
      const w = s.doWhileStatement();
      return loop(truth(w.parExpression().expression(), scope), blockOf(w.block(), scope, ret), undefined, true);
    }
    if (s.forStatement()) {
      const c = s.forStatement().forControl();
      const inner = child(scope);
      const each_ = c.enhancedForControl();
      if (each_) {
        const over = expr(each_.expression(), scope);
        const type = typeOf(each_.typeRef(), scope.cls);
        const slot = define(inner, each_.id().getText(), type, each_);
        const body = s.forStatement().statement() ? statement(s.forStatement().statement(), child(inner), ret) : () => undefined;
        return (f) => {
          const v = over(f);
          // `for (List<X> batch : [SELECT ...])` hands the rows over in lists of 200.
          const items = type.name === 'list' && v.k === 'list' && v.fromQuery ? chunk(v.items, 200).map((x) => list(x, type.args[0])) : each(v);
          for (const item of items) {
            tick(f.m);
            f.v[slot] = coerce(item, type, each_.start.line);
            const r = body(f);
            if (r === 'break') break;
            if (r && r !== 'continue') return r;
          }
          return undefined;
        };
      }
      const init = c.forInit();
      const start: St = init?.localVariableDeclaration() ? local(init.localVariableDeclaration(), inner) : effects(init?.expressionList()?.expression_list() ?? [], inner);
      const test = c.expression() ? truth(c.expression(), inner) : () => true;
      const after = effects(c.forUpdate()?.expressionList().expression_list() ?? [], inner);
      const run = loop(test, s.forStatement().statement() ? statement(s.forStatement().statement(), child(inner), ret) : () => undefined, after);
      return (f) => { start(f); return run(f); };
    }
    if (s.throwStatement()) {
      const x = expr(s.throwStatement().expression(), scope);
      return (f) => {
        const v = x(f);
        if (v.k !== 'token' || !(v.data instanceof Thrown)) return stop(s, 'only an exception can be thrown.');
        throw v.data;
      };
    }
    if (s.tryStatement()) {
      const t = s.tryStatement();
      const body = blockOf(t.block(), scope, ret);
      const catches = t.catchClause_list().map((c) => {
        const inner = child(scope);
        const type = namedType(c.qualifiedName().getText(), scope.cls, c);
        const slot = define(inner, c.id().getText(), type, c);
        return { type, slot, run: blockOf(c.block(), inner, ret) };
      });
      const last = t.finallyBlock() ? blockOf(t.finallyBlock().block(), scope, ret) : undefined;
      return (f) => {
        let signal: Signal;
        let pending: unknown;
        try { signal = body(f); } catch (e) {
          pending = e;
          const hit = e instanceof Thrown && e.type !== 'LimitException'
            && catches.find((c) => c.type.name === 'exception' || lc(c.type.label) === lc(e.type));
          if (hit) {
            pending = undefined;
            f.v[hit.slot] = { k: 'token', what: 'exception', name: (e as Thrown).type, data: e };
            try { signal = hit.run(f); } catch (e2) { pending = e2; }
          }
        }
        // A limit ends the transaction: nothing after it runs, not even finally.
        if (last && !(pending instanceof CannotCheck) && !(pending instanceof Thrown && pending.type === 'LimitException')) {
          const r = last(f);
          if (r) return r;
        }
        if (pending) throw pending;
        return signal;
      };
    }
    if (s.switchStatement()) {
      const w = s.switchStatement();
      const on = expr(w.expression(), scope);
      const arms = w.whenControl_list().map((c) => {
        const v = c.whenValue();
        if (v.typeRef()) notRun(c, 'A switch on types');
        const texts = v.ELSE() ? null : v.whenLiteral_list().map((l) => l.getText().replace(/^\((.*)\)$/, '$1'));
        return { texts, run: blockOf(c.block(), scope, ret) };
      });
      return (f) => {
        const v = on(f);
        const arm = arms.find((a) => a.texts?.some((t) => (t.startsWith("'") ? v.k === 'string' && v.v === unquote(t) : lc(t) === lc(show(v)))))
          ?? arms.find((a) => !a.texts);
        return arm?.run(f);
      };
    }
    const dml = s.insertStatement() ?? s.updateStatement() ?? s.deleteStatement() ?? s.upsertStatement();
    if (dml) {
      const kind = s.insertStatement() ? 'insert' : s.updateStatement() ? 'update' : s.deleteStatement() ? 'delete' : 'upsert';
      if (s.upsertStatement()?.qualifiedName()) notRun(s, 'An upsert by external Id');
      const x = expr(dml.expression(), scope);
      const level: AccessLevelContext | null = dml.accessLevel();
      const mode = level ? (level.USER() ? 'user' : 'system') : undefined;
      return (f) => { write(f, kind, x(f), mode, s.start.line); return undefined; };
    }
    return notRun(s, `"${s.start.text}"`);
  }
  function effects(all: ExpressionContext[], scope: Scope): St {
    const xs = all.map((e) => expr(e, scope));
    return (f) => { for (const x of xs) x(f); return undefined; };
  }

  // ---- expressions

  function typed(run: (f: Frame) => Val, t?: Type): Ex { const x = run as Ex; x.t = t; return x; }
  function cast(x: Ex, type: Type, node: { start: { line: number } }): Ex {
    const line = node.start.line;
    return typed((f) => coerce(x(f), type, line), type);
  }

  /** The identifiers of `a.b.c`, or null when a call or an operator is in the way. */
  function chain(e: ExpressionContext): string[] | null {
    if (e instanceof PrimaryExpressionContext && e.primary() instanceof IdPrimaryContext) return [e.getText()];
    if (e instanceof DotExpressionContext && e.anyId()) { const left = chain(e.expression()); return left && [...left, e.anyId().getText()]; }
    return null;
  }

  function expr(e: ExpressionContext, scope: Scope): Ex {
    if (e instanceof SubExpressionContext) return expr(e.expression(), scope);
    if (e instanceof PrimaryExpressionContext) {
      const p = e.primary();
      if (p instanceof LiteralPrimaryContext) { const v = literal(p.literal()); return typed(() => v, v.k === 'null' ? undefined : simple(v.k)); }
      if (p instanceof IdPrimaryContext) return variable(p.getText(), scope, e);
      if (p instanceof ThisPrimaryContext) {
        if (scope.isStatic) stop(e, '"this" cannot be used in a static method.');
        return typed((f) => f.self!, { name: `class:${scope.cls.key}`, label: scope.cls.name, args: [] });
      }
      if (p instanceof SoqlPrimaryContext) return staticQuery(p, scope);
      return notRun(e, `"${e.getText().slice(0, 40)}"`);
    }
    if (e instanceof DotExpressionContext) return e.dotMethodCall() ? methodCall(e, scope) : property(e, scope);
    if (e instanceof MethodCallExpressionContext) {
      const c = e.methodCall();
      if (!c.id()) notRun(e, 'A chained constructor');
      const args = (c.expressionList()?.expression_list() ?? []).map((a) => expr(a, scope));
      const name = lc(c.id().getText());
      const owner = [scope.cls, scope.cls.outer].find((k) => k?.methods.some((m) => m.name === name && m.params.length === args.length));
      if (!owner) return stop(e, `there is no method ${c.id().getText()} with ${args.length} argument${args.length === 1 ? '' : 's'}.`);
      return userCall(owner, name, args, (f) => f.self, e);
    }
    if (e instanceof NewExpressionContext) return creation(e, scope);
    if (e instanceof AssignExpressionContext) return assignment(e, scope);
    if (e instanceof CastExpressionContext) {
      const type = typeOf(e.typeRef(), scope.cls);
      const x = expr(e.expression(), scope);
      return typed((f) => {
        try { return coerce(x(f), type, e.start.line); } catch (err) {
          if (err instanceof CannotCheck) throw new Thrown('TypeException', `Invalid conversion to ${type.label}`);
          throw err;
        }
      }, type);
    }
    if (e instanceof CondExpressionContext) {
      const [c, a, b] = e.expression_list();
      const test = truth(c, scope), yes = expr(a, scope), no = expr(b, scope);
      return typed((f) => (test(f) ? yes(f) : no(f)), yes.t ?? no.t);
    }
    if (e instanceof CoalExpressionContext) {
      const [a, b] = e.expression_list().map((x) => expr(x, scope));
      return typed((f) => { const v = a(f); return isNull(v) ? b(f) : v; }, a.t ?? b.t);
    }
    if (e instanceof LogAndExpressionContext || e instanceof LogOrExpressionContext) {
      const [a, b] = e.expression_list().map((x) => expr(x, scope));
      const and = e instanceof LogAndExpressionContext;
      return typed((f) => {
        const x = a(f);
        if (isTrue(x) !== and) return x;
        const y = b(f);
        return bool(isTrue(y), mergeSources(x, y));
      }, simple('Boolean'));
    }
    if (e instanceof EqualityExpressionContext) {
      const [a, b] = e.expression_list().map((x) => expr(x, scope));
      const want = !!(e.EQUAL() || e.TRIPLEEQUAL());
      return typed((f) => { const x = a(f), y = b(f); return bool(same(x, y) === want, isPrim(x) && isPrim(y) ? mergeSources(x, y) : []); }, simple('Boolean'));
    }
    if (e instanceof CmpExpressionContext) {
      const [a, b] = e.expression_list().map((x) => expr(x, scope));
      const op = `${e.GT() ? '>' : '<'}${e.ASSIGN() ? '=' : ''}`;
      return typed((f) => {
        const x = a(f), y = b(f);
        if (!isPrim(x) || !isPrim(y)) return stop(e, 'these values cannot be compared.');
        if (x.v === null || y.v === null) return bool(false, mergeSources(x, y));
        return bool(op === '>' ? x.v > y.v : op === '<' ? x.v < y.v : op === '>=' ? x.v >= y.v : x.v <= y.v, mergeSources(x, y));
      }, simple('Boolean'));
    }
    if (e instanceof Arth1ExpressionContext || e instanceof Arth2ExpressionContext) {
      const [a, b] = e.expression_list().map((x) => expr(x, scope));
      const op = e instanceof Arth1ExpressionContext ? (e.MUL() ? '*' : '/') : e.ADD() ? '+' : '-';
      const t = op === '+' && (a.t?.name === 'string' || b.t?.name === 'string') ? simple('String') : undefined;
      return typed((f) => arithmetic(op, a(f), b(f), e.start.line), t);
    }
    if (e instanceof NegExpressionContext) {
      if (!e.BANG()) notRun(e, '"~"');
      const x = expr(e.expression(), scope);
      return typed((f) => { const v = x(f); return bool(!isTrue(v), mergeSources(v)); }, simple('Boolean'));
    }
    if (e instanceof PreOpExpressionContext || e instanceof PostOpExpressionContext) {
      const target = e.expression();
      const x = expr(target, scope);
      const pre = e instanceof PreOpExpressionContext;
      if (pre && e.SUB()) return typed((f) => arithmetic('-', int(0), x(f), e.start.line), x.t);
      if (pre && e.ADD()) return x;
      const store = place(target, scope);
      const delta = e.INC() ? 1 : -1;
      return typed((f) => {
        const before = x(f);
        const after = arithmetic('+', before, int(delta), e.start.line);
        store(f, after);
        return pre ? after : before;
      }, x.t);
    }
    if (e instanceof ArrayExpressionContext) {
      const [a, b] = e.expression_list().map((x) => expr(x, scope));
      return typed((f) => callMethod(a(f), 'get', [b(f)])!, a.t?.name === 'list' ? a.t.args[0] : undefined);
    }
    return notRun(e, `"${e.getText().slice(0, 40)}"`);
  }

  function variable(name: string, scope: Scope, e: ExpressionContext): Ex {
    const hit = find(scope, name);
    if (hit) return typed((f) => f.v[hit.slot], hit.type);
    const field = findField(scope, name);
    if (!field) return stop(e, `Variable does not exist: ${name}.`);
    if (field.field.isStatic) return typed((f) => statics(f, field.cls).get(lc(name))!, field.field.type);
    if (scope.isStatic) stop(e, `${name} is not static and cannot be used here.`);
    return typed((f) => f.self!.fields.get(lc(name))!, field.field.type);
  }

  function statics(f: Frame, cls: Cls): Map<string, Val> {
    let values = f.m.statics.get(cls.key);
    if (!values) {
      values = new Map();
      f.m.statics.set(cls.key, values);
      for (const [key, d] of cls.fields) if (d.isStatic) values.set(key, NULL);
      for (const [key, d] of cls.fields) if (d.isStatic && d.init) values.set(key, d.init({ m: f.m, v: [], self: null, sharing: sharingOf(cls, f.sharing) }));
    }
    return values;
  }

  function property(e: DotExpressionContext, scope: Scope): Ex {
    const names = chain(e);
    if (names && !find(scope, names[0]) && !findField(scope, names[0])) {
      const constant = staticProperty(names, scope);
      if (constant) return constant;
    }
    const name = e.anyId().getText();
    const left = expr(e.expression(), scope);
    const safe = !!e.QUESTIONDOT();
    const t = memberType(left.t, name, e);
    return typed((f) => {
      const v = unwrap(left(f));
      if (safe && isNull(v)) return v;
      return getField(v, name, e.start.line);
    }, t);
  }

  function staticProperty(names: string[], scope: Scope): Ex | undefined {
    const path = lc(names.join('.')).replace(/^(system|schema)\./, '');
    const level = /^(accesslevel|accesstype|logginglevel)\.(\w+)$/.exec(path);
    if (level) return typed(() => ({ k: 'token', what: level[1], name: level[2].toUpperCase() }), simple(level[1]));
    const describe = /^sobjecttype\.(\w+)(?:\.fields\.(\w+))?$/.exec(path) ?? /^(\w+)\.sobjecttype()$/.exec(path);
    if (describe) {
      const object = org.objects.get(describe[1]);
      const field = describe[2] && object?.fields.get(describe[2]);
      if (!object || (describe[2] && !field)) return undefined;
      return typed(() => ({ k: 'token', what: 'describe', name: object.name, data: field ? field.name : null }));
    }
    const cls = findClass(names.slice(0, -1).join('.'), scope.cls);
    const last = names[names.length - 1];
    if (cls?.values?.has(last.toUpperCase())) return typed(() => ({ k: 'token', what: cls.key, name: last.toUpperCase() }), { name: `class:${cls.key}`, label: cls.name, args: [] });
    const field = cls?.fields.get(lc(last));
    return field?.isStatic ? typed((f) => statics(f, cls!).get(lc(last))!, field.type) : undefined;
  }

  /** What reading `name` gives, when the type on the left is known; an impossible name is refused here, before any run. */
  function memberType(t: Type | undefined, name: string, e: ExpressionContext): Type | undefined {
    const left = t?.name === 'list' && org.objects.has(t.args[0].name) ? t.args[0] : t;
    if (!left) return undefined;
    if (left.name.startsWith('class:')) {
      const field = all.get(left.name.slice(6))?.fields.get(lc(name));
      return field ? field.type : stop(e, `${left.label} has no variable ${name}.`);
    }
    const object = org.objects.get(left.name);
    if (!object) return undefined;
    const field = object.fields.get(lc(name));
    if (field) return simple({ Id: 'Id', Lookup: 'Id', Currency: 'Decimal', Number: 'Decimal', Checkbox: 'Boolean', Date: 'Date', DateTime: 'Datetime' }[field.type] ?? 'String');
    const parent = [...object.fields.values()].find((x) => lc(x.relationship ?? '') === lc(name));
    if (parent) return simple(parent.target!);
    const kids = [...org.objects.values()].find((o) => [...o.fields.values()].some((x) => lc(x.target ?? '') === left.name && lc(x.childName ?? `${o.name}s`) === lc(name)));
    if (kids) return { name: 'list', label: `List<${kids.name}>`, args: [simple(kids.name)] };
    return stop(e, `${object.name} has no field ${name}.`);
  }

  function getField(v: Val, name: string, line: number): Val {
    if (isNull(v)) throw new Thrown('NullPointerException', 'Attempt to de-reference a null object');
    const key = lc(name);
    if (v.k === 'object' && v.fields.has(key)) return v.fields.get(key)!;
    if (v.k === 'record') {
      const kids = v.children.get(key);
      if (kids) return kids;
      const value = v.fields.get(key);
      if (value) return value;
      if (v.queried) throw new Thrown('SObjectException', `SObject row was retrieved via SOQL without querying the requested field: ${v.object}.${name}`);
      return NULL;
    }
    throw new CannotCheck(`Line ${line}: ${name} cannot be read here.`, line);
  }

  function methodCall(e: DotExpressionContext, scope: Scope): Ex {
    const call = e.dotMethodCall();
    const label = call.anyId().getText();
    const name = lc(label);
    const args = (call.expressionList()?.expression_list() ?? []).map((a) => expr(a, scope));
    const names = chain(e.expression());
    if (names && !find(scope, names[0]) && !findField(scope, names[0])) {
      const fixed = staticCall(names, name, args, e, scope);
      if (fixed) return fixed;
    }
    const left = expr(e.expression(), scope);
    const safe = !!e.QUESTIONDOT();
    if (left.t?.name.startsWith('class:')) {
      const cls = all.get(left.t.name.slice(6))!;
      if (!cls.values && !cls.exception) {
        const call_ = userCall(cls, name, args, (f) => f.self, e);
        return typed((f) => {
          const self = left(f);
          if (isNull(self)) { if (safe) return self; throw new Thrown('NullPointerException', 'Attempt to de-reference a null object'); }
          return call_({ ...f, self: self as Inst });
        }, call_.t);
      }
    }
    if (!knownMethod(name) && !RECORD_METHODS.has(name) && !OTHER_METHODS.has(name)) notRun(e, `The method ${label}`);
    const result = left.t?.name === 'list' && name === 'get' ? left.t.args[0] : left.t?.name === 'map' && name === 'get' ? left.t.args[1]
      : left.t?.name === 'map' && name === 'values' ? { name: 'list', label: `List<${left.t.args[1].label}>`, args: [left.t.args[1]] } : undefined;
    const into = left.t && ['add', 'put', 'set'].includes(name) ? left.t : undefined;
    return typed((f) => {
      const self = left(f);
      if (safe && isNull(self)) return self;
      const values = args.map((a) => a(f));
      if (into && values.length) {
        if (into.name === 'list' || into.name === 'set') values[values.length - 1] = coerce(values[values.length - 1], into.args[0], e.start.line);
        if (into.name === 'map' && values.length === 2) { values[0] = coerce(values[0], into.args[0], e.start.line); values[1] = coerce(values[1], into.args[1], e.start.line); }
      }
      for (const v of values) if (v.k === 'list') tick(f.m, v.items.length); else if (v.k === 'set' || v.k === 'map') tick(f.m, v.items.size);
      const special = self.k === 'token' ? tokenMethod(f, self, name, e.start.line) : self.k === 'record' ? recordMethod(self, name, values, e.start.line) : undefined;
      const out = special ?? callMethod(self, name, values);
      if (!out) throw new CannotCheck(`Line ${e.start.line}: the method ${label} is not run by this checker on a value of type ${self.k}.`, e.start.line);
      return out;
    }, result);
  }

  function staticCall(names: string[], name: string, args: Ex[], e: DotExpressionContext, scope: Scope): Ex | undefined {
    const owner = names.join('.');
    const cls = findClass(owner, scope.cls);
    if (cls && !cls.values) return userCall(cls, name, args, () => null, e);
    const path = `${lc(owner).replace(/^(system|schema)\.(?=.)/, '')}.${name}`;
    const line = e.start.line;
    if (Object.hasOwn(STATIC, path)) {
      const types: Record<string, string> = { string: 'String', integer: 'Integer', id: 'Id', date: 'Date' };
      const t = path.startsWith('string.is') ? simple('Boolean') : types[path.split('.')[0]] && simple(types[path.split('.')[0]]);
      return typed((f) => STATIC[path](args.map((a) => a(f)), f.m.org.today), t || undefined);
    }
    if (path === 'database.query' || path === 'database.countquery' || path === 'database.querywithbinds') {
      const withMap = path.endsWith('binds');
      return typed((f) => {
        const [q, second, third] = args.map((a) => a(f));
        const level = withMap ? third : second;
        const mode = level?.k === 'token' && level.what === 'accesslevel' ? (level.name === 'USER_MODE' ? 'user' as const : 'system' as const) : undefined;
        const v = dynamicQuery(f, text(q), mode, line, scope, withMap ? second : undefined);
        return v;
      }, path === 'database.countquery' ? simple('Integer') : undefined);
    }
    const dml = /^database\.(insert|update|upsert|delete)$/.exec(path);
    if (dml) {
      return typed((f) => {
        const [records, ...rest] = args.map((a) => a(f));
        const level = rest.find((r) => r.k === 'token' && r.what === 'accesslevel');
        if (rest.some((r) => r.k === 'boolean' && r.v === false)) throw new CannotCheck(`Line ${line}: DML that allows partial success is not run by this checker.`, line);
        write(f, dml[1] as Dml, records, level?.k === 'token' ? (level.name === 'USER_MODE' ? 'user' : 'system') : undefined, line);
        return NULL;
      });
    }
    if (path === 'security.stripinaccessible') {
      return typed((f) => {
        const [level, records] = args.map((a) => a(f));
        if (level.k !== 'token' || level.what !== 'accesstype') return stop(e, 'stripInaccessible needs an AccessType.');
        const clean = each(records).map((r) => (r.k === 'record' ? strip(f.m.org, r, level.name) : r));
        return { k: 'token', what: 'decision', name: 'SObjectAccessDecision', data: list(clean) };
      });
    }
    if (path === 'limits.getqueries') return typed((f) => int(f.m.queryCount), simple('Integer'));
    if (path === 'limits.getlimitqueries') return typed(() => int(LIMITS.soql), simple('Integer'));
    if (staticProperty(names, scope)) return undefined;
    return notRun(e, `${owner}.${e.dotMethodCall().anyId().getText()}`);
  }

  function userCall(cls: Cls, name: string, args: Ex[], self: (f: Frame) => Inst | null, e: ExpressionContext): Ex {
    const candidates = cls.methods.filter((m) => m.name === name && m.params.length === args.length);
    if (!candidates.length) return stop(e, `${cls.name} has no method ${name} with ${args.length} argument${args.length === 1 ? '' : 's'}.`);
    return typed((f) => invoke(f, cls, candidates, args.map((a) => a(f)), self(f), e.start.line), candidates.length === 1 ? candidates[0].ret ?? undefined : undefined);
  }

  function invoke(f: Frame, cls: Cls, candidates: Method[], args: Val[], self: Inst | null, line: number): Val {
    let failure: unknown;
    for (const m of candidates) {
      let values: Val[];
      try { values = args.map((a, i) => coerce(a, m.params[i].type, line)); } catch (e) { failure = e; continue; }
      if (++f.m.depth > LIMITS.depth) throw new Thrown('LimitException', `Maximum stack depth reached: ${LIMITS.depth + 1}`, line);
      const v: Val[] = new Array(m.size).fill(NULL);
      values.forEach((x, i) => { v[i] = x; });
      try {
        const signal = m.body!({ m: f.m, v, self: m.isStatic ? null : self, sharing: sharingOf(cls, f.sharing) });
        return typeof signal === 'object' ? signal.ret : NULL;
      } finally { f.m.depth--; }
    }
    throw failure;
  }

  function sharingOf(cls: Cls, caller: boolean | undefined): boolean {
    if (cls.sharing === 'with') return true;
    if (cls.sharing === 'without') return false;
    if (caller !== undefined) return caller;
    return cls.sharing === 'inherited' || apiVersion >= 67;
  }

  function creation(e: NewExpressionContext, scope: Scope): Ex {
    const c = e.creator();
    const pairs = c.createdName().idCreatedNamePair_list();
    const last = pairs[pairs.length - 1];
    const raw = pairs.map((p) => p.anyId().getText()).join('.');
    const base = lc(raw);
    const args = (c.classCreatorRest()?.arguments()?.expressionList()?.expression_list() ?? []);
    if (base === 'list' || base === 'set' || base === 'map') {
      const types = last.typeList()?.typeRef_list().map((t) => typeOf(t, scope.cls)) ?? [];
      if (types.length !== (base === 'map' ? 2 : 1)) stop(e, `${raw} needs its element types.`);
      const type: Type = { name: base, label: `${raw}<${types.map((t) => t.label).join(', ')}>`, args: types };
      const from = args.map((a) => expr(a, scope));
      const items = (c.setCreatorRest()?.expression_list() ?? []).map((x) => cast(expr(x, scope), types[0], x));
      const entries = (c.mapCreatorRest()?.mapCreatorRestPair_list() ?? []).map((p) => {
        const [k, v] = p.expression_list();
        return [cast(expr(k, scope), types[0], p), cast(expr(v, scope), types[1], p)] as const;
      });
      return typed((f) => {
        const source = from[0]?.(f);
        if (base === 'map') {
          const m: Val = { k: 'map', items: new Map(), types: [types[0], types[1]] };
          if (source) fillMap(m, source);
          for (const [k, v] of entries) callMethod(m, 'put', [k(f), v(f)]);
          return m;
        }
        const values = [...(source && source.k !== 'integer' ? each(source) : []), ...items.map((x) => x(f))].map((v) => coerce(v, types[0], e.start.line));
        if (base === 'list') return list(values, types[0]);
        const s: Val = { k: 'set', items: new Map(), type: types[0] };
        for (const v of values) callMethod(s, 'add', [v]);
        return s;
      }, type);
    }
    if (c.arrayCreatorRest()) {
      const element = namedType(raw, scope.cls, e);
      const items = (c.arrayCreatorRest().arrayInitializer()?.expression_list() ?? []).map((x) => cast(expr(x, scope), element, x));
      const size = c.arrayCreatorRest().expression() ? expr(c.arrayCreatorRest().expression(), scope) : undefined;
      return typed((f) => list(size ? new Array(Math.min(num(size(f)), 10_000)).fill(NULL) : items.map((x) => x(f)), element), { name: 'list', label: `List<${element.label}>`, args: [element] });
    }
    const type = namedType(raw, scope.cls, e);
    const object = org.objects.get(type.name);
    if (object) {
      const sets = args.map((a) => {
        if (!(a instanceof AssignExpressionContext)) return stop(e, `new ${object.name}() takes Field = value pairs.`);
        const [left, right] = a.expression_list();
        const field = object.fields.get(lc(left.getText()));
        if (!field) return stop(a, `${object.name} has no field ${left.getText()}.`);
        return { field, x: cast(expr(right, scope), memberType(type, field.name, e)!, a) };
      });
      return typed((f) => {
        const rec = recordFrom(object.name);
        for (const s of sets) putField(rec, s.field.name, s.x(f));
        return rec;
      }, type);
    }
    const xs = args.map((a) => expr(a, scope));
    const own = type.name.startsWith('class:') ? all.get(type.name.slice(6))! : undefined;
    if (own?.exception || EXCEPTIONS.has(type.name)) {
      return typed((f) => {
        const [message] = xs.map((x) => x(f));
        const src: readonly Source[] = message ? mergeSources(message) : [];
        return { k: 'token', what: 'exception', name: type.label, data: new Thrown(type.label, message ? show(message) : 'Script-thrown exception', undefined, src) };
      }, type);
    }
    if (!own || own.values) return notRun(e, `new ${raw}()`);
    if (xs.length && !own.ctors.some((k) => k.params.length === xs.length)) stop(e, `${own.name} has no constructor with ${xs.length} arguments.`);
    return typed((f) => {
      const self: Inst = { k: 'object', cls: own.key, label: own.name, fields: new Map(), uid: ++f.m.uid };
      for (const [key, d] of own.fields) if (!d.isStatic) self.fields.set(key, NULL);
      for (const [key, d] of own.fields) if (!d.isStatic && d.init) self.fields.set(key, d.init({ ...f, v: [], self, sharing: sharingOf(own, f.sharing) }));
      const ctors = own.ctors.filter((k) => k.params.length === xs.length);
      if (ctors.length) invoke(f, own, ctors, xs.map((x) => x(f)), self, e.start.line);
      return self;
    }, type);
  }

  function assignment(e: AssignExpressionContext, scope: Scope): Ex {
    const [target, value] = e.expression_list();
    const store = place(target, scope);
    const right = expr(value, scope);
    if (e.ASSIGN()) return typed((f) => store(f, right(f)), right.t);
    const op = e.ADD_ASSIGN() ? '+' : e.SUB_ASSIGN() ? '-' : e.MUL_ASSIGN() ? '*' : e.DIV_ASSIGN() ? '/' : null;
    if (!op) return notRun(e, 'This assignment');
    const left = expr(target, scope);
    return typed((f) => store(f, arithmetic(op, left(f), right(f), e.start.line)), left.t);
  }

  /** Where an assignment lands: a variable, a field or a list position. */
  function place(e: ExpressionContext, scope: Scope): (f: Frame, v: Val) => Val {
    const line = e.start.line;
    if (e instanceof PrimaryExpressionContext && e.primary() instanceof IdPrimaryContext) {
      const name = e.getText();
      const hit = find(scope, name);
      if (hit) return (f, v) => (f.v[hit.slot] = hit.type ? coerce(v, hit.type, line) : v);
      const field = findField(scope, name);
      if (!field) return stop(e, `Variable does not exist: ${name}.`);
      if (!field.field.isStatic && scope.isStatic) stop(e, `${name} is not static and cannot be used here.`);
      return (f, v) => {
        const x = coerce(v, field.field.type, line);
        (field.field.isStatic ? statics(f, field.cls) : f.self!.fields).set(lc(name), x);
        return x;
      };
    }
    if (e instanceof ArrayExpressionContext) {
      const [l, i] = e.expression_list().map((x) => expr(x, scope));
      return (f, v) => { callMethod(l(f), 'set', [i(f), v]); return v; };
    }
    if (e instanceof DotExpressionContext && e.anyId()) {
      const names = chain(e);
      const cls = names && !find(scope, names[0]) ? findClass(names.slice(0, -1).join('.'), scope.cls) : undefined;
      const name = e.anyId().getText();
      const fixed = cls?.fields.get(lc(name));
      if (fixed?.isStatic) return (f, v) => { const x = coerce(v, fixed.type, line); statics(f, cls!).set(lc(name), x); return x; };
      const left = expr(e.expression(), scope);
      const t = memberType(left.t, name, e);
      return (f, v) => {
        const target = unwrap(left(f));
        if (isNull(target)) throw new Thrown('NullPointerException', 'Attempt to de-reference a null object');
        const x = t ? coerce(v, t, line) : v;
        if (target.k === 'record') putField(target, name, x);
        else if (target.k === 'object' && target.fields.has(lc(name))) target.fields.set(lc(name), x);
        else throw new CannotCheck(`Line ${line}: ${name} cannot be set here.`, line);
        return x;
      };
    }
    return stop(e, 'this cannot be assigned to.');
  }

  // ---- queries

  function staticQuery(p: SoqlPrimaryContext, scope: Scope): Ex {
    const node = p.soqlLiteral().query();
    const plan = planQuery<Frame>(node, { org, bind: (b) => expr(b, scope), fail: (m, line) => { throw new CannotCheck(`Line ${line}: ${m}${/not in the org records|No such column|no relationship|no child relationship/.test(m) ? ' If your org has it, add it under Org records.' : ''}`, line); } });
    if (plan.mode === 'enforced' && apiVersion >= 67) stop(p, 'WITH SECURITY_ENFORCED does not compile from API version 67.0. Use WITH USER_MODE.');
    const first = node.start.line, last = node.stop?.line ?? first;
    const shown = lines.slice(first - 1, last).join(' ').replace(/\s+/g, ' ').replace(/^.*?\[\s*(?=SELECT)/i, '').replace(/\s*\].*$/, '').trim();
    const type: Type = plan.count ? simple('Integer') : { name: 'list', label: `List<${plan.object.name}>`, args: [simple(plan.object.name)] };
    return typed((f) => execute(f, plan, shown, undefined, first), type);
  }

  function dynamicQuery(f: Frame, soql: string, level: 'user' | 'system' | undefined, line: number, scope: Scope, binds?: Val): Val {
    const fail = (m: string): never => { throw new Thrown('QueryException', m, line); };
    const { tree: q, error } = parse(soql, (p) => p.query());
    if (error) fail(`${error.message.slice(0, 120)} in: ${soql.slice(0, 160)}`);
    const plan = planQuery<Frame>(q, {
      org: f.m.org, fail, line,
      bind: (b) => {
        const name = b.getText();
        if (binds) return () => (binds.k === 'map' ? binds.items.get(`s:${name}`)?.[1] : undefined) ?? fail(`No value for the bind variable :${name}`);
        const hit = find(scope, name);
        return hit ? (g) => g.v[hit.slot] : fail(`Variable does not exist: ${name}`);
      },
    });
    if (plan.mode === 'enforced' && apiVersion >= 67) fail('WITH SECURITY_ENFORCED is not supported from API version 67.0.');
    return execute(f, plan, soql, level, line);
  }

  function execute(f: Frame, plan: ReturnType<typeof planQuery<Frame>>, shown: string, level: 'user' | 'system' | undefined, line: number): Val {
    const said = level ?? (plan.mode === 'enforced' ? 'system' : plan.mode);
    const mode = said ?? (apiVersion >= 67 ? 'user' : 'system');
    const modeFrom = plan.mode === 'enforced' ? 'WITH SECURITY_ENFORCED' : said ? 'set on the query' : `the default at API ${apiVersion}.0`;
    const access: Access = { user: mode === 'user', sharing: mode === 'user' || f.sharing, enforced: plan.mode === 'enforced' };
    if (++f.m.queryCount > LIMITS.soql) throw new Thrown('LimitException', `Too many SOQL queries: ${LIMITS.soql + 1}`, line);
    const { value, rows } = runQuery(plan, f.m.org, f, access, () => tick(f.m));
    f.m.rowCount += rows;
    if (f.m.rowCount > LIMITS.rows) throw new Thrown('LimitException', `Too many query rows: ${LIMITS.rows + 1}`, line);
    f.m.queries.push({ line, text: shown, mode, modeFrom, sharing: access.sharing, rows });
    return value;
  }

  // ---- writes

  type Dml = 'insert' | 'update' | 'upsert' | 'delete';
  function write(f: Frame, kind: Dml, records: Val, level: 'user' | 'system' | undefined, line: number) {
    const { org: o } = f.m;
    const user = (level ?? (apiVersion >= 67 ? 'user' : 'system')) === 'user';
    const sharing = user || f.sharing;
    const fail = (m: string): never => { throw new Thrown('DmlException', m, line); };
    const items = records.k === 'record' ? [records] : each(records);
    if (!items.length) return;
    if (++f.m.dmlCount > LIMITS.dml) throw new Thrown('LimitException', `Too many DML statements: ${LIMITS.dml + 1}`, line);
    const saved = new Set<string>();
    for (const r of items) {
      if (r.k !== 'record') return fail('Only records can be saved.');
      const idVal = r.fields.get('id');
      const id = idVal && isPrim(idVal) ? (idVal.v as string | null) : null;
      if (id && saved.has(id)) throw new Thrown('ListException', `Duplicate id in list: ${id}`, line);
      if (id) saved.add(id);
      const creating = kind === 'insert' || (kind === 'upsert' && !id);
      const may = objectPermission(o, r.object);
      const perm = creating ? may.create : kind === 'delete' ? may.delete : may.edit;
      if (user && !perm) fail(`The agent user may not ${creating ? 'create' : kind === 'delete' ? 'delete' : 'edit'} ${r.object} (user mode).`);
      if (creating && id) fail('A record with an Id cannot be inserted.');
      const changed = [...(r.dirty ?? [])].filter((k) => k !== 'id');
      const def = o.objects.get(lc(r.object))!;
      const locked = changed.find((k) => !canEditField(o, r.object, k));
      if (user && locked && kind !== 'delete') fail(`The agent user may not edit ${r.object}.${def.fields.get(locked)?.name ?? locked} (user mode).`);
      let row: Row;
      if (creating) {
        row = { id: `a99AG${String(o.rows.length).padStart(10, '0')}AAA`, object: r.object, agent: 'edit', values: new Map() };
        row.values.set('id', row.id);
        o.rows.push(row);
        r.fields.set('id', prim('id', row.id));
      } else {
        const found = findRow(o, id);
        if (!id || !found || found.object !== r.object) return fail(id ? `Invalid cross reference id: ${id}` : 'Id not specified in an update call');
        if (sharing && !canEditRow(o, found)) fail(`Insufficient access rights on ${rowName(o, id)}.`);
        row = found;
      }
      const before = creating ? null : ownerOf(o, row);
      const mayRow = creating || canEditRow(o, row);
      const record = rowName(o, row.id);
      if (kind === 'delete') {
        f.m.writes.push({ line, object: r.object, id: row.id, record, field: '(record deleted)', value: '', owners: [before], problem: !perm ? 'object' : mayRow ? undefined : 'record' });
        o.rows.splice(o.rows.indexOf(row), 1);
        continue;
      }
      for (const key of changed) { const v = r.fields.get(key)!; if (isPrim(v)) row.values.set(key, v.k === 'datetime' && v.v !== null ? new Date(v.v as number).toISOString() : v.v); }
      const owners = creating ? [ownerOf(o, row)] : [before, ownerOf(o, row)];
      for (const key of changed) {
        f.m.writes.push({
          line, object: r.object, id: row.id, record, field: def.fields.get(key)!.name, value: show(r.fields.get(key)!), owners,
          problem: !perm ? 'object' : !mayRow ? 'record' : canEditField(o, r.object, key) ? undefined : 'field',
        });
      }
    }
  }

  // ---- the invocable method

  if (!entry) throw new CannotCheck('The class has no method marked @InvocableMethod, so an agent cannot call it.', main.fields.size ? undefined : 1);
  const { cls: owner, method: call, label } = entry as { cls: Cls; method: Method; label: string };
  const element = call.params.length === 1 && call.params[0].type.name === 'list' ? call.params[0].type.args[0] : undefined;
  if (!element) throw new CannotCheck(`Line ${call.line}: an @InvocableMethod takes exactly one List.`, call.line);
  const slots = (type: Type, name: string): { wrapped: boolean; list: Slot[] } => {
    const c = all.get(type.name.replace('class:', ''));
    if (!type.name.startsWith('class:') || !c) return { wrapped: false, list: [{ name, label: name, type, line: call.line }] };
    const found = [...c.fields.values()].filter((x) => x.invocable && !x.isStatic).map((x) => ({ name: x.name, label: x.label, type: x.type, line: x.line }));
    if (!found.length) throw new CannotCheck(`${c.name} has no @InvocableVariable, so the agent cannot fill or read it.`);
    return { wrapped: true, list: found };
  };
  const ins = slots(element, call.params[0].name);
  for (const i of ins.list) if (!PRIMITIVE.has(i.type.name) || i.type.name === 'object' || i.type.name === 'sobject') throw new CannotCheck(`Line ${i.line}: the input ${i.name} is a ${i.type.label}. Only single text, number, date, checkbox and Id inputs are run here.`, i.line);
  if (call.ret && call.ret.name !== 'list') throw new CannotCheck(`Line ${call.line}: an @InvocableMethod returns a List or nothing.`, call.line);
  const outs = call.ret ? slots(call.ret.args[0], 'Result') : { wrapped: false, list: [] };
  const inputClass = ins.wrapped ? all.get(element.name.slice(6))! : undefined;

  return {
    className: main.name, label, line: call.line, wrapped: ins.wrapped, inputs: ins.list, outputs: outs.list, returnsWrapped: outs.wrapped,
    run(base, requests) {
      const m: Machine = { org: copyOrg(base), steps: 0, depth: 0, queryCount: 0, rowCount: 0, dmlCount: 0, queries: [], writes: [], statics: new Map(), uid: 0 };
      const frame: Frame = { m, v: [], self: null, sharing: sharingOf(owner, undefined) };
      try {
        const items = requests.map((r): Val => {
          if (!inputClass) return coerce(r[ins.list[0].name] ?? NULL, element, call.line);
          const inst: Inst = { k: 'object', cls: inputClass.key, label: inputClass.name, fields: new Map(), uid: ++m.uid };
          for (const [key, d] of inputClass.fields) if (!d.isStatic) inst.fields.set(key, d.init ? d.init({ ...frame, self: inst }) : NULL);
          for (const i of ins.list) inst.fields.set(lc(i.name), coerce(r[i.name] ?? NULL, i.type, i.line));
          return inst;
        });
        const returned = invoke(frame, owner, [call], [list(items, element)], null, call.line);
        return { returned: call.ret ? returned : undefined, queries: m.queries, writes: m.writes, dml: m.dmlCount };
      } catch (e) {
        const t = e instanceof RangeError ? new Thrown('LimitException', 'Maximum stack depth reached') : e;
        if (!(t instanceof Thrown)) throw e;
        // An uncaught exception rolls the transaction back, so nothing it wrote remains.
        return { error: t.message, errorLine: t.line, queries: m.queries, writes: [], dml: m.dmlCount };
      }
    },
  };
}

function tick(m: Machine, n = 1) {
  m.steps += n;
  if (m.steps > LIMITS.steps) throw new Thrown('LimitException', `The class does not finish: this checker stops at ${LIMITS.steps.toLocaleString('en-US')} steps, and an org at its CPU time limit`);
}

const chunk = <T>(items: T[], n: number): T[][] => Array.from({ length: Math.ceil(items.length / n) }, (_, i) => items.slice(i * n, i * n + n));

function literal(l: LiteralContext): Val {
  const t = l.getText();
  if (l.NULL()) return NULL;
  if (l.BooleanLiteral()) return bool(lc(t) === 'true');
  if (l.StringLiteral()) return str(unquote(t));
  if (l.IntegerLiteral() || l.LongLiteral()) return int(parseInt(t, 10));
  if (l.NumberLiteral()) return prim('decimal', parseFloat(t));
  throw new CannotCheck(`Line ${l.start.line}: this literal is not run by this checker.`, l.start.line);
}

function isTrue(v: Val): boolean {
  if (isNull(v)) throw new Thrown('NullPointerException', 'Attempt to de-reference a null object');
  return v.k === 'boolean' && v.v === true;
}

/** `==` in Apex ignores case for text, but not for Ids. */
function same(a: Val, b: Val): boolean {
  if (isPrim(a) && isPrim(b)) {
    if (a.v === null || b.v === null) return a.v === b.v;
    if (a.k === 'id' || b.k === 'id') return String(a.v).slice(0, 15) === String(b.v).slice(0, 15);
    return typeof a.v === 'string' && typeof b.v === 'string' ? lc(a.v) === lc(b.v) : a.v === b.v;
  }
  if (a.k === 'token' && b.k === 'token') return a.what === b.what && a.name === b.name;
  if (a.k === 'list' && b.k === 'list') return a.items.length === b.items.length && a.items.every((x, i) => same(x, b.items[i]));
  return a === b;
}

function arithmetic(op: string, a: Val, b: Val, line: number): Val {
  const src = mergeSources(a, b);
  if (op === '+' && (a.k === 'string' || b.k === 'string' || a.k === 'id' || b.k === 'id')) {
    const s = show(a) + show(b);
    if (s.length > MAX_TEXT) throw new Thrown('LimitException', 'Apex heap size too large');
    return str(s, src);
  }
  const x = num(a), y = num(b);
  const whole = a.k === 'integer' && b.k === 'integer';
  if (op === '/') {
    if (y === 0) throw new Thrown('MathException', 'Divide by 0', line);
    return whole ? int(Math.trunc(x / y), src) : prim('decimal', x / y, src);
  }
  const r = op === '+' ? x + y : op === '-' ? x - y : x * y;
  return whole ? int(r, src) : prim('decimal', Number(r.toPrecision(15)), src);
}

/** A query used where one record is wanted. */
function unwrap(v: Val): Val {
  if (v.k !== 'list' || !v.fromQuery) return v;
  if (!v.items.length) throw new Thrown('QueryException', 'List has no rows for assignment to SObject');
  if (v.items.length > 1) throw new Thrown('QueryException', 'List has more than 1 row for assignment to SObject');
  return v.items[0];
}

function coerce(v: Val, type: Type, line: number): Val {
  if (isNull(v) || type.name === 'object') return v;
  const wrong = (): never => { throw new CannotCheck(`Line ${line}: Illegal assignment from ${v.k} to ${type.label}.`, line); };
  switch (type.name) {
    case 'string': return v.k === 'string' ? v : v.k === 'id' ? str(v.v as string, v.src) : wrong();
    case 'id': return v.k === 'id' || v.k === 'string' ? toId(v) : wrong();
    case 'integer': case 'long': return v.k === 'integer' ? v : wrong();
    case 'decimal': case 'double': return v.k === 'decimal' ? v : v.k === 'integer' ? prim('decimal', v.v, v.src) : wrong();
    case 'boolean': case 'date': return v.k === type.name ? v : wrong();
    case 'datetime': return v.k === 'datetime' ? v : v.k === 'date' ? prim('datetime', Date.parse(v.v as string), v.src) : wrong();
    case 'list': case 'set': case 'map':
      if (v.k !== type.name) return wrong();
      return v.k === 'list' && v.fromQuery ? { ...v, items: v.items, fromQuery: undefined, type: type.args[0] } : v;
  }
  if (type.name.startsWith('class:')) return (v.k === 'object' && v.cls === type.name.slice(6)) || v.k === 'token' ? v : wrong();
  if (v.k === 'token') return v;
  const one = unwrap(v);
  if (one.k !== 'record') return wrong();
  return type.name === 'sobject' || lc(one.object) === type.name ? one : wrong();
}

function putField(rec: Rec, name: string, v: Val) {
  rec.fields.set(lc(name), v);
  rec.queried?.add(lc(name));
  (rec.dirty ??= new Set()).add(lc(name));
}

function strip(org: Org, r: Rec, level: string): Rec {
  const allowed = (object: string, key: string) => {
    const field = org.objects.get(lc(object))?.fields.get(key);
    return !field || (level === 'READABLE' ? canReadField(org, object, field.name) : canEditField(org, object, field.name));
  };
  const fields = new Map([...r.fields].filter(([k]) => allowed(r.object, k)).map(([k, v]) => [k, v.k === 'record' ? strip(org, v, level) : v]));
  const keep = (s?: Set<string>) => s && new Set([...s].filter((k) => fields.has(k)));
  const children = new Map([...r.children].map(([k, l]) => [k, { ...l, items: l.items.map((x) => (x.k === 'record' ? strip(org, x, level) : x)) }]));
  return { ...r, fields, queried: keep(r.queried), dirty: keep(r.dirty), children };
}

function recordMethod(r: Rec, name: string, args: Val[], line: number): Val | undefined {
  const key = args[0] && lc(show(args[0]));
  if (name === 'isset') return bool(r.fields.has(key));
  if (name === 'put') { putField(r, key, args[1]); return NULL; }
  if (name !== 'get') return undefined;
  const v = r.fields.get(key);
  if (v) return v;
  if (r.queried) throw new Thrown('SObjectException', `SObject row was retrieved via SOQL without querying the requested field: ${r.object}.${key}`, line);
  return NULL;
}

function tokenMethod(f: Frame, t: Extract<Val, { k: 'token' }>, name: string, line: number): Val | undefined {
  if (t.data instanceof Thrown) {
    if (name === 'getmessage') return str(t.data.text, t.data.src);
    if (name === 'gettypename') return str(t.data.type);
    if (name === 'getlinenumber') return int(t.data.line ?? line);
  }
  if (t.what === 'decision' && name === 'getrecords') return t.data as Val;
  if (t.what === 'describe') {
    const { org } = f.m;
    const field = t.data as string | null;
    const p = objectPermission(org, t.name);
    if (name === 'getdescribe') return t;
    if (name === 'isaccessible') return bool(field ? canReadField(org, t.name, field) : p.read);
    if (name === 'isupdateable') return bool(field ? p.edit && canEditField(org, t.name, field) : p.edit);
    if (name === 'iscreateable') return bool(field ? p.create && canEditField(org, t.name, field) : p.create);
    if (name === 'isdeletable') return bool(p.delete);
  }
  if (name === 'name' || name === 'tostring') return str(t.name);
  return undefined;
}
