export type RoleId = "end_user" | "mission_owner" | "buyer" | "authorizing_official";
export const STAGES = ["concept", "spec", "prototype", "build", "demo", "production", "iteration"] as const;
export type Stage = (typeof STAGES)[number];

export interface Item {
  id: string; title: string; evidence: string[]; askedBy: RoleId;
  value: number; points: number; due?: number; deps: string[]; upstream?: boolean;
}
export interface Approval { kind: "ATO" | "ATC"; by: RoleId }
export interface Desk {
  product: string; stage: Stage; capacity: number;
  roles: { id: RoleId; name: string; who: string; decides: string }[];
  observations: { id: string; visit: string; note: string }[];
  items: Item[]; approvals: Approval[]; evalOffline: boolean | null; packaged: boolean;
}
export interface Plan {
  iterations: { n: number; items: string[]; points: number }[];
  late: { id: string; due: number; lands: number | null; why: string }[];
  blocked: { id: string; why: string }[];
}

// Commitments first (earliest due, inherited by prerequisites), then value per point.
export function sequence(desk: Desk): Plan {
  const byId = new Map(desk.items.map((i) => [i.id, i]));
  const due = new Map<string, number>(desk.items.map((i) => [i.id, i.due ?? Infinity]));
  for (let pass = 0; pass < desk.items.length; pass++)
    for (const i of desk.items)
      for (const d of i.deps) if (due.has(d)) due.set(d, Math.min(due.get(d)!, due.get(i.id)!));

  const plan: Plan = { iterations: [], late: [], blocked: [] };
  const landed = new Map<string, number>();
  let open = [...desk.items].sort(
    (a, b) => (due.get(a.id)! - due.get(b.id)! || 0) || b.value / b.points - a.value / a.points || a.id.localeCompare(b.id),
  );
  for (let n = 1; open.length && n <= 50; n++) {
    const it = { n, items: [] as string[], points: 0 };
    for (let again = true; again; ) {
      again = false;
      for (const i of open) {
        if (landed.has(i.id) || it.points + i.points > desk.capacity || !i.deps.every((d) => landed.has(d))) continue;
        it.items.push(i.id); it.points += i.points; landed.set(i.id, n); again = true;
        break;
      }
    }
    if (!it.items.length) break;
    open = open.filter((i) => !landed.has(i.id));
    plan.iterations.push(it);
  }
  for (const i of open) {
    const missing = i.deps.filter((d) => !byId.has(d));
    plan.blocked.push({
      id: i.id,
      why: missing.length ? `depends on ${missing.join(", ")}, not in the backlog`
        : i.points > desk.capacity ? `${i.points} points exceed one iteration (${desk.capacity}); split it` : `waits on ${i.deps.filter((d) => !landed.has(d)).join(", ")}`,
    });
  }
  for (const i of desk.items) {
    const lands = landed.get(i.id) ?? null;
    if (i.due !== undefined && (lands === null || lands > i.due))
      plan.late.push({ id: i.id, due: i.due, lands, why: `capacity ${desk.capacity} points per iteration cannot carry it and its prerequisites` });
  }
  return plan;
}

export function itemProblems(desk: Desk, item: Item): string[] {
  const seen = new Set(desk.observations.map((o) => o.id));
  const out: string[] = [];
  const observed = item.evidence.some((e) => seen.has(e));
  if (!observed && item.askedBy === "buyer") out.push("asked by the buyer only: no end-user observation behind it");
  if (!observed && item.askedBy === "end_user") out.push("attributed to the end user but cites no observation");
  return out;
}

export function approve(desk: Desk, kind: Approval["kind"], by: RoleId): { ok: boolean; reason: string } {
  const role = desk.roles.find((r) => r.id === by);
  if (!role) return { ok: false, reason: "unknown role" };
  if (by !== "authorizing_official")
    return { ok: false, reason: `${role.name} cannot sign ${kind}. ${role.name} decides: ${role.decides.toLowerCase()}. Only the authorizing official signs.` };
  if (!desk.items.some((i) => i.askedBy === "authorizing_official")) return { ok: false, reason: "no authorization work in the backlog" };
  if (!desk.approvals.some((a) => a.kind === kind)) desk.approvals.push({ kind, by });
  return { ok: true, reason: `${kind} recorded, signed by the authorizing official` };
}

