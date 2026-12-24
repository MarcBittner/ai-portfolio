import {
  AssignExpressionContext, ClassDeclarationContext, DotExpressionContext, EnhancedForControlContext, ExpressionStatementContext,
  FieldDeclarationContext, ForStatementContext, LocalVariableDeclarationStatementContext, QueryContext, SoqlLiteralContext,
  StatementContext, Arth2ExpressionContext, SubQueryContext,
} from '@apexdevtools/apex-parser';
import { canReadField, type Org } from './org';
import { parseClass } from './parse';
import { check, type Binding, type CheckInput, type Report } from './check';

export type FixId = 'usermode' | 'customer' | 'bulk' | 'escape';
/** `waits` marks a fix that only makes sense once the query is tied to a customer. */
export interface Fix { id: FixId; title: string; detail: string; waits?: boolean }
export interface Fixed { source: string; bindings: Record<string, Binding> }

const FIXES: Fix[] = [
  { id: 'usermode', title: 'Run as the agent user', detail: 'Declares "with sharing", reads and saves in user mode, and drops fields the permission set does not allow.' },
  { id: 'customer', title: 'Tie it to the verified customer', detail: 'Takes the customer from the VerifiedCustomerId variable, never from the conversation, and filters by it.' },
  { id: 'bulk', title: 'Read once for all requests', detail: 'Moves the query out of the loop and answers every request, also when nothing is found.' },
  { id: 'escape', title: 'Escape text joined into a query', detail: 'Wraps the text in String.escapeSingleQuotes so it cannot end the quoted part of the query.' },
];
export const VERIFIED_INPUT = 'verifiedCustomerId';

/** The part of an ANTLR node this file needs. */
interface Node { start: { start: number; line: number }; stop?: { stop: number } | null; getText(): string; children?: readonly unknown[] | null; parentCtx?: unknown }
interface Edit { from: number; to: number; text: string }

function findAll<T>(root: Node, type: abstract new (...a: never[]) => T): T[] {
  const out: T[] = [];
  const walk = (n: Node) => { if (n instanceof type) out.push(n); for (const c of (n.children ?? []) as Node[]) if (c.start) walk(c); };
  walk(root);
  return out;
}
function above<T>(node: Node, type: abstract new (...a: never[]) => T): T | undefined {
  for (let n = node.parentCtx as Node | undefined; n; n = n.parentCtx as Node | undefined) if (n instanceof type) return n;
  return undefined;
}
const span = (n: Node) => ({ from: n.start.start, to: (n.stop?.stop ?? n.start.start) + 1 });

function apply(source: string, edits: Edit[]): string {
  let out = source;
  for (const e of [...edits].sort((a, b) => b.from - a.from)) out = out.slice(0, e.from) + e.text + out.slice(e.to);
  return out;
}
/** Widens a removal to the whole line when nothing else is on it. */
function wholeLine(source: string, s: { from: number; to: number }): Edit {
  let { from, to } = s;
  while (from > 0 && /[ \t]/.test(source[from - 1])) from--;
  while (to < source.length && /[ \t\r]/.test(source[to])) to++;
  return (from === 0 || source[from - 1] === '\n') && source[to] === '\n' ? { from, to: to + 1, text: '' } : { ...s, text: '' };
}

export function applyFix(input: CheckInput, id: FixId): Fixed | null {
  let tree: Node;
  try { tree = parseClass(input.source); } catch { return null; }
  const report = check(input);
  if (report.state === 'cannot') return null;
  const run = { usermode: userMode, customer: tieToCustomer, bulk: readOnce, escape: escapeText }[id];
  const out = run(input, tree, report);
  if (!out) return null;
  const same = out.source === input.source && JSON.stringify(out.bindings) === JSON.stringify(input.bindings);
  // A rewrite that no longer runs is worse than none.
  return same || check({ ...input, ...out }).state === 'cannot' ? null : out;
}

export function fixesFor(input: CheckInput): Fix[] {
  const tied = applyFix(input, 'customer');
  return FIXES.flatMap((f) => {
    if (f.id === 'customer' ? tied : applyFix(input, f.id)) return [f];
    return f.id === 'bulk' && tied && applyFix({ ...input, ...tied }, 'bulk') ? [{ ...f, waits: true }] : [];
  });
}

