import type { Label, Labels } from "./expr";
import { segments } from "./expr";
import {
  canDecline, carriesOnAfterError, conditionsOf, isApproval, kindOf, recipients, shortType, texts, toolsOf, waitCanRunOut,
  type Condition,
} from "./nodes";
import { reachable, refsOf, trace, triggers, type Trace } from "./trace";
import { LEVELS, type Brief, type FieldRow, type FlowNode, type Level, type Setup, type ToolRow, type Workflow } from "./types";

export type Rule = "leak" | "wall" | "review" | "silent" | "missing";

export interface Edge {
  from: string;
  output: number;
  to: string;
}

export interface Finding {
  id: string;
  rule: Rule;
  severity: "stop" | "warn";
  node: string;
  /** The AI step, library or tool the finding is about, next to `node`. */
  other?: string;
  fields: string[];
  /** For a library: every step its records reach. */
  receivers?: string[];
  title: string;
  why: string;
  /** What would settle it, when that is a decision and not an edit. */
  settle?: string;
  chain: string[];
  path: Edge[];
  /** Branches every route to the step must take. */
  when: { node: string; output: number }[];
}

export interface Received {
  node: string;
  tool: ToolRow;
  limit: Level;
  reason: string;
  items: { name: string; level: Level; ok: boolean }[];
}

export interface Analysis {
  findings: Finding[];
  received: Received[];
  trace: Trace;
}

export const list = (words: string[]) =>
  words.length < 2 ? (words[0] ?? "") : `${words.slice(0, -1).join(", ")} and ${words[words.length - 1]}`;

export function fieldLevel(row: FieldRow | undefined, goLive: string): Level {
  if (!row) return 2;
  return row.level === 3 && row.liftsOn && goLive >= row.liftsOn ? 0 : row.level;
}

/** The highest level a tool may receive, and why. */
export function clearance(tool: ToolRow): { limit: Level; reason: string; next: string } {
  if (tool.workspace) return { limit: 3, reason: "it is one of the agency's own accounts", next: "" };
  if (!tool.agreement || tool.trains) {
    const reasons = [...(tool.agreement ? [] : ["no agreement is signed"]), ...(tool.trains ? ["it trains on what it is given"] : [])];
    return { limit: 0, reason: list(reasons), next: "a signed agreement that rules out training, and inputs deleted straight away" };
  }
  if (tool.keepsDays > 30) return { limit: 1, reason: `it keeps inputs for ${tool.keepsDays} days`, next: "inputs kept for 30 days or less" };
  if (tool.keepsDays > 0) return { limit: 2, reason: `it keeps inputs for ${tool.keepsDays} days`, next: "inputs not kept at all" };
  return { limit: 3, reason: "the agreement rules out training and it keeps nothing", next: "" };
}

function describe(l: Label, setup: Setup): { name: string; level: Level } | null {
  if (l.kind === "field") return { name: l.name, level: fieldLevel(setup.fields.find((f) => f.name === l.name), setup.goLive) };
  if (l.kind === "other") return { name: l.name, level: 2 };
  if (l.kind === "source") return { name: `Records from ${l.name}`, level: setup.sources.find((s) => s.node === l.name)?.level ?? 1 };
  return null;
}
const contents = (labels: Labels, setup: Setup) => [...labels.values()].flatMap((l) => describe(l, setup) ?? []);

type Reach = "inside" | "client" | "other";

/** Who ends up reading what this step sends. */
export function reachOf(node: FlowNode, tools: ToolRow[], setup: Setup, t: Trace): Reach {
  if (tools.some((x) => x.reaches === "outside")) return "other";
  if (!tools.some((x) => x.reaches === "recipient")) return "inside";
  let reach: Reach = "inside";
  for (const { value } of recipients(node)) {
    const parts = segments(value);
    if (parts.length === 1 && parts[0].kind === "code") {
      const labels = [...t.ofText(node.name, value).values()];
      if (labels.length === 1 && labels[0].kind === "field" && labels[0].name === setup.contactField && labels[0].verbatim) {
        if (reach === "inside") reach = "client";
        continue;
      }
      reach = "other";
    } else if (parts.some((p) => p.kind === "code")) reach = "other";
    else {
      const addresses = value.replace(/^=/, "").split(/[,;\s]+/).filter(Boolean);
      if (addresses.some((a) => !a.toLowerCase().endsWith(`@${setup.ownDomain.toLowerCase()}`))) reach = "other";
    }
  }
  return reach;
}

