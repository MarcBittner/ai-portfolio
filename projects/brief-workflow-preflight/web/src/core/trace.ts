import { altered, label, labelsOf, namedSteps, refsIn, segments, union, type Labels, type Ref } from "./expr";
import {
  attachedTo, conditionsOf, isApproval, isAsk, isPassThrough, isRetriever, kindOf, readsRecords, shortType, texts, waitCanRunOut, writesText,
} from "./nodes";
import type { FlowNode, Setup, Workflow } from "./types";

/** What an item may hold, by path. The empty path stands for fields that are not known by name. */
type Item = Map<string, { path: string[]; labels: Labels }>;

export interface Trace {
  reached: Set<string>;
  node(name: string): FlowNode;
  /** Everything the step hands to an outside service. */
  given(name: string): Labels;
  ofText(name: string, value: string): Labels;
  lookup(name: string, ref: Ref): { labels: Labels; known: boolean };
  /** The steps whose output arrives here, looking past steps that only hand items on. */
  producers(name: string): string[];
}

const key = (path: string[]) => JSON.stringify(path);
const startsWith = (path: string[], prefix: string[]) => prefix.every((p, i) => path[i] === p);
const put = (item: Item, path: string[], labels: Labels) => item.set(key(path), { path, labels });

function join(items: Item[]): Item {
  const out: Item = new Map();
  for (const item of items) {
    for (const { path, labels } of item.values()) put(out, path, union(out.get(key(path))?.labels ?? new Map(), labels));
  }
  return out;
}
const everything = (item: Item) => union(...[...item.values()].map((v) => v.labels));

function find(item: Item, path: string[]): { labels: Labels; known: boolean } {
  let best: string[] | null = null;
  const hits: Labels[] = [];
  for (const { path: p, labels } of item.values()) {
    if (p.length > path.length && startsWith(p, path)) hits.push(labels);
    else if (startsWith(path, p) && (!best || p.length > best.length)) best = p;
  }
  if (best) hits.push(item.get(key(best))!.labels);
  return { labels: union(...hits), known: hits.length > 0 };
}

export function reachable(wf: Workflow, from: string[], skip: (from: string, output: number) => boolean = () => false): Set<string> {
  const seen = new Set(from);
  const queue = [...from];
  for (let at = queue.shift(); at !== undefined; at = queue.shift()) {
    (wf.connections[at]?.main ?? []).forEach((slot, output) => {
      if (skip(at!, output)) return;
      for (const t of slot ?? []) {
        if (!seen.has(t.node)) {
          seen.add(t.node);
          queue.push(t.node);
        }
      }
    });
  }
  return seen;
}

export const triggers = (wf: Workflow) => wf.nodes.filter((n) => kindOf(n) === "trigger" && !n.disabled).map((n) => n.name);

export const parentsOf = (wf: Workflow, name: string): { from: string; output: number }[] =>
  Object.entries(wf.connections).flatMap(([from, slots]) =>
    (slots.main ?? []).flatMap((slot, output) => ((slot ?? []).some((t) => t.node === name) ? [{ from, output }] : [])),
  );

