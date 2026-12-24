import { parseDocument } from 'yaml';
import { TOOLS, type Fields } from './tools';

export interface Step {
  id: string;
  kind: 'tool' | 'model' | 'approval';
  tool?: string;
  prompt?: string;
  with: Fields;
  if?: string;
  ask?: string;
  for?: string;
  fallback?: string;
  must_include?: string[];
}
export interface Definition {
  workflow: string;
  prefix: string;
  trigger: { source: string; event: string; when: Fields; key: string };
  price: { in: number; out: number };
  steps: Step[];
}
export type Context = Record<string, Fields>;

export class DefinitionError extends Error {
  constructor(public problems: string[]) { super(problems.join('\n')); }
}
export class MissingValue extends Error {
  constructor(public path: string) { super(`There is no value for ${path}`); }
}

export const SOURCES = ['linear', 'github', 'slack', 'http'];
const REF = /\{\{\s*([\w.]+)\s*(?:\|\s*(\w+)\s*)?\}\}/g;
const CONDITION = /^([a-z]\w*(?:\.\w+)+)\s*(==|!=|>=|<=|>|<)\s*(-?\d+(?:\.\d+)?|"[^"]*"|'[^']*')$/;

const isMap = (v: unknown): v is Fields => typeof v === 'object' && v !== null && !Array.isArray(v);
export const money = (n: unknown) => `$${Number(n).toFixed(2)}`;

export function lookup(path: string, ctx: Fields): unknown {
  let at: unknown = ctx;
  for (const part of path.split('.')) {
    if (!isMap(at) || !Object.hasOwn(at, part) || at[part] === undefined || at[part] === null) throw new MissingValue(path);
    at = at[part];
  }
  return at;
}

export function resolve<T>(value: T, ctx: Fields): any {
  if (Array.isArray(value)) return value.map((v) => resolve(v, ctx));
  if (isMap(value)) return Object.fromEntries(Object.entries(value).map(([k, v]) => [k, resolve(v, ctx)]));
  if (typeof value !== 'string') return value;
  const whole = value.match(new RegExp(`^${REF.source}$`));
  if (whole && !whole[2]) return lookup(whole[1], ctx);
  return value.replace(REF, (_, path, filter) => {
    const v = lookup(path, ctx);
    return filter === 'usd' ? money(v) : typeof v === 'object' ? JSON.stringify(v) : String(v);
  });
}