export function gate(desk: Desk): { next: Stage | null; reasons: string[] } {
  const next = STAGES[STAGES.indexOf(desk.stage) + 1] ?? null;
  const r: string[] = [];
  if (next === "prototype") {
    for (const i of desk.items) for (const p of itemProblems(desk, i)) r.push(`${i.id}: ${p}`);
    if (!desk.items.some((i) => i.askedBy === "mission_owner")) r.push("no outcome from the mission owner");
  }
  if (next === "build") {
    const ids = new Set(desk.items.map((i) => i.id));
    for (const i of desk.items) for (const d of i.deps) if (!ids.has(d)) r.push(`${i.id}: upstream interface ${d} is not specified`);
  }
  if (next === "demo" && desk.evalOffline !== true) r.push("the disconnected evaluation has not passed");
  if (next === "production") {
    for (const k of ["ATO", "ATC"] as const) if (!desk.approvals.some((a) => a.kind === k)) r.push(`no ${k} from the authorizing official`);
    if (!desk.packaged) r.push("Delivery has no install package and runbook");
  }
  if (next === "iteration" && desk.observations.length < 4) r.push("record what end users did with the released product (a new observation)");
  return { next, reasons: r };
}

export function view(desk: Desk, who: "product" | "growth" | "delivery" | "engineering"): { title: string; rows: string[] } {
  const plan = sequence(desk);
  const at = (id: string) => plan.iterations.find((x) => x.items.includes(id))?.n ?? "not scheduled";
  if (who === "product")
    return { title: "Head of Product: what each item rests on", rows: desk.items.map((i) => `${i.id} ${i.title} | evidence: ${i.evidence.join(", ") || "none"} | asked by: ${i.askedBy.replace("_", " ")}`) };
  if (who === "growth")
    return { title: "Head of Growth: what can be shown, and when", rows: desk.items.filter((i) => !i.upstream).map((i) => `iteration ${at(i.id)}: ${i.title}`) };
  if (who === "delivery")
    return { title: "Head of Delivery: commitments and handoff", rows: [...desk.items.filter((i) => i.due !== undefined).map((i) => `${i.id} due iteration ${i.due}, lands ${at(i.id)}`), `install package: ${desk.packaged ? "ready" : "missing"}`] };
  return { title: "Head of Engineering: dependencies", rows: desk.items.filter((i) => i.deps.length || i.upstream).map((i) => `${i.id}${i.upstream ? " (upstream team)" : ""} needs: ${i.deps.join(", ") || "nothing"}`) };
}

export function backlogMarkdown(desk: Desk): string {
  const plan = sequence(desk);
  const byId = new Map(desk.items.map((i) => [i.id, i]));
  const lines = [`# Backlog: ${desk.product}`, "", `Stage: ${desk.stage}. Capacity: ${desk.capacity} points per iteration.`];
  for (const it of plan.iterations) {
    lines.push("", `## Iteration ${it.n} (${it.points} points)`);
    for (const id of it.items) {
      const i = byId.get(id)!;
      lines.push(`- [ ] ${i.id} ${i.title}${i.due ? ` (committed: iteration ${i.due})` : ""}`);
    }
  }
  for (const l of plan.late) lines.push("", `Commitment at risk: ${l.id} due ${l.due}, lands ${l.lands ?? "never"}.`);
  for (const b of plan.blocked) lines.push("", `Blocked: ${b.id}, ${b.why}.`);
  return lines.join("\n") + "\n";
}

export interface Draft { title: string; askedBy: RoleId; points: number; value: number }

// Local default: no network, no model. A role other than end_user is taken only when the note names it.
export function localDraft(note: string): Draft {
  const t = note.toLowerCase();
  const askedBy: RoleId = /authoriz|accredit|\bato\b|\batc\b/.test(t) ? "authorizing_official"
    : /commander|mission/.test(t) ? "mission_owner" : /contract|program office|budget|fund/.test(t) ? "buyer" : "end_user";
  const first = note.trim().split(/(?<=[.!?])\s/)[0] ?? "";
  return { title: `Fix: ${first.replace(/[.!?]+$/, "").slice(0, 80)}`, askedBy, points: 3, value: 5 };
}
