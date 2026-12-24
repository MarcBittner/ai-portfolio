import type { Effect, Value } from './types';
import { get, isBlank, keyOf, same, type Context } from './values';
import { parseXml } from './xml';

export interface Flow {
  name: string;
  object: string;
  active: boolean;
  timing: 'before' | 'after';
  events: ('insert' | 'update')[];
  order: number | null;
  /** Null start means the flow never does anything. */
  start: any;
  nodes: Map<string, { type: string; node: any }>;
  problem: string;
}

const RUNNABLE = ['decisions', 'assignments', 'recordUpdates', 'customErrors'];
const NOT_RUNNABLE = ['recordLookups', 'recordCreates', 'recordDeletes', 'loops', 'actionCalls', 'subflows',
  'screens', 'waits', 'collectionProcessors', 'transforms', 'apexPluginCalls'];
const OPERATORS = ['EqualTo', 'NotEqualTo', 'IsNull', 'IsChanged', 'StartsWith', 'Contains',
  'GreaterThan', 'LessThan', 'GreaterThanOrEqualTo', 'LessThanOrEqualTo'];

/** Returns null for flows that no record save starts, such as screen flows. */
export function parseFlow(name: string, text: string): Flow | null {
  const doc = parseXml(text, 'Flow');
  const start = doc.start ?? {};
  if (!start.object || !['RecordBeforeSave', 'RecordAfterSave'].includes(start.triggerType)) return null;
  const nodes = new Map<string, { type: string; node: any }>();
  for (const type of RUNNABLE) for (const node of doc[type] ?? []) nodes.set(node.name, { type, node });
  const other = NOT_RUNNABLE.filter((t) => doc[t]);
  if (start.scheduledPaths) other.push('scheduledPaths');
  const conditions = [
    ...(start.filters ?? []),
    ...[...nodes.values()].flatMap(({ node }) => (node.rules ?? []).flatMap((r: any) => r.conditions ?? [])),
  ];
  const operator = conditions.find((c: any) => !OPERATORS.includes(c.operator))?.operator;
  const logic = [start.filterLogic, ...[...nodes.values()].flatMap(({ node }) => (node.rules ?? []).map((r: any) => r.conditionLogic))]
    .find((l) => l && !['and', 'or'].includes(l));
  const events = { Create: ['insert'], Update: ['update'], CreateAndUpdate: ['insert', 'update'] }[String(start.recordTriggerType)];
  return {
    name,
    object: start.object,
    active: doc.status === 'Active',
    timing: start.triggerType === 'RecordBeforeSave' ? 'before' : 'after',
    events: (events ?? []) as Flow['events'],
    order: doc.triggerOrder ? Number(doc.triggerOrder) : null,
    start,
    nodes,
    problem: other.length
      ? `uses ${other.join(', ')}, which this tool cannot run`
      : start.filterFormula ? 'has a formula entry condition, which this tool cannot run'
      : operator ? `uses the ${operator} operator, which this tool cannot run`
      : logic ? `uses custom condition logic "${logic}", which this tool cannot run`
      : '',
  };
}

function literal(value: any, ctx: Context): Value {
  if (value === undefined || value === '') return null;
  if (value.stringValue !== undefined) return value.stringValue;
  if (value.booleanValue !== undefined) return value.booleanValue === 'true';
  if (value.numberValue !== undefined) return Number(value.numberValue);
  if (value.elementReference !== undefined) return reference(value.elementReference, ctx);
  throw new Error('a value this tool cannot read');
}

function reference(path: string, ctx: Context): Value {
  const [head, field, ...rest] = path.split('.');
  if (field && !rest.length && head === '$Record') return get(ctx.record, field);
  if (field && !rest.length && head === '$Record__Prior') return ctx.before ? get(ctx.before, field) : null;
  throw new Error(`refers to ${path}, which this tool cannot read`);
}

function holds(condition: any, left: Value, field: string, ctx: Context): boolean {
  const right = literal(condition.value ?? condition.rightValue, ctx);
  switch (condition.operator) {
    case 'EqualTo': return same(left, right);
    case 'NotEqualTo': return !same(left, right);
    case 'IsNull': return isBlank(left) === (right === true);
    case 'IsChanged': return (ctx.before !== null && !same(get(ctx.before, field), left)) === (right === true);
    case 'StartsWith': return String(left ?? '').startsWith(String(right ?? ''));
    case 'Contains': return String(left ?? '').includes(String(right ?? ''));
    default: {
      if (isBlank(left) || isBlank(right)) return false;
      const [a, b] = [Number(left), Number(right)];
      return condition.operator === 'GreaterThan' ? a > b
        : condition.operator === 'LessThan' ? a < b
        : condition.operator === 'GreaterThanOrEqualTo' ? a >= b : a <= b;
    }
  }
}

const combine = (logic: string | undefined, results: boolean[]) =>
  logic === 'or' ? results.some(Boolean) : results.every(Boolean);

export function runFlow(flow: Flow, ctx: Context): { effects: Effect[]; updated: boolean } {
  const effects: Effect[] = [];
  let updated = false;
  const filters: any[] = flow.start.filters ?? [];
  const entered = !filters.length || combine(flow.start.filterLogic, filters.map((f) => holds(f, get(ctx.record, f.field), f.field, ctx)));
  if (!entered) return { effects, updated };

  const assign = (field: string, value: any) => {
    const key = keyOf(ctx.record, field);
    const to = literal(value, ctx);
    const from = ctx.record[key] ?? null;
    ctx.record[key] = to;
    if (!same(from, to)) effects.push({ kind: 'set', field: key, from, to });
  };

  let next: string | undefined = flow.start.connector?.targetReference;
  for (let steps = 0; next; steps++) {
    if (steps > 100) throw new Error('its elements form a loop');
    const found = flow.nodes.get(next);
    if (!found) throw new Error(`connects to a missing element, ${next}`);
    const { type, node } = found;
    next = node.connector?.targetReference;
    if (type === 'decisions') {
      const rule = (node.rules ?? []).find((r: any) =>
        combine(r.conditionLogic, (r.conditions ?? []).map((c: any) => {
          const field = String(c.leftValueReference).split('.')[1];
          return holds(c, reference(c.leftValueReference, ctx), field, ctx);
        })));
      next = rule ? rule.connector?.targetReference : node.defaultConnector?.targetReference;
    } else if (type === 'assignments') {
      for (const item of node.assignmentItems ?? []) {
        const [head, field] = String(item.assignToReference).split('.');
        if (head !== '$Record' || !field || item.operator !== 'Assign') throw new Error(`assigns ${item.assignToReference}, which this tool cannot do`);
        assign(field, item.value);
      }
    } else if (type === 'recordUpdates') {
      if (node.inputReference !== '$Record') throw new Error('updates records other than the one being saved');
      for (const item of node.inputAssignments ?? []) assign(item.field, item.value);
      updated = true;
    } else {
      for (const message of node.customErrorMessages ?? []) effects.push({ kind: 'error', text: message.errorMessage });
      next = undefined;
    }
  }
  return { effects, updated };
}