/** Which output of an IF or filter is only reached on a yes, and from which approval step. */
function approvedOutput(node: FlowNode, t: Trace): { ask: string; output: number } | null {
  if (node.disabled || !["if", "filter"].includes(shortType(node))) return null;
  const { all, list: conditions } = conditionsOf(node);
  if (!all && conditions.length > 1) return null;
  for (const c of conditions) {
    const ask = [...t.ofText(node.name, String(c.leftValue ?? "")).values()].find((l) => l.kind === "approval" && l.verbatim)?.name;
    if (!ask) continue;
    const right = String(c.rightValue ?? "").replace(/[={}\s]/g, "");
    const operation = c.operator?.operation;
    if (operation === "true" || (operation === "equals" && right === "true")) return { ask, output: 0 };
    if (conditions.length === 1 && shortType(node) === "if" && (operation === "false" || (operation === "equals" && right === "false"))) {
      return { ask, output: 1 };
    }
  }
  return null;
}

/** True for a link that is only followed after a person inside the agency saw this AI step's text and said yes. */
export function approvedLinks(wf: Workflow, setup: Setup, t: Trace, writer: string): (from: string, output: number) => boolean {
  const asks = new Set(
    wf.nodes
      .filter((n) => t.reached.has(n.name) && isApproval(n) && t.given(n.name).has(`ai:${writer}`))
      .filter((n) => reachOf(n, toolsOf(wf, n, setup), setup, t) === "inside")
      .map((n) => n.name),
  );
  return (from, output) => {
    const node = t.node(from);
    if (asks.has(from)) return !canDecline(node) && !waitCanRunOut(node);
    const yes = approvedOutput(node, t);
    return !!yes && asks.has(yes.ask) && yes.output === output;
  };
}

function route(wf: Workflow, from: string[], to: string, skip: (from: string, output: number) => boolean = () => false): Edge[] {
  const came = new Map<string, Edge | null>(from.map((f) => [f, null]));
  const queue = [...from];
  for (let at = queue.shift(); at !== undefined; at = queue.shift()) {
    if (at === to) break;
    (wf.connections[at]?.main ?? []).forEach((slot, output) => {
      for (const target of skip(at!, output) ? [] : (slot ?? [])) {
        if (!came.has(target.node)) {
          came.set(target.node, { from: at!, output, to: target.node });
          queue.push(target.node);
        }
      }
    });
  }
  const path: Edge[] = [];
  for (let e = came.get(to); e; e = came.get(e.from)) path.unshift(e);
  return path;
}

const branches = (node: FlowNode) => ["if", "switch"].includes(shortType(node)) && !node.disabled;

