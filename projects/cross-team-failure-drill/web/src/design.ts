import { LineCounter, isMap, isSeq, parseDocument } from "yaml";
import type { Node, Pair, YAMLMap } from "yaml";

export interface Fallback { gives: string; ms: number; eval_pct?: number; live: boolean }
export interface Call {
  to: string; timeout_ms: number; attempts: number; backoff_ms: number;
  forwards_key: boolean; parallel: boolean; fallback?: Fallback;
}
export interface Service {
  name: string; team: string; does: string; work_ms: number; calls: Call[];
  /** Only for a dependency, which is a service that calls nothing else. */
  p99_ms: number; error_ms: number; cost_usd: number; capacity_rps: number; effect: string; dedupes: boolean;
}
export interface Journey {
  name: string; entry: string; promise_ms: number; requests_per_s: number; cost_limit_usd: number; eval_floor_pct: number;
}
export interface Design { journey: Journey; services: Service[] }
export interface Problem { line: number | null; text: string }
export type Parsed = { ok: true; design: Design } | { ok: false; problems: Problem[] };

export const LIMITS = { services: 16, hops: 12, bytes: 40_000 };

type Kind = "text" | "bool" | { min: number; max: number; whole?: boolean };
type Field = [key: string, kind: Kind, required?: boolean];

const MS = { min: 0, max: 600_000 };
const JOURNEY: Field[] = [
  ["name", "text", true], ["entry", "text", true], ["promise_ms", { min: 1, max: 600_000 }, true],
  ["requests_per_s", { min: 0, max: 1e6 }, true], ["cost_limit_usd", { min: 0, max: 1e6 }, true], ["eval_floor_pct", { min: 0, max: 100 }],
];
const SERVICE: Field[] = [["team", "text", true], ["does", "text"], ["work_ms", MS]];
const DEPENDENCY: Field[] = [
  ["team", "text", true], ["does", "text"], ["p99_ms", { min: 1, max: 600_000 }, true], ["error_ms", MS],
  ["cost_usd", { min: 0, max: 1e6 }], ["capacity_rps", { min: 0, max: 1e6 }, true], ["effect", "text"], ["dedupes", "bool"],
];
const CALL: Field[] = [
  ["to", "text", true], ["timeout_ms", { min: 1, max: 600_000 }, true], ["attempts", { min: 1, max: 6, whole: true }, true],
  ["backoff_ms", MS], ["forwards_key", "bool"], ["parallel", "bool"],
];
const FALLBACK: Field[] = [["gives", "text", true], ["ms", MS, true], ["eval_pct", { min: 0, max: 100 }], ["live", "bool", true]];