export function trace(wf: Workflow, setup: Setup): Trace {
  const byName = new Map(wf.nodes.map((n) => [n.name, n]));
  const reached = reachable(wf, triggers(wf));
  const outputs = new Map<string, Item[]>();
  const parents = new Map<string, { from: string; output: number }[]>();
  for (const [from, slots] of Object.entries(wf.connections)) {
    (slots.main ?? []).forEach((slot, output) => {
      for (const to of new Set((slot ?? []).map((x) => x.node))) parents.set(to, [...(parents.get(to) ?? []), { from, output }]);
    });
  }
  const above = (name: string) => (parents.get(name) ?? []).filter((p) => reached.has(p.from));

  const outOf = (name: string, output: number): Item => {
    const all = outputs.get(name) ?? [];
    return all[output] ?? all[0] ?? new Map();
  };
  const inputOf = (name: string) => join(above(name).map((p) => outOf(p.from, p.output)));
  const find_ = (name: string, ref: Ref) => find(ref.node === null ? inputOf(name) : join(outputs.get(ref.node) ?? []), ref.path);

  function ofText(name: string, value: string): Labels {
    return union(
      ...segments(value).map((s) => {
        if (s.kind === "text") return new Map() as Labels;
        if (s.ast) return labelsOf(s.ast, (ref) => find_(name, ref).labels);
        return ofCode(name, value.slice(s.start, s.end));
      }),
    );
  }
  const ofCode = (name: string, code: string) =>
    altered(union(everything(inputOf(name)), ...namedSteps(code).map((n) => everything(join(outputs.get(n) ?? [])))));

  function given(name: string): Labels {
    const node = byName.get(name)!;
    const attached = attachedTo(wf, name);
    const settings = [node, ...attached].flatMap((n) => texts(n.parameters));
    const sent = [union(...settings.map((t) => ofText(name, t.value)))];
    if (settings.some((t) => t.value === "autoMapInputData")) sent.push(everything(inputOf(name)));
    if (/^(agent|chain)/i.test(shortType(node)) && node.parameters.promptType !== "define") sent.push(everything(inputOf(name)));
    if (kindOf(node) === "code") sent.push(ofCode(name, JSON.stringify(node.parameters)));
    // A document store under an agent adds whatever it holds to the prompt.
    for (const store of attached.filter(isRetriever)) sent.push(sourceLabels(store.name));
    return union(...sent);
  }

  function sourceLabels(name: string): Labels {
    const row = setup.sources.find((s) => s.node === name);
    const source = label("source", name);
    return row?.holds === "one" ? source : union(source, label("mixed", name));
  }

  function transfer(node: FlowNode): Item[] {
    const input = inputOf(node.name);
    if (node.disabled) return [input];
    const type = shortType(node);
    const out: Item = new Map();

    if (kindOf(node) === "trigger") {
      const form = node.parameters.formFields as { values?: { fieldLabel?: string; fieldName?: string }[] } | undefined;
      if (type === "formTrigger" && Array.isArray(form?.values)) {
        for (const f of form.values) {
          for (const name of new Set([f.fieldLabel, f.fieldName])) if (name) put(out, [name], label("field", f.fieldLabel ?? name));
        }
        put(out, ["submittedAt"], new Map());
        put(out, ["formMode"], new Map());
        return [out];
      }
      if (["manualTrigger", "scheduleTrigger", "start"].includes(type)) return [new Map([[key([]), { path: [], labels: new Map() }]])];
      put(out, [], label("other", "Other incoming data"));
      for (const f of setup.fields) for (const at of [[], ["body"], ["query"]]) put(out, [...at, f.name], label("field", f.name));
      return [out];
    }

    if (isAsk(node)) {
      put(out, ["data", "approved"], isApproval(node) ? label("approval", node.name) : new Map());
      put(out, ["data", "respondedAt"], new Map());
      if (!isApproval(node)) put(out, ["data"], new Map());
      return [waitCanRunOut(node) ? join([out, input]) : out];
    }

    if (type === "filter" || type === "if") {
      const kept = keepsOneClient(node);
      if (!kept) return [input];
      const own: Item = new Map([...input].map(([k, v]) => [k, { ...v, labels: new Map([...v.labels].filter(([l]) => l !== `mixed:${kept}`)) }]));
      return [own, input];
    }
    if (isPassThrough(node)) return [input];

    if (type === "set") {
      const list = (node.parameters.assignments as { assignments?: { name: string; value: unknown }[] } | undefined)?.assignments;
      if (Array.isArray(list) && node.parameters.mode !== "raw") {
        const keep = node.parameters.includeOtherFields === true && node.parameters.include !== "none";
        if (keep) input.forEach((v, k) => out.set(k, v));
        const dotted = (node.parameters.options as { dotNotation?: boolean } | undefined)?.dotNotation !== false;
        for (const a of list) {
          const path = dotted ? String(a.name).split(".") : [String(a.name)];
          for (const [k, v] of out) if (startsWith(v.path, path)) out.delete(k);
          put(out, path, union(...texts(a.value).map((t) => ofText(node.name, t.value))));
        }
        return [out];
      }
    }
    if (type === "aggregate" && node.parameters.aggregate === "aggregateAllItemData") {
      // A list is not a piece of text, so nothing inside it can be covered by replaceAll.
      put(out, [String(node.parameters.destinationFieldName ?? "data")], altered(everything(input)));
      return [out];
    }

    if (kindOf(node) === "service") {
      if (readsRecords(node)) {
        const labels = union(sourceLabels(node.name), altered(given(node.name)));
        put(out, [], labels);
        const column = setup.sources.find((s) => s.node === node.name)?.clientColumn;
        if (column) put(out, [column], union(labels, label("clientcol", node.name)));
      } else {
        const ai = writesText(wf, node, setup) ? label("ai", node.name) : (new Map() as Labels);
        put(out, [], union(altered(given(node.name)), ai));
      }
      const failed = join([out, input]);
      return node.onError?.startsWith("continue") || node.continueOnFail ? [failed, failed] : [out];
    }

    put(out, [], altered(union(everything(input), ofCode(node.name, JSON.stringify(node.parameters)))));
    return [out];
  }

  /** The library whose rows a filter cuts down to this brief's client, if it does. */
  function keepsOneClient(node: FlowNode): string | null {
    const { all, list } = conditionsOf(node);
    if (!all) return null;
    for (const c of list) {
      if (c.operator?.operation !== "equals" || c.operator.type !== "string") continue;
      const sides = [c.leftValue, c.rightValue].map((v) => [...ofText(node.name, String(v ?? "")).values()]);
      for (const [one, other] of [sides, [sides[1], sides[0]]]) {
        const column = one.find((l) => l.kind === "clientcol" && l.verbatim);
        if (column && other.length === 1 && other[0].kind === "field" && other[0].name === setup.clientField && other[0].verbatim) return column.name;
      }
    }
    return null;
  }

  const print = (items: Item[]) =>
    JSON.stringify(items.map((i) => [...i].map(([k, v]) => [k, [...v.labels].map(([l, x]) => l + x.verbatim).sort()]).sort()));
  for (let round = 0, changed = true; changed && round < 500; round++) {
    changed = false;
    for (const name of reached) {
      const node = byName.get(name);
      if (!node) continue;
      const next = transfer(node);
      if (print(next) !== print(outputs.get(name) ?? [])) {
        outputs.set(name, next);
        changed = true;
      }
    }
  }

  function producers(name: string, seen = new Set<string>()): string[] {
    const out = above(name).filter((p) => !seen.has(p.from)).flatMap(({ from }) => {
      seen.add(from);
      return isPassThrough(byName.get(from)!) ? producers(from, seen) : [from];
    });
    return [...new Set(out)];
  }

  return { reached, node: (name) => byName.get(name)!, given, ofText, lookup: find_, producers: (name) => producers(name) };
}

export const refsOf = (value: string): Ref[] => segments(value).flatMap((s) => (s.ast ? refsIn(s.ast) : []));
