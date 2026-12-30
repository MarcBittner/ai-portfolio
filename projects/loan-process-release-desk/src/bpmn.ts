export type Kind = "startEvent" | "userTask" | "serviceTask" | "exclusiveGateway" | "endEvent";
export interface Node { id: string; kind: Kind; name: string; group?: string; fallback?: string }
export interface Flow { id: string; from: string; to: string; when?: string }
export interface Process { version: number; nodes: Node[]; flows: Flow[] }
export type Vars = Record<string, number>;

const attrs = (s: string) => Object.fromEntries([...s.matchAll(/([\w:]+)="([^"]*)"/g)].map((m) => [m[1], m[2]]));
const unescape = (s: string) => s.replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&amp;/g, "&");

export function parseBpmn(xml: string): Process {
  const version = Number(/camunda:versionTag="(\d+)"/.exec(xml)?.[1]);
  const nodes = [...xml.matchAll(/<bpmn:(startEvent|userTask|serviceTask|exclusiveGateway|endEvent)\s([^>]*?)\/?>/g)].map((m) => {
    const a = attrs(m[2]!);
    return { id: a.id!, kind: m[1] as Kind, name: a.name ?? a.id!, group: a["camunda:candidateGroups"], fallback: a.default };
  });
  const flows = [...xml.matchAll(/<bpmn:sequenceFlow\s([^>]*?)(\/>|>([\s\S]*?)<\/bpmn:sequenceFlow>)/g)].map((m) => {
    const a = attrs(m[1]!);
    const when = /<bpmn:conditionExpression>\$\{([^}]*)\}</.exec(m[3] ?? "")?.[1];
    return { id: a.id!, from: a.sourceRef!, to: a.targetRef!, when: when === undefined ? undefined : unescape(when) };
  });
  if (!version || !nodes.length) throw new Error("not a process file");
  return { version, nodes, flows };
}

export function holds(cond: string, vars: Vars): boolean {
  const m = /^\s*(\w+)\s*(<=|>=|<|>)\s*(\d+)\s*$/.exec(cond);
  if (!m) throw new Error(`unsupported condition: ${cond}`);
  const v = vars[m[1]!];
  if (v === undefined) throw new Error(`no value for ${m[1]}`);
  const n = Number(m[3]);
  return m[2] === "<" ? v < n : m[2] === ">" ? v > n : m[2] === "<=" ? v <= n : v >= n;
}

export const node = (p: Process, id: string) => p.nodes.find((n) => n.id === id);

export function next(p: Process, id: string, vars: Vars): string | undefined {
  const out = p.flows.filter((f) => f.from === id);
  const fallback = node(p, id)?.fallback;
  return (out.find((f) => f.when !== undefined && holds(f.when, vars)) ?? out.find((f) => (fallback ? f.id === fallback : f.when === undefined)))?.to;
}

/** Moves past the current node and runs on until a person has to act or the process ends. */
export function complete(p: Process, id: string, vars: Vars): { at: string; passed: string[] } {
  const passed = [id];
  let at = next(p, id, vars);
  for (let i = 0; at && i < 50; i++) {
    const k = node(p, at)!.kind;
    if (k === "userTask" || k === "endEvent") return { at, passed };
    passed.push(at);
    at = next(p, at, vars);
  }
  throw new Error(`process cannot continue after ${passed.at(-1)}`);
}

/** Task steps still ahead of a waiting application, the current one included. */
export function ahead(p: Process, at: string, vars: Vars): string[] {
  const steps: string[] = [];
  let cur: string | undefined = at;
  for (let i = 0; cur && i < 50; i++) {
    const k = node(p, cur)!.kind;
    if (k === "userTask" || k === "serviceTask") steps.push(cur);
    if (k === "endEvent") { steps.push(cur); break; }
    cur = next(p, cur, vars);
  }
  return steps;
}