export function holds(condition: string | undefined, ctx: Fields): boolean {
  if (!condition) return true;
  return condition.split(/\s+and\s+/).every((part) => {
    const m = part.trim().match(CONDITION);
    if (!m) throw new Error(`Cannot read the condition ${part}`);
    const left = lookup(m[1], ctx);
    const quoted = /^["']/.test(m[3]);
    const right = quoted ? m[3].slice(1, -1) : Number(m[3]);
    const l = quoted ? String(left) : Number(left);
    switch (m[2]) {
      case '==': return l === right;
      case '!=': return l !== right;
      case '>': return l > right;
      case '<': return l < right;
      case '>=': return l >= right;
      default: return l <= right;
    }
  });
}

/** Every path a step reads, from its inputs, its texts and its condition. */
export function refs(step: Step): string[] {
  const text = JSON.stringify([step.with, step.prompt, step.fallback, step.must_include]);
  const out = [...text.matchAll(REF)].map((m) => m[1]);
  for (const part of step.if?.split(/\s+and\s+/) ?? []) {
    const m = part.trim().match(CONDITION);
    if (m) out.push(m[1]);
  }
  return [...new Set(out)];
}

/** What a step is asked to do, with every value filled in. Two runs of a step are the same when this is the same. */
export function stepInput(def: Definition, step: Step, ctx: Context): Fields {
  if (step.kind === 'tool') return resolve(step.with, ctx);
  if (step.kind === 'model') {
    return resolve({ prompt: step.prompt, with: step.with, must_include: step.must_include ?? [], fallback: step.fallback }, ctx);
  }
  const target = def.steps.find((s) => s.id === step.for)!;
  return { ask: step.ask, action: { step: target.id, tool: target.tool, input: resolve(target.with, ctx) } };
}

/** Key order does not matter: Postgres jsonb does not keep it. */
export function same(a: unknown, b: unknown): boolean {
  return canonical(a) === canonical(b);
}
export function canonical(v: unknown): string {
  if (Array.isArray(v)) return `[${v.map(canonical).join(',')}]`;
  if (isMap(v)) return `{${Object.keys(v).sort().map((k) => `${JSON.stringify(k)}:${canonical(v[k])}`).join(',')}}`;
  return JSON.stringify(v) ?? 'null';
}

const STEP_KEYS = ['id', 'tool', 'model', 'approval', 'with', 'if', 'for', 'fallback', 'must_include'];

export function parse(source: string): Definition {
  const problems: string[] = [];
  const stop = (p: string): never => { throw new DefinitionError([p]); };
  if (!source.trim()) stop('The workflow is empty.');
  if (source.length > 20000) stop('The workflow is too long. The limit is 20,000 characters.');
  const doc = parseDocument(source, { prettyErrors: true });
  if (doc.errors.length) {
    const e = doc.errors[0];
    stop(`This is not valid YAML, line ${e.linePos?.[0].line ?? '?'}: ${e.message.split('\n')[0].replace(/ at line .*$/, '')}`);
  }
  let raw: unknown;
  try { raw = doc.toJS({ maxAliasCount: 20 }); } catch { stop('The workflow repeats itself through too many YAML aliases.'); }
  if (!isMap(raw)) return stop('Start with a line such as "workflow: refund-request".');
  if (typeof raw.workflow !== 'string') problems.push('The line "workflow:" with a name is missing.');
  const prefix = raw.prefix ?? 'RUN';
  if (typeof prefix !== 'string' || !/^[A-Z]{1,4}$/.test(prefix)) problems.push('prefix: use one to four capital letters.');

  const t = isMap(raw.trigger) ? raw.trigger : {};
  if (!isMap(raw.trigger)) problems.push('The block "trigger:" is missing.');
  else {
    if (!SOURCES.includes(String(t.source))) problems.push(`trigger: source "${String(t.source)}" is unknown. Use ${SOURCES.join(', ')}.`);
    if (typeof t.event !== 'string') problems.push('trigger: event is missing.');
    if (typeof t.key !== 'string') problems.push('trigger: key is missing. It names the event field that makes an event unique.');
    if (t.when !== undefined && !isMap(t.when)) problems.push('trigger: when must be a map such as { label: refund }.');
  }
  const p = isMap(raw.price) ? raw.price : {};
  const price = { in: Number(p.in ?? 0), out: Number(p.out ?? 0) };
  if (![price.in, price.out].every((n) => Number.isFinite(n) && n >= 0)) problems.push('price: in and out must be numbers from 0 up.');

  if (!Array.isArray(raw.steps) || !raw.steps.length) throw new DefinitionError([...problems, 'steps: must be a list with at least one step.']);
  if (raw.steps.length > 20) throw new DefinitionError([...problems, 'steps: at most 20.']);

  const steps: Step[] = [];
  raw.steps.forEach((s: unknown, i: number) => {
    const at = `steps, number ${i + 1}`;
    if (!isMap(s)) { problems.push(`${at}: must be a map with an id.`); return; }
    const id = String(s.id ?? '');
    if (!/^[a-z][a-z0-9_]{0,29}$/.test(id) || id === 'event') { problems.push(`${at}: id must be lower case letters, digits and _, and not "event".`); return; }
    if (steps.some((x) => x.id === id)) { problems.push(`${id}: this id is used twice.`); return; }
    const unknown = Object.keys(s).filter((k) => !STEP_KEYS.includes(k));
    if (unknown.length) problems.push(`${id}: unknown field ${unknown.join(', ')}.`);
    const kinds = (['tool', 'model', 'approval'] as const).filter((k) => s[k] !== undefined);
    if (kinds.length !== 1) { problems.push(`${id}: needs exactly one of tool, model or approval.`); return; }
    const kind = kinds[0];
    if (typeof s[kind] !== 'string' || !s[kind]) { problems.push(`${id}: ${kind} must be text.`); return; }
    if (s.with !== undefined && !isMap(s.with)) { problems.push(`${id}: with must be a map.`); return; }
    if (s.must_include !== undefined && !(Array.isArray(s.must_include) && s.must_include.every((x) => typeof x === 'string'))) {
      problems.push(`${id}: must_include must be a list of texts.`); return;
    }
    const step: Step = { id, kind, with: (s.with as Fields) ?? {} };
    if (s.if !== undefined) step.if = String(s.if);
    if (kind === 'tool') step.tool = s.tool as string;
    if (kind === 'approval') { step.ask = s.approval as string; step.for = String(s.for ?? ''); }
    if (kind === 'model') {
      step.prompt = s.model as string;
      step.must_include = (s.must_include as string[]) ?? [];
      if (typeof s.fallback !== 'string') problems.push(`${id}: fallback is missing. It is the text used when no model answers.`);
      step.fallback = String(s.fallback ?? '');
    }
    steps.push(step);
  });

  const index = new Map(steps.map((s, i) => [s.id, i]));
  const gives = (s: Step) => s.kind === 'tool' ? TOOLS[s.tool!]?.gives : s.kind === 'model' ? ['text'] : ['decision'];
  steps.forEach((s, i) => {
    for (const part of s.if?.split(/\s+and\s+/) ?? []) {
      if (!CONDITION.test(part.trim())) problems.push(`${s.id}: cannot read the if "${part}". Write it like order.total > 200.`);
    }
    for (const m of JSON.stringify([s.with, s.prompt, s.fallback, s.must_include]).matchAll(/\{\{(.*?)\}\}/g)) {
      const one = m[0].match(new RegExp(`^${REF.source}$`));
      if (!one || (one[2] && one[2] !== 'usd')) problems.push(`${s.id}: cannot read ${m[0].slice(0, 60)}. Write {{ step.field }} or {{ step.field | usd }}.`);
    }
    for (const path of refs(s)) {
      const [head, field] = path.split('.');
      if (!field) { problems.push(`${s.id}: ${path} needs a field, such as ${path}.id.`); continue; }
      if (head === 'event') continue;
      const j = index.get(head);
      if (j === undefined) problems.push(`${s.id}: there is no step ${head}.`);
      else if (j >= i) problems.push(`${s.id}: ${head} runs later, so ${path} is not known yet.`);
      else {
        const from = steps[j];
        if (gives(from) && !gives(from)!.includes(field)) problems.push(`${s.id}: ${head} gives ${gives(from)!.join(', ')}, not ${field}.`);
        if (from.if && from.if !== s.if) problems.push(`${s.id}: ${head} is skipped in some runs. Give ${s.id} the same if, or do not read ${path}.`);
      }
    }
    if (s.kind === 'tool') {
      const tool = Object.hasOwn(TOOLS, s.tool!) ? TOOLS[s.tool!] : undefined;
      if (!tool) { problems.push(`${s.id}: there is no tool ${s.tool}. Known tools: ${Object.keys(TOOLS).join(', ')}.`); return; }
      const missing = tool.needs.filter((k) => s.with[k] === undefined);
      const extra = Object.keys(s.with).filter((k) => !tool.needs.includes(k));
      if (missing.length) problems.push(`${s.id}: ${s.tool} needs ${missing.join(', ')}.`);
      if (extra.length) problems.push(`${s.id}: ${s.tool} does not take ${extra.join(', ')}.`);
      if (tool.guarded) {
        const cover = steps.slice(0, i).some((a) => a.kind === 'approval' && a.for === s.id && (!a.if || a.if === s.if));
        if (!cover) problems.push(`${s.id}: ${s.tool} needs an approval step before it with "for: ${s.id}" that is never skipped on its own.`);
      }
    }
    if (s.kind === 'approval') {
      const j = index.get(s.for!);
      if (j === undefined || j <= i || steps[j].kind !== 'tool') { problems.push(`${s.id}: "for: ${s.for}" must name a later tool step.`); return; }
      for (const path of refs({ ...steps[j], if: undefined })) {
        const k = index.get(path.split('.')[0]);
        if (k !== undefined && k >= i) problems.push(`${s.id}: asks about ${s.for}, which reads ${path}. That is not known when the question is asked.`);
      }
    }
  });
  if (problems.length) throw new DefinitionError([...new Set(problems)]);
  return {
    workflow: raw.workflow as string, prefix: prefix as string, price, steps,
    trigger: { source: String(t.source), event: String(t.event), when: (t.when as Fields) ?? {}, key: String(t.key) },
  };
}
