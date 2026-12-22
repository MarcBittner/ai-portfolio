import {
  BORROW_RAMP_WEEKS,
  BUDGET_PER_QUARTER,
  EMPLOYEE_COST_PER_WEEK,
  PARTNER_COST_PER_WEEK,
  PARTNER_RAMP_WEEKS,
  QUARTER_WEEKS,
  lines,
  milestones,
  teams,
  type LineId,
  type Milestone,
} from "./data.js";

export interface Decision {
  milestone: string;
  cut: string[];
  borrow: number;
  from: LineId | null;
  partners: number;
}

export interface Forecast {
  id: string;
  name: string;
  line: string;
  value: string;
  dueWeek: number;
  dueLabel: string;
  finishWeek: number;
  slackWeeks: number;
  status: "on track" | "at risk" | "will miss";
}

const none = (milestone: string): Decision => ({ milestone, cut: [], borrow: 0, from: null, partners: 0 });

const lineName = (id: LineId) => lines.find((l) => l.id === id)!.name;

const headcount = (line: LineId) =>
  teams.filter((t) => t.line === line).reduce((n, t) => n + t.employees + t.partners, 0);

// Points per engineer per week that reach the milestone; the rest is support and upkeep.
function rate(line: LineId): number {
  const own = teams.filter((t) => t.line === line);
  const perEngineer = own.reduce((n, t) => n + t.velocity, 0) / own.length;
  return perEngineer * 0.6;
}

export function validate(input: unknown): Decision {
  const d = (input ?? {}) as Partial<Decision>;
  const m = milestones.find((x) => x.id === d.milestone);
  if (!m) throw new Error("Unknown milestone.");
  const cut = Array.isArray(d.cut) ? [...new Set(d.cut)] : [];
  for (const id of cut) {
    const s = m.scope.find((x) => x.id === id);
    if (!s) throw new Error("That scope item is not in this milestone.");
    if (s.mvp) throw new Error(`"${s.name}" is part of the minimum release and cannot be deferred.`);
  }
  const borrow = d.borrow ?? 0;
  const partners = d.partners ?? 0;
  if (!Number.isInteger(borrow) || borrow < 0 || borrow > 4) throw new Error("Borrow between 0 and 4 engineers.");
  if (!Number.isInteger(partners) || partners < 0 || partners > 6) throw new Error("Add between 0 and 6 partner engineers.");
  const from = borrow > 0 ? (d.from ?? null) : null;
  if (borrow > 0 && (!from || from === m.line || !lines.some((l) => l.id === from))) {
    throw new Error("Choose another product line to borrow from.");
  }
  return { milestone: m.id, cut, borrow, from, partners };
}

function weeksToFinish(points: number, line: LineId, gained: number, partners: number, lent: number): number {
  const r = rate(line);
  const base = headcount(line) - lent;
  let remaining = points;
  let week = 0;
  while (remaining > 0 && week < 52) {
    week++;
    let people = base;
    if (week > BORROW_RAMP_WEEKS) people += gained;
    if (week > PARTNER_RAMP_WEEKS) people += partners;
    remaining -= people * r;
  }
  return week;
}

function forecast(m: Milestone, decisions: Map<string, Decision>): Forecast {
  const own = decisions.get(m.id) ?? none(m.id);
  const lent = [...decisions.values()]
    .filter((d) => d.from === m.line && d.milestone !== m.id)
    .reduce((n, d) => n + d.borrow, 0);
  const points = m.scope.filter((s) => !own.cut.includes(s.id)).reduce((n, s) => n + s.points, 0);
  const finishWeek = weeksToFinish(points, m.line, own.borrow, own.partners, lent);
  const slackWeeks = m.dueWeek - finishWeek;
  return {
    id: m.id,
    name: m.name,
    line: lineName(m.line),
    value: m.value,
    dueWeek: m.dueWeek,
    dueLabel: m.dueLabel,
    finishWeek,
    slackWeeks,
    status: slackWeeks < 0 ? "will miss" : slackWeeks === 0 ? "at risk" : "on track",
  };
}

export function budget(decisions: Map<string, Decision>) {
  const employees = teams.reduce((n, t) => n + t.employees, 0);
  const partners = teams.reduce((n, t) => n + t.partners, 0);
  const run = (employees * EMPLOYEE_COST_PER_WEEK + partners * PARTNER_COST_PER_WEEK) * QUARTER_WEEKS;
  const added = [...decisions.values()].reduce(
    (n, d) => n + d.partners * PARTNER_COST_PER_WEEK * QUARTER_WEEKS,
    0,
  );
  return { employees, partners, run, added, total: run + added, limit: BUDGET_PER_QUARTER };
}

export function portfolio(decisions: Map<string, Decision>) {
  return { milestones: milestones.map((m) => forecast(m, decisions)), budget: budget(decisions) };
}

export function preview(saved: Map<string, Decision>, input: unknown) {
  const decision = validate(input);
  const next = new Map(saved).set(decision.milestone, decision);
  const before = portfolio(saved);
  const after = portfolio(next);
  const moved = after.milestones.filter(
    (a) => a.finishWeek !== before.milestones.find((b) => b.id === a.id)!.finishWeek,
  );
  return { decision, before, after, moved };
}

const money = (n: number) => `$${(n / 1_000_000).toFixed(2)}M`;

export function executiveUpdate(decisions: Map<string, Decision>): string {
  const { milestones: all, budget: b } = portfolio(decisions);
  const out = ["Product engineering update", ""];
  out.push("Risks");
  const risks = all.filter((m) => m.status !== "on track");
  if (risks.length === 0) out.push("- No milestone is forecast to miss its school date.");
  for (const m of risks) {
    const late = -m.slackWeeks;
    out.push(
      late > 0
        ? `- ${m.name} finishes ${late} week${late === 1 ? "" : "s"} after the ${m.dueLabel}.`
        : `- ${m.name} finishes in the week of the ${m.dueLabel}, with no slack.`,
    );
  }
  out.push("", "Decisions taken");
  if (decisions.size === 0) out.push("- None yet.");
  for (const d of decisions.values()) {
    const m = milestones.find((x) => x.id === d.milestone)!;
    const parts: string[] = [];
    if (d.cut.length) parts.push(`defer ${d.cut.map((id) => m.scope.find((s) => s.id === id)!.name).join(" and ")}`);
    if (d.borrow && d.from) parts.push(`move ${d.borrow} engineers from ${lineName(d.from)}`);
    if (d.partners) parts.push(`add ${d.partners} partner engineers`);
    out.push(`- ${m.name}: ${parts.join("; ") || "no change to scope or staffing"}.`);
  }
  out.push("", "Spend against budget this quarter");
  const gap = b.limit - b.total;
  out.push(`- ${money(b.total)} of ${money(b.limit)}, ${money(Math.abs(gap))} ${gap >= 0 ? "under" : "over"}.`);
  out.push("", "Ask");
  out.push(
    gap < 0
      ? `- Approve ${money(-gap)} above budget, or name a milestone to move.`
      : risks.length
        ? "- Agree which scope moves past the school date, or which line lends people."
        : "- No decision needed this week.",
  );
  return out.join("\n");
}
