import { MODULES, OPERATIONS, type Operation } from "./monolith.js";

export type Plan = Record<string, string>;
export interface Problem { kind: "shared-transaction" | "foreign-write" | "cross-join"; operation: string; services: string[]; tables: string[]; fix: string }

export function access(statement: string): { reads: string[]; writes: string[] } {
  const writes = [...statement.matchAll(/(?:INSERT INTO|UPDATE|DELETE FROM)\s+(\w+)/gi)].map((m) => m[1]!);
  const reads = [...statement.replace(/DELETE FROM/gi, "").matchAll(/(?:FROM|JOIN)\s+(\w+)/gi)].map((m) => m[1]!);
  return { reads: [...new Set(reads)], writes: [...new Set(writes)] };
}

export const ownerOf = (table: string): string => {
  const owner = MODULES.find((m) => m.tables.includes(table));
  if (!owner) throw new Error(`no module owns ${table}`);
  return owner.id;
};

export const DEFAULT_PLAN: Plan = Object.fromEntries(MODULES.map((m) => [m.id, m.id === "bugs" ? "Bug service" : "Monolith"]));

const uniq = <T,>(xs: T[]) => [...new Set(xs)];

export function problemsFor(plan: Plan, op: Operation): Problem[] {
  const svc = (table: string) => plan[ownerOf(table)]!;
  const home = plan[op.module]!;
  const parts = op.statements.map(access);
  const writes = uniq(parts.flatMap((p) => p.writes));
  const out: Problem[] = [];
  const writeServices = uniq(writes.map(svc));
  if (writeServices.length > 1)
    out.push({ kind: "shared-transaction", operation: op.name, services: writeServices, tables: writes,
      fix: "Commit in one service, publish an event through an outbox, and let the others apply it." });
  const foreign = writes.filter((t) => svc(t) !== home);
  if (foreign.length && writeServices.length === 1)
    out.push({ kind: "foreign-write", operation: op.name, services: uniq([home, ...foreign.map(svc)]), tables: foreign,
      fix: "Replace the direct write with a command or event the owning service handles." });
  const reads = uniq(parts.flatMap((p) => p.reads));
  const readServices = uniq([home, ...reads.map(svc)]);
  if (readServices.length > 1)
    out.push({ kind: "cross-join", operation: op.name, services: readServices, tables: reads.filter((t) => svc(t) !== home),
      fix: "Keep a local read copy fed by events, or call the owner's API. No joins across databases." });
  return out;
}

export const analyse = (plan: Plan): Problem[] => OPERATIONS.flatMap((op) => problemsFor(plan, op));

const WEIGHT = { "shared-transaction": 5, "foreign-write": 3, "cross-join": 1 } as const;

export function extractionOrder() {
  return MODULES.map((m) => {
    const plan: Plan = Object.fromEntries(MODULES.map((x) => [x.id, x.id === m.id ? "new" : "Monolith"]));
    const found = analyse(plan);
    return { module: m.id, name: m.name, cost: found.reduce((n, p) => n + WEIGHT[p.kind], 0), problems: found.length };
  }).sort((a, b) => a.cost - b.cost || a.name.localeCompare(b.name));
}

export function decisionRecord(plan: Plan): string {
  const services = uniq(MODULES.map((m) => plan[m.id]!));
  const found = analyse(plan);
  return [
    "# Decision record: service boundaries",
    "Status: proposed",
    "",
    "## Services and the data each one owns",
    ...services.map((s) => `- ${s}: ${MODULES.filter((m) => plan[m.id] === s).flatMap((m) => m.tables).join(", ")}`),
    "",
    "## Rules",
    "- A table has one owning service. Only that service writes it.",
    "- No joins or transactions across services. Changes travel as events from an outbox.",
    "- Consumers record event ids, so a repeat delivery changes nothing.",
    "",
    `## Work needed before the split (${found.length})`,
    ...(found.length ? found.map((p) => `- ${p.operation} (${p.kind}, ${p.tables.join(", ")}): ${p.fix}`) : ["- None."]),
  ].join("\n");
}

export function parsePlan(input: unknown): Plan {
  const plan = { ...DEFAULT_PLAN };
  if (input && typeof input === "object")
    for (const m of MODULES) {
      const v = (input as Record<string, unknown>)[m.id];
      if (typeof v === "string" && /^[A-Za-z ]{1,30}$/.test(v)) plan[m.id] = v;
    }
  return plan;
}