function userMode(input: CheckInput, tree: Node): Fixed | null {
  const { source, org } = input;
  const edits: Edit[] = [];
  const top = findAll(tree, ClassDeclarationContext)[0];
  const head = source.slice(0, top.start.start);
  const sharing = /\b(without|inherited)\s+sharing\b(?![\s\S]*\bsharing\b)/i.exec(head);
  if (sharing) edits.push({ from: sharing.index, to: sharing.index + sharing[0].length, text: 'with sharing' });
  else if (!/\bwith\s+sharing\b/i.test(head)) edits.push({ from: top.start.start, to: top.start.start, text: 'with sharing ' });

  const gone = new Set<string>();
  for (const q of findAll(tree, QueryContext)) {
    const w = q.withClause();
    if (w && !w.USER_MODE()) edits.push({ ...span(w), text: 'WITH USER_MODE' });
    if (!w) {
      const last = q.whereClause() ?? q.fromNameList();
      const at = span(last).to;
      const next = q.orderByClause() ?? q.limitClause() ?? q.offsetClause();
      const lineOf = next && next.start.line > last.start.line ? `\n${' '.repeat(next.start.column)}` : ' ';
      edits.push({ from: at, to: at, text: `${lineOf}WITH USER_MODE` });
    }
    const object = q.fromNameList().getText();
    const entries = q.selectList().selectEntry_list();
    const bad = entries.filter((e) => e.fieldName() && !readable(org, object, e.fieldName().getText()));
    if (bad.length && bad.length < entries.length) {
      const keep = entries.filter((e) => !bad.includes(e));
      edits.push({ ...span(q.selectList()), text: keep.map((e) => source.slice(span(e).from, span(e).to)).join(', ') });
      for (const b of bad) gone.add(b.getText().toLowerCase());
    }
  }

  // An output that only carried a dropped field goes with it.
  const emptied = new Set<string>();
  for (const s of findAll(tree, ExpressionStatementContext)) {
    const a = s.expression();
    if (!(a instanceof AssignExpressionContext)) continue;
    const [left, right] = a.expression_list();
    if (!(right instanceof DotExpressionContext) || !(left instanceof DotExpressionContext)) continue;
    const path = right.getText().toLowerCase().split('.').slice(1).join('.');
    if (!gone.has(path)) continue;
    edits.push(wholeLine(source, span(s)));
    emptied.add(left.anyId().getText().toLowerCase());
  }
  for (const f of findAll(tree, FieldDeclarationContext)) {
    const name = f.variableDeclarators().getText().toLowerCase();
    if (!emptied.has(name) || (source.toLowerCase().match(new RegExp(`\\b${name}\\b`, 'g')) ?? []).length !== 2) continue;
    const whole = f.parentCtx!.parentCtx!;
    edits.push(wholeLine(source, span(whole)));
  }

  let out = apply(source, edits);
  // Dynamic queries and saves are handled on the new text, where the positions above no longer count.
  out = modeOnCalls(out);
  return { source: out, bindings: input.bindings };
}

function modeOnCalls(source: string): string {
  const tree = parseClass(source);
  const edits: Edit[] = [];
  for (const d of findAll(tree, DotExpressionContext)) {
    if (!/^(system\.)?database$/i.test(d.expression().getText())) continue;
    const call = d.dotMethodCall();
    const args = call?.expressionList();
    if (!args || !/^(query|insert|update|upsert|delete|countquery)$/i.test(call.anyId().getText())) continue;
    const last = args.expression_list()[args.expression_list().length - 1];
    if (/user_mode$/i.test(last.getText())) continue;
    if (/system_mode$/i.test(last.getText())) edits.push({ ...span(last), text: 'AccessLevel.USER_MODE' });
    else edits.push({ from: span(args).to, to: span(args).to, text: ', AccessLevel.USER_MODE' });
  }
  for (const s of findAll(tree, StatementContext)) {
    const dml = s.insertStatement() ?? s.updateStatement() ?? s.upsertStatement() ?? s.deleteStatement();
    if (!dml || dml.accessLevel()?.USER()) continue;
    const level = dml.accessLevel();
    if (level) edits.push({ ...span(level), text: 'as user' });
    else edits.push({ from: dml.expression().start.start, to: dml.expression().start.start, text: 'as user ' });
  }
  return apply(source, edits);
}

function readable(org: Org, object: string, path: string): boolean {
  const parts = path.split('.');
  let at = org.objects.get(object.toLowerCase());
  for (const p of parts.slice(0, -1)) {
    const lookup = [...(at?.fields.values() ?? [])].find((f) => f.relationship?.toLowerCase() === p.toLowerCase());
    if (!at || !lookup || !canReadField(org, at.name, lookup.name)) return false;
    at = org.objects.get(lookup.target!.toLowerCase());
  }
  return !!at && canReadField(org, at.name, at.fields.get(parts[parts.length - 1].toLowerCase())?.name ?? '');
}