export function analyse(wf: Workflow, setup: Setup): Analysis {
  const t = trace(wf, setup);
  const start = triggers(wf);
  const findings: Finding[] = [];
  const received: Received[] = [];
  const nodes = wf.nodes.filter((n) => t.reached.has(n.name) && !n.disabled);
  const outside: { node: FlowNode; reach: Reach }[] = [];

  const whenOf = (path: Edge[], to: string) =>
    path
      .filter((e) => branches(t.node(e.from)))
      .filter((e) => !reachable(wf, start, (f, o) => f === e.from && o === e.output).has(to))
      .map((e) => ({ node: e.from, output: e.output }));
  const add = (f: Omit<Finding, "path" | "when" | "chain" | "fields"> & Partial<Finding>) => {
    const path = f.path ?? route(wf, start, f.node);
    findings.push({ fields: [], chain: [], ...f, path, when: whenOf(path, f.node) });
  };

  /** How a value got here: the shortest line of steps that handed it on. */
  function chain(to: string, key: string): string[] {
    const came = new Map<string, string | null>([[to, null]]);
    const queue = [to];
    for (let at = queue.shift(); at !== undefined; at = queue.shift()) {
      const node = t.node(at);
      if (at !== to && (kindOf(node) === "trigger" || key.endsWith(`:${at}`))) {
        const out: string[] = [];
        for (let s: string | null | undefined = at; s; s = came.get(s)) out.push(s);
        return out;
      }
      const refs = texts(node.parameters).flatMap((x) => refsOf(x.value)).filter((r) => t.lookup(at!, r).labels.has(key));
      const from = refs.length ? refs.flatMap((r) => (r.node ? [r.node] : t.producers(at!))) : t.producers(at);
      for (const f of from) if (!came.has(f)) (came.set(f, at), queue.push(f));
    }
    return [to];
  }

  for (const node of nodes) {
    const tools = toolsOf(wf, node, setup);
    if (!tools.length) continue;
    const given = t.given(node.name);
    const reach = reachOf(node, tools, setup, t);
    if (reach !== "inside") outside.push({ node, reach });
    for (const tool of tools) {
      const { limit, reason, next } = clearance(tool);
      const items = contents(given, setup).map((i) => ({ ...i, ok: i.level <= limit }));
      received.push({ node: node.name, tool, limit, reason, items });
      const bad = items.filter((i) => !i.ok);
      if (!bad.length) continue;
      const worst = [...given].find(([, l]) => {
        const d = describe(l, setup);
        return d && d.level === Math.max(...bad.map((b) => b.level));
      })!;
      add({
        id: `leak:${node.name}:${tool.key}`, rule: "leak", severity: "stop", node: node.name, other: tool.key,
        fields: bad.map((b) => b.name),
        title: `${node.name} would be given ${list(bad.map((b) => `${b.name} (${LEVELS[b.level].toLowerCase()})`))}`,
        why: `${tool.name} may only see ${limit ? `${LEVELS[limit].toLowerCase()} material or lower` : "public material"}: ${reason}.`,
        settle: `Or get the tool cleared: ${next}.`,
        chain: chain(node.name, worst[0]),
      });
    }
    if (reach === "other") {
      const known = findings.filter((f) => f.node === node.name).flatMap((f) => f.fields);
      const bad = contents(given, setup).filter((i) => i.level > 0 && !known.includes(i.name));
      if (bad.length) {
        add({
          id: `leak:${node.name}:outside`, rule: "leak", severity: "stop", node: node.name, other: "outside",
          fields: bad.map((b) => b.name),
          title: `${node.name} would send ${list(bad.map((b) => b.name))} outside the agency`,
          why: `The message can go to someone who is not known to be this client's contact. Only the "${setup.contactField}" field counts as the client.`,
          settle: "Send it to the client contact field or to an address at the agency.",
          chain: [node.name],
        });
      }
    }
  }

  const mixed = new Map<string, string[]>();
  for (const node of nodes) {
    const tools = toolsOf(wf, node, setup);
    if (!tools.some((x) => x.writes) && !outside.some((o) => o.node === node)) continue;
    for (const l of t.given(node.name).values()) if (l.kind === "mixed") mixed.set(l.name, [...(mixed.get(l.name) ?? []), node.name]);
  }
  for (const [library, receivers] of mixed) {
    const inFlow = t.reached.has(library) && t.node(library);
    add({
      id: `wall:${library}`, rule: "wall", severity: "stop", node: inFlow ? library : receivers[0], other: library, fields: [], receivers,
      title: `Other clients' work from ${library} goes into this client's draft`,
      why: `${library} holds work for every client and no step keeps only the rows of the client on the brief. It reaches ${list(receivers)}.`,
      settle: inFlow ? undefined : "It is plugged in under an agent, so the limit has to be set in the store itself. If it holds one client only, say so in the library list.",
      chain: [library, ...receivers.slice(0, 1)],
      path: route(wf, start, receivers[0]),
    });
  }

  for (const { node, reach } of outside) {
    for (const l of t.given(node.name).values()) {
      if (l.kind !== "ai") continue;
      const approved = approvedLinks(wf, setup, t, l.name);
      const free = reachable(wf, [l.name], approved).has(node.name);
      if (!free && reachable(wf, [l.name]).has(node.name)) continue;
      const asked = nodes.find((n) => isApproval(n) && reachable(wf, [l.name]).has(n.name) && reachable(wf, [n.name]).has(node.name));
      const shown = asked && t.given(asked.name).has(`ai:${l.name}`);
      const tail = route(wf, [l.name], node.name, approved);
      add({
        id: `review:${node.name}:${l.name}`, rule: "review", severity: "stop", node: node.name, other: l.name, fields: [],
        title: asked && shown ? `${node.name} goes out even if the answer is no` : `${node.name} goes ${reach === "client" ? "to the client" : "outside"} with nobody checking it`,
        why: !asked
          ? `The text from ${l.name} reaches people outside the agency and no person inside sees it first.`
          : shown
            ? `${asked.name} asks for a yes or a no, but nothing after it reads the answer.`
            : `${asked.name} asks for a yes, but the message does not show the text from ${l.name}.`,
        chain: [l.name, node.name],
        path: [...route(wf, start, l.name), ...tail],
      });
    }
  }

  for (const node of nodes) {
    if (kindOf(node) !== "service" && kindOf(node) !== "code") continue;
    const after = reachable(wf, [node.name]);
    const sends = outside.find((o) => o.node !== node && after.has(o.node.name));
    if (carriesOnAfterError(node)) {
      add({
        id: `silent:${node.name}`, rule: "silent", severity: sends ? "stop" : "warn", node: node.name, fields: [],
        title: sends ? `If ${node.name} fails, an empty draft still goes to ${sends.node.name}` : `If ${node.name} fails, nobody will notice`,
        why: `It is set to carry on after an error, so an expired key or a timeout looks like a normal run.`,
        chain: sends ? [node.name, sends.node.name] : [node.name],
      });
    } else if (node.onError === "continueErrorOutput" && !(wf.connections[node.name]?.main?.[1] ?? []).length) {
      add({
        id: `silent:${node.name}`, rule: "silent", severity: "warn", node: node.name, fields: [],
        title: `Failures of ${node.name} go nowhere`,
        why: "It has a separate exit for errors, and nothing is connected to it.",
        chain: [node.name],
      });
    }
  }
  if (!wf.settings?.errorWorkflow && nodes.some((n) => toolsOf(wf, n, setup).length)) {
    findings.push({
      id: "silent:*", rule: "silent", severity: "warn", node: start[0], fields: [], chain: [], path: [], when: [],
      title: "Nobody is told when a run stops",
      why: "No error workflow is chosen in the workflow settings. Pick one in n8n that posts to the team channel.",
    });
  }

  for (const node of nodes) {
    const bad = new Set<string>();
    for (const { value } of texts(node.parameters)) {
      if (!value.startsWith("=") && /\{\{\s*\$/.test(value)) bad.add("a text shows {{ }} as typed, because the field is not switched to an expression");
      for (const s of segments(value)) if (s.kind === "code" && !s.ast) bad.add("an expression cannot be read, so it is treated as carrying everything this step is given");
      for (const ref of refsOf(value)) {
        if (ref.node !== null && !wf.nodes.some((n) => n.name === ref.node)) bad.add(`it reads from "${ref.node}", and no step has that name`);
        else if (ref.path.length && !(ref.node && !t.reached.has(ref.node)) && !t.lookup(node.name, ref).known) {
          bad.add(`it reads "${ref.path.join(".")}", which ${ref.node ?? (list(t.producers(node.name)) || "the step before")} does not give`);
        }
      }
    }
    if (bad.size) {
      add({
        id: `missing:${node.name}`, rule: "missing", severity: "warn", node: node.name, fields: [],
        title: `${node.name} reads something that is not there`,
        why: `In this step, ${list([...bad])}. n8n leaves a blank and carries on.`,
        chain: [node.name],
      });
    }
  }

  const order: Rule[] = ["leak", "wall", "review", "silent", "missing"];
  findings.sort((a, b) => (a.severity === b.severity ? order.indexOf(a.rule) - order.indexOf(b.rule) : a.severity === "stop" ? -1 : 1));
  return { findings, received, trace: t };
}

/** Whether a run that went through these steps took the route of the finding. */
export const wasReached = (f: Finding, ran: Set<string>) =>
  f.receivers ? f.receivers.some((r) => ran.has(r)) : f.path.every((e) => ran.has(e.to));

/** A test brief that takes the route of a finding, or null when a branch does not depend on the brief. */
export function briefThatShows(wf: Workflow, setup: Setup, finding: Finding, brief: Brief): Brief | null {
  const t = trace(wf, setup);
  const out = { ...brief };
  const choices = new Map(
    wf.nodes.flatMap((n) =>
      ((n.parameters.formFields as { values?: { fieldLabel?: string; fieldOptions?: { values?: { option: string }[] } }[] } | undefined)?.values ?? [])
        .map((f) => [f.fieldLabel ?? "", (f.fieldOptions?.values ?? []).map((o) => o.option)] as const),
    ),
  );
  const fieldOf = (node: string, c: Condition) => {
    const labels = [...t.ofText(node, String(c.leftValue ?? "")).values()];
    return labels.length === 1 && labels[0].verbatim ? labels[0] : null;
  };
  for (const edge of finding.path) {
    const node = t.node(edge.from);
    if (node.disabled || (shortType(node) !== "if" && shortType(node) !== "switch")) continue;
    if (shortType(node) === "switch") return null;
    const { all, list: conditions } = conditionsOf(node);
    if (conditions.some((c) => fieldOf(node.name, c)?.kind === "approval")) continue;
    const want = edge.output === 0;
    // Every condition has to hold for a yes on "and", and to fail for a no on "or"; otherwise one is enough.
    for (const c of want === all ? conditions : conditions.slice(0, 1)) {
      const field = fieldOf(node.name, c);
      const right = String(c.rightValue ?? "");
      if (field?.kind !== "field" || c.operator?.operation !== "equals" || right.startsWith("=")) return null;
      if (want) out[field.name] = right;
      else if (out[field.name] === right) out[field.name] = choices.get(field.name)?.find((o) => o !== right) ?? `Not ${right}`;
    }
  }
  return out;
}


