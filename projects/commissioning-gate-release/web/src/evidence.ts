import { isAfter } from "./days";
import type { Change, Data, Part, Person, Point, Test } from "./types";

export type FindingKind = "never" | "failed" | "noReadings" | "clash" | "changed" | "disagree" | "zero" | "signer";
export interface Finding { kind: FindingKind; group: string; text: string }
export interface TestState { test: Test; needs: string[]; gaps: string[]; waitsFor: string[]; ready: boolean }
export interface Judged {
  gate: string; findings: Map<string, Finding[]>; points: Map<string, Point>; tests: TestState[];
  reported: number; needed: Set<string>; notNeeded: string[];
}
export type Hours = Record<string, number>;
export interface PartWork { part: string; lane: string; rechecks: number; corrections: number; hours: number }

/** Address clashes are network work, whichever controllers they sit on. */
export const NETWORK_LANE = "OT";

export function pathOf(parts: Map<string, Part>, id: string): string[] {
  const path: string[] = [];
  for (let at = parts.get(id); at && !path.includes(at.id); at = parts.get(at.behind)) path.push(at.id);
  return path;
}

export const holds = (p: Person | undefined, lane: string, on: string) =>
  !!p?.certified.some((c) => c.lane === lane && (!c.since || on.slice(0, 10) >= c.since));

export const matches = (pattern: string, id: string) =>
  pattern.endsWith("*") ? id.startsWith(pattern.slice(0, -1)) : pattern === id;

function gapHint(field: number, screen: number): string {
  const ratio = Math.abs(field) > Math.abs(screen) ? field / screen : screen / field;
  for (const f of [10, 100, 1000]) if (Math.abs(ratio / f - 1) < 0.05) return ` The two are a factor of ${f} apart, so look at the scaling.`;
  if (Math.abs(ratio + 1) < 0.05) return " The sign is reversed.";
  return "";
}

const num = (s: string) => (s.trim() === "" ? NaN : Number(s));
const norm = (s: string) => s.trim().toLowerCase();

function readings(p: Point, tolerancePct: number): Finding | null {
  if (!p.field.trim() || !p.screen.trim()) return { kind: "noReadings", group: p.on, text: "Signed as a pass, but no pair of readings is recorded." };
  if (p.kind === "state") {
    return norm(p.field) === norm(p.screen) ? null
      : { kind: "disagree", group: p.on, text: `Signed as a pass, but the field showed "${p.field}" and the screen "${p.screen}".` };
  }
  const f = num(p.field), s = num(p.screen), allowed = ((p.high - p.low) * tolerancePct) / 100;
  if (Math.abs(f - s) > allowed + 1e-9) {
    return { kind: "disagree", group: p.on, text: `Signed as a pass, but the field read ${f} ${p.unit} and the screen ${s} ${p.unit}. Allowed: ${+allowed.toFixed(3)}.${gapHint(f, s)}` };
  }
  if (Math.abs(f) <= allowed) return { kind: "zero", group: p.on, text: `Checked at ${f} ${p.unit}. A wrong scale does not show at zero.` };
  return null;
}

export const changeVoids = (c: Change, p: Point, path: string[]) => path.includes(c.on) && (!c.compare || c.touched.includes(p.id));