/** The loop `for (Request req : requests)` that a node sits in. */
function requestLoop(node: Node, tree: Node): { loop: ForStatementContext; control: EnhancedForControlContext } | undefined {
  const requests = findAll(tree, EnhancedForControlContext).map((c) => c.typeRef().getText().toLowerCase());
  for (let loop = above(node, ForStatementContext); loop; loop = above(loop, ForStatementContext)) {
    const control = loop.forControl().enhancedForControl();
    if (control && requests.includes(control.typeRef().getText().toLowerCase()) && inputClass(tree)?.toLowerCase() === control.typeRef().getText().toLowerCase()) return { loop, control };
  }
  return undefined;
}
function inputClass(tree: Node): string | undefined {
  return findAll(tree, FieldDeclarationContext).filter((f) => /@invocablevariable/i.test(f.parentCtx!.parentCtx!.getText()))
    .map((f) => above(f, ClassDeclarationContext)!.id().getText())[0];
}

function tieToCustomer(input: CheckInput, tree: Node, report: Report): Fixed | null {
  const { source, org } = input;
  // A contact Id that already is an input only needs the right wiring.
  const loose = report.inputs.find((i) => i.by === 'model' && i.kind === 'Contact.Id' && i.type === 'id');
  if (loose) return { source, bindings: { ...input.bindings, [loose.name]: 'variable' } };
  if (report.inputs.some((i) => i.by === 'variable')) return null;

  const edits: Edit[] = [];
  for (const q of findAll(tree, QueryContext)) {
    if (above(q, SubQueryContext)) continue;
    const object = org.objects.get(q.fromNameList().getText().toLowerCase());
    const at = requestLoop(q, tree);
    if (!object?.customerPath || !at) continue;
    const me = `:${at.control.id().getText()}.${VERIFIED_INPUT}`;
    const test = object.name === 'Contact' ? `Id = ${me}` : `${object.customerPath} IN (SELECT AccountId FROM Contact WHERE Id = ${me})`;
    const where = q.whereClause();
    if (!where) { const end = span(q.fromNameList()).to; edits.push({ from: end, to: end, text: ` WHERE ${test}` }); continue; }
    const logic = where.whereLogicalExpression();
    const s = span(logic);
    if (logic.SOQLOR_list().length || logic.NOT()) { edits.push({ from: s.from, to: s.from, text: '(' }, { from: s.to, to: s.to, text: ')' }); }
    const pad = where.start.line > q.start.line ? `\n${' '.repeat(where.start.column)}AND ` : ' AND ';
    edits.push({ from: s.to, to: s.to, text: pad + test });
  }
  const holder = inputClass(tree);
  const cls = findAll(tree, ClassDeclarationContext).find((c) => c.id().getText() === holder);
  if (!edits.length || !cls) return null;
  const open = cls.classBody().start;
  const pad = ' '.repeat(cls.classBody().classBodyDeclaration_list()[0].start.column);
  edits.push({ from: open.start + 1, to: open.start + 1, text: `\n${pad}@InvocableVariable(label='Verified customer' description='Contact Id set by the verification topic' required=true)\n${pad}public Id ${VERIFIED_INPUT};` });
  return { source: apply(source, edits), bindings: { ...input.bindings, [VERIFIED_INPUT]: 'variable' } };
}