export function parseDesign(source: string): Parsed {
  if (source.length > LIMITS.bytes) return { ok: false, problems: [{ line: null, text: "The file is over 40 KB. Paste one journey at a time." }] };
  const counter = new LineCounter();
  const doc = parseDocument(source, { lineCounter: counter });
  const problems: Problem[] = [];
  const at = (n: unknown) => {
    const range = (n as Node | null)?.range;
    return range ? counter.linePos(range[0]).line : null;
  };
  const say = (node: unknown, text: string) => void problems.push({ line: at(node), text });
  const fail = (): Parsed => ({ ok: false, problems: problems.slice(0, 12) });

  for (const e of doc.errors) problems.push({ line: counter.linePos(e.pos[0]).line, text: `Not valid YAML: ${e.message.split("\n")[0]}` });
  if (problems.length) return fail();
  const root = doc.contents;
  if (!isMap(root)) { say(root, "Expected two sections: journey and services."); return fail(); }

  function read(map: unknown, where: string, fields: Field[], nested: string[] = []): Record<string, unknown> {
    const out: Record<string, unknown> = {};
    if (!isMap(map)) { say(map, `${where} must be a block of settings.`); return out; }
    for (const p of map.items as Pair<Node, Node>[]) {
      const key = String(p.key);
      if (nested.includes(key)) continue;
      const field = fields.find((f) => f[0] === key);
      if (!field) { say(p.key, `${where}: "${key}" is not a setting here. Allowed: ${[...fields.map((f) => f[0]), ...nested].join(", ")}.`); continue; }
      const v = (map as YAMLMap).get(key), kind = field[1];
      if (kind === "text") {
        if (typeof v === "string" && v.trim() && v.length <= 120) out[key] = v.trim();
        else say(p.value ?? p.key, `${where}: ${key} must be text of at most 120 characters.`);
      } else if (kind === "bool") {
        if (typeof v === "boolean") out[key] = v; else say(p.value ?? p.key, `${where}: ${key} must be true or false.`);
      } else if (typeof v === "number" && v >= kind.min && v <= kind.max && (!kind.whole || Number.isInteger(v))) out[key] = v;
      else say(p.value ?? p.key, `${where}: ${key} must be a ${kind.whole ? "whole " : ""}number from ${kind.min} to ${kind.max}.`);
    }
    for (const [key, , required] of fields) if (required && !map.has(key)) say(map, `${where}: ${key} is missing.`);
    return out;
  }

  for (const p of root.items as Pair<Node, Node>[]) if (!["journey", "services"].includes(String(p.key))) say(p.key, `"${p.key}" is not a section. Use journey and services.`);
  const journeyNode = root.get("journey", true), servicesNode = root.get("services", true);
  const journey = { eval_floor_pct: 0, ...read(journeyNode, "journey", JOURNEY) } as unknown as Journey;
  if (!isMap(servicesNode)) { say(servicesNode ?? root, "services must be a block with one entry for each service."); return fail(); }

  const services: Service[] = [], callNodes = new Map<Call, unknown>();
  for (const p of servicesNode.items as Pair<Node, Node>[]) {
    const name = String(p.key), node = p.value;
    const callsNode = isMap(node) ? node.get("calls", true) : undefined;
    const base: Service = { name, team: "", does: "", work_ms: 0, calls: [], p99_ms: 0, error_ms: 50, cost_usd: 0, capacity_rps: Infinity, effect: "", dedupes: false };
    const s = { ...base, ...read(node, name, callsNode ? SERVICE : DEPENDENCY, ["calls"]) } as Service;
    if (callsNode) {
      if (!isSeq(callsNode) || !callsNode.items.length) say(callsNode, `${name}: calls must be a list with at least one call.`);
      else for (const c of callsNode.items) {
        const to = isMap(c) ? String(c.get("to") ?? "?") : "?";
        const call = { backoff_ms: 0, forwards_key: false, parallel: false, ...read(c, `${name} to ${to}`, CALL, ["fallback"]) } as unknown as Call;
        if (isMap(c) && c.has("fallback")) call.fallback = read(c.get("fallback", true), `${name} to ${to}, fallback`, FALLBACK) as unknown as Fallback;
        s.calls.push(call);
        callNodes.set(call, c);
      }
    }
    services.push(s);
  }
  if (problems.length) return fail();

  const byName = new Map(services.map((s) => [s.name, s]));
  const hops = services.flatMap((s) => s.calls);
  if (services.length > LIMITS.services || hops.length > LIMITS.hops) say(servicesNode, `At most ${LIMITS.services} services and ${LIMITS.hops} calls in one journey.`);
  const entry = byName.get(journey.entry);
  if (!entry) say(journeyNode, `journey: entry "${journey.entry}" is not one of the services.`);
  else if (!entry.calls.length) say(journeyNode, `journey: entry "${journey.entry}" calls nothing, so there is nothing to drill.`);
  for (const s of services) {
    const seen = new Set<string>();
    for (const c of s.calls) {
      if (!byName.has(c.to)) say(callNodes.get(c), `${s.name} calls "${c.to}", which is not described under services.`);
      if (seen.has(c.to)) say(callNodes.get(c), `${s.name} lists ${c.to} twice. Describe each call once.`);
      seen.add(c.to);
    }
  }
  if (problems.length) return fail();

  const state = new Map<string, "open" | "done">();
  const visit = (s: Service, path: string[]): void => {
    if (state.get(s.name) === "done") return;
    if (state.get(s.name) === "open") { say(servicesNode, `The calls go in a circle: ${[...path.slice(path.indexOf(s.name)), s.name].join(" to ")}.`); return; }
    state.set(s.name, "open");
    for (const c of s.calls) visit(byName.get(c.to)!, [...path, s.name]);
    state.set(s.name, "done");
  };
  visit(entry!, []);
  for (const s of services) if (!state.has(s.name)) say(servicesNode, `${s.name} is never reached from ${journey.entry}. Remove it or add the call.`);
  return problems.length ? fail() : { ok: true, design: { journey, services } };
}

/** Writes the design back as YAML in the order the format is documented, without settings left at their default. */
export function toYaml(d: Design): string {
  const q = (s: string) => JSON.stringify(s);
  const out = [
    "journey:", `  name: ${q(d.journey.name)}`, `  entry: ${d.journey.entry}`, `  promise_ms: ${d.journey.promise_ms}`,
    `  requests_per_s: ${d.journey.requests_per_s}`, `  cost_limit_usd: ${d.journey.cost_limit_usd}`, `  eval_floor_pct: ${d.journey.eval_floor_pct}`, "", "services:",
  ];
  for (const s of d.services) {
    out.push(`  ${/^[A-Za-z_][\w.-]*$/.test(s.name) ? s.name : q(s.name)}:`, `    team: ${q(s.team)}`);
    if (s.does) out.push(`    does: ${q(s.does)}`);
    if (s.calls.length) {
      out.push(`    work_ms: ${s.work_ms}`, "    calls:");
      for (const c of s.calls) {
        out.push(`      - to: ${q(c.to)}`, `        timeout_ms: ${c.timeout_ms}`, `        attempts: ${c.attempts}`, `        backoff_ms: ${c.backoff_ms}`, `        forwards_key: ${c.forwards_key}`);
        if (c.parallel) out.push("        parallel: true");
        const f = c.fallback;
        if (f) out.push(`        fallback: { gives: ${q(f.gives)}, ms: ${f.ms}, ${f.eval_pct === undefined ? "" : `eval_pct: ${f.eval_pct}, `}live: ${f.live} }`);
      }
    } else {
      out.push(`    p99_ms: ${s.p99_ms}`, `    error_ms: ${s.error_ms}`, `    cost_usd: ${s.cost_usd}`, `    capacity_rps: ${s.capacity_rps}`);
      if (s.effect) out.push(`    effect: ${q(s.effect)}`, `    dedupes: ${s.dedupes}`);
    }
  }
  return out.join("\n") + "\n";
}