export function judge(d: Data, gate: string): Judged {
  const parts = new Map(d.parts.filter((p) => p.gate === gate).map((p) => [p.id, p]));
  const list = d.points.filter((p) => p.gate === gate);
  const changes = d.changes.filter((c) => c.gate === gate);
  const people = new Map(d.people.map((p) => [p.id, p]));
  const byAddress = new Map<string, string[]>();
  for (const p of parts.values()) {
    const a = norm(p.address);
    if (a) byAddress.set(a, [...(byAddress.get(a) ?? []), p.id]);
  }

  const findings = new Map<string, Finding[]>();
  for (const p of list) {
    const path = pathOf(parts, p.on), lane = parts.get(p.on)!.lane, f: Finding[] = [];
    if (!p.result) f.push({ kind: "never", group: p.on, text: "Never checked." });
    else if (p.result === "fail") f.push({ kind: "failed", group: p.on, text: "The last check failed and nothing newer is recorded." });
    for (const [address, ids] of byAddress) {
      if (ids.length > 1 && path.some((x) => ids.includes(x))) {
        f.push({ kind: "clash", group: address, text: `${ids.join(" and ")} both answer to ${parts.get(ids[0])!.address.trim()}. The value may come from the other one.` });
      }
    }
    if (p.result === "pass") {
      for (const c of changes) {
        if (changeVoids(c, p, path) && !isAfter(p.checkedOn, c.madeOn)) {
          const before = isAfter(c.madeOn, p.checkedOn);
          f.push({ kind: "changed", group: c.id, text: before ? `Checked on ${p.checkedOn}, before ${c.id} changed ${c.on} on ${c.madeOn}.`
            : `Checked on ${p.checkedOn}, the day ${c.id} changed ${c.on}. No times show that the check came later.` });
        }
      }
      const r = readings(p, d.rules.tolerancePct);
      if (r) f.push(r);
      const signers = [...new Set([p.signedBy, p.cosignedBy].filter(Boolean))];
      if (!signers.some((s) => holds(people.get(s), lane, p.checkedOn))) {
        f.push({ kind: "signer", group: p.signedBy || "nobody", text: `Signed by ${signers.join(" and ") || "nobody"}. Nobody certified for ${lane} on that day signed it.` });
      }
    }
    findings.set(p.id, f);
  }

  const states = new Map<string, TestState>();
  const needed = new Set<string>();
  const visit = (t: Test): TestState => {
    const known = states.get(t.id);
    if (known) return known;
    const needs = list.filter((p) => t.needs.some((n) => matches(n, p.id))).map((p) => p.id);
    needs.forEach((n) => needed.add(n));
    const gaps = needs.filter((n) => findings.get(n)!.length);
    const waitsFor = t.after.filter((a) => !visit(tests.find((x) => x.id === a)!).ready);
    const s = { test: t, needs, gaps, waitsFor, ready: !gaps.length && !waitsFor.length };
    states.set(t.id, s);
    return s;
  };
  const tests = d.tests.filter((t) => t.gate === gate);
  const ordered = tests.map(visit);
  return {
    gate, findings, points: new Map(list.map((p) => [p.id, p])), tests: ordered, needed,
    reported: list.length ? list.filter((p) => p.result === "pass").length / list.length : 0,
    notNeeded: list.filter((p) => !needed.has(p.id) && findings.get(p.id)!.length).map((p) => p.id),
  };
}

/** Hours by lane to prove these points: set-up at each controller, a recheck for each point, and corrections first. */
export function workFor(d: Data, j: Judged, ids: Iterable<string>): { hours: Hours; items: PartWork[] } {
  const parts = new Map(d.parts.filter((p) => p.gate === j.gate).map((p) => [p.id, p]));
  const items = new Map<string, PartWork>();
  const wrongScale = new Set<string>(), clashes = new Set<string>();
  for (const id of new Set(ids)) {
    const p = j.points.get(id)!, f = j.findings.get(id)!;
    if (!f.length) continue;
    const it = items.get(p.on) ?? { part: p.on, lane: parts.get(p.on)!.lane, rechecks: 0, corrections: 0, hours: 0 };
    items.set(p.on, it);
    it.rechecks++;
    if (f.some((x) => x.kind === "failed")) it.corrections++;
    if (f.some((x) => x.kind === "disagree") && !wrongScale.has(p.on)) { wrongScale.add(p.on); it.corrections++; }
    f.filter((x) => x.kind === "clash").forEach((x) => clashes.add(x.group));
  }
  for (const c of clashes) items.set(`address ${c}`, { part: `Address ${c}`, lane: NETWORK_LANE, rechecks: 0, corrections: 1, hours: 0 });
  const hours: Hours = {};
  for (const it of items.values()) {
    it.hours = (it.rechecks ? d.rules.setupHours : 0) + (it.rechecks * d.rules.recheckMinutes) / 60 + it.corrections * d.rules.fixHours;
    hours[it.lane] = (hours[it.lane] ?? 0) + it.hours;
  }
  return { hours, items: [...items.values()] };
}