function readOnce(input: CheckInput, tree: Node, report: Report): Fixed | null {
  const { source, org } = input;
  for (const literal of findAll(tree, SoqlLiteralContext)) {
    const q = literal.query();
    const statement = above(literal, LocalVariableDeclarationStatementContext);
    const at = requestLoop(literal, tree);
    if (!statement || !at || at.loop.statement()?.block()?.statement_list().every((s) => s !== (statement.parentCtx as unknown))) continue;
    const declaration = statement.localVariableDeclaration();
    const one = declaration.variableDeclarators().variableDeclarator_list();
    const object = org.objects.get(q.fromNameList().getText().toLowerCase());
    const where = q.whereClause()?.whereLogicalExpression();
    if (!object || one.length !== 1 || !where || where.SOQLOR_list().length || where.NOT() || q.offsetClause()) continue;
    if (declaration.typeRef().getText().toLowerCase() !== object.name.toLowerCase()) continue;

    const req = at.control.id().getText();
    let key: { field: string; input: string } | undefined;
    let verified: string | undefined;
    const rest: string[] = [];
    let clear = true;
    for (const c of where.whereConditionalExpression_list()) {
      const t = source.slice(span(c).from, span(c).to);
      const eq = new RegExp(`^(\\w+)\\s*=\\s*:\\s*${req}\\.(\\w+)$`, 'i').exec(t);
      const mine = new RegExp(`^${(object.customerPath ?? '').replace('.', '\\.')}\\s+IN\\s*\\(\\s*SELECT\\s+AccountId\\s+FROM\\s+Contact\\s+WHERE\\s+Id\\s*=\\s*:\\s*${req}\\.(\\w+)\\s*\\)$`, 'i').exec(t);
      if (eq && !key) key = { field: eq[1], input: eq[2] };
      else if (mine && !verified) verified = mine[1];
      else if (t.toLowerCase().includes(`:${req.toLowerCase()}`)) clear = false;
      else rest.push(t);
    }
    const result = outputs(source, tree, report);
    if (!clear || !key || !result || (object.customerPath && !verified)) continue;

    const pad = ' '.repeat(at.loop.start.column);
    const inner = `${pad}    `;
    const row = one[0].id().getText();
    const type = object.name;
    const holder = at.control.typeRef().getText();
    const over = source.slice(span(at.control.expression()).from, span(at.control.expression()).to);
    const path = object.customerPath ?? '';
    const fields = q.selectList().selectEntry_list().map((e) => source.slice(span(e).from, span(e).to));
    for (const f of [key.field, ...(verified ? [path] : [])]) if (!fields.some((x) => x.toLowerCase() === f.toLowerCase())) fields.push(f);
    const mode = q.withClause() ? ` ${source.slice(span(q.withClause()).from, span(q.withClause()).to)}` : '';
    const user = q.withClause()?.USER_MODE() ? ' WITH USER_MODE' : '';
    const conditions = [`${key.field} IN :wanted`, ...(verified ? [`${path} IN (SELECT AccountId FROM Contact WHERE Id IN :customerIds)`] : []), ...rest];
    const keyOf = (owner: string, value: string) => (verified ? `(${owner} + '|' + ${value}).toUpperCase()` : `('' + ${value}).toUpperCase()`);

    const before = [
      'Set<String> wanted = new Set<String>();',
      ...(verified ? ['Set<Id> customerIds = new Set<Id>();'] : []),
      `for (${holder} each : ${over}) {`,
      `    wanted.add(each.${key.input});`,
      ...(verified ? [`    customerIds.add(each.${verified});`] : []),
      '}',
      ...(verified ? [`Map<Id, Contact> customers = new Map<Id, Contact>([SELECT Id, AccountId FROM Contact WHERE Id IN :customerIds${user}]);`] : []),
      `Map<String, ${type}> found = new Map<String, ${type}>();`,
      `for (${type} each : [`,
      `    SELECT ${fields.join(', ')}`,
      `    FROM ${type}`,
      `    WHERE ${conditions.join(`\n${pad}    AND `)}${mode ? `\n${pad}   ${mode}` : ''}`,
      ']) {',
      `    found.put(${keyOf(`each.${path}`, `each.${key.field}`)}, each);`,
      '}',
      '',
    ].map((l) => (l ? pad + l : l)).join('\n');
    const lookup = [
      ...(verified ? [`Contact customer = customers.get(${req}.${verified});`] : []),
      `${type} ${row} = ${verified ? 'customer == null ? null : ' : ''}found.get(${keyOf('customer.AccountId', `${req}.${key.input}`)});`,
      `if (${row} == null) {`,
      `    ${result.type} nothing = new ${result.type}();`,
      `    nothing.${result.text} = 'I could not find that for you.';`,
      `    ${result.list}.add(nothing);`,
      '    continue;',
      '}',
    ].map((l, i) => (i ? inner + l : l)).join('\n');
    const loopStart = span(at.loop).from - at.loop.start.column;
    return { source: apply(source, [{ from: loopStart, to: loopStart, text: `${before}\n` }, { ...span(statement), text: lookup }]), bindings: input.bindings };
  }
  return null;
}

/** The list the method returns, its class, and a text output that can carry "not found". */
function outputs(source: string, tree: Node, report: Report): { list: string; type: string; text: string } | undefined {
  const text = report.outputs.find((o) => o.type.name === 'string');
  const name = /\breturn\s+(\w+)\s*;/.exec(source)?.[1];
  const d = findAll(tree, LocalVariableDeclarationStatementContext).map((x) => x.localVariableDeclaration())
    .find((x) => x.variableDeclarators().variableDeclarator_list()[0].id().getText() === name);
  const type = d && /^List<(\w+)>$/i.exec(d.typeRef().getText())?.[1];
  return text && name && type ? { list: name, type, text: text.name } : undefined;
}

function escapeText(input: CheckInput, tree: Node, report: Report): Fixed | null {
  if (report.probes.find((p) => p.id === 'trick')?.status !== 'leak') return null;
  const { source } = input;
  const edits: Edit[] = [];
  for (const sum of findAll(tree, Arth2ExpressionContext)) {
    const [left, right] = sum.expression_list();
    // Only a value that follows an opening quote inside query text.
    if (!sum.ADD() || !/\\'%?'$/.test(left.getText()) || !/^[\w.]+$/.test(right.getText())) continue;
    edits.push({ ...span(right), text: `String.escapeSingleQuotes(${source.slice(span(right).from, span(right).to)})` });
  }
  return edits.length ? { source: apply(source, edits), bindings: input.bindings } : null;
}
