import { PRODUCTS, type Account, type Blocker, type Product, type Stage, type Workload } from "./data";

// Share of a workload's at-scale spend that the forecast counts, by how far it has got.
export const STAGE_WEIGHT: Record<Stage, number> = {
  Identified: 0.1, Evaluating: 0.25, Pilot: 0.5, Ramping: 0.8, "In production": 1,
};
const BLOCKED_FACTOR = 0.4;
const RAMP_MONTHS = 18;

export const money = (n: number): string => {
  const a = Math.abs(n), s = n < 0 ? "-" : "";
  return a >= 1_000_000 ? `${s}$${(a / 1_000_000).toFixed(2)}M` : `${s}$${Math.round(a / 1000)}K`;
};

export const monthly = (a: Account, back = 0): number =>
  PRODUCTS.reduce((sum, p) => sum + (a.history[p]?.at(-1 - back) ?? 0), 0);

export const openBlocker = (w: Workload, cleared: string[]): Blocker | undefined =>
  w.blocker && !cleared.includes(w.blocker.id) ? w.blocker : undefined;

export interface Action { kind: "Risk" | "Unblock" | "Expand" | "Commercial"; text: string; owner: string; value: number }

export function nextActions(a: Account, cleared: string[] = []): Action[] {
  const out: Action[] = [];
  for (const p of PRODUCTS) {
    const h = a.history[p];
    if (!h) continue;
    const change = h[h.length - 1] / h[h.length - 4] - 1;
    if (change <= -0.1) {
      out.push({ kind: "Risk", owner: a.architect, value: (h[h.length - 4] - h[h.length - 1]) * 12,
        text: `${p} usage is down ${Math.round(-change * 100)}% in three months. Find which service moved and why.` });
    }
  }
  for (const w of a.workloads) {
    const b = openBlocker(w, cleared);
    if (b) {
      out.push({ kind: "Unblock", owner: b.owner, value: w.monthlyAtScale * 12,
        text: `${w.name}: clear ${b.kind.toLowerCase()} (open ${b.daysOpen} days). ${b.note}.` });
    } else if (w.stage !== "In production") {
      out.push({ kind: "Expand", owner: a.architect, value: w.monthlyAtScale * 12,
        text: `${w.name}: move from ${w.stage.toLowerCase()} to production, replacing ${w.incumbent.toLowerCase()}.` });
    }
  }
  const pace = attainment(a);
  if (pace >= 1.15) {
    out.push({ kind: "Commercial", owner: a.ae, value: monthly(a) * 12,
      text: `Usage is ${Math.round(pace * 100)}% of commit pace. Open the early renewal before the commit runs out.` });
  } else if (pace < 0.85) {
    out.push({ kind: "Commercial", owner: a.ae, value: a.annualCommit - a.usedThisYear,
      text: `Usage is ${Math.round(pace * 100)}% of commit pace. Agree a recovery plan with the sponsor before year end.` });
  }
  const order = { Risk: 0, Unblock: 1, Commercial: 2, Expand: 3 };
  return out.sort((x, y) => order[x.kind] - order[y.kind] || y.value - x.value);
}

export const attainment = (a: Account): number => a.usedThisYear / ((a.annualCommit * a.monthsIntoYear) / 12);

export function health(a: Account, cleared: string[] = []): "At risk" | "Watch" | "On plan" {
  const actions = nextActions(a, cleared);
  if (actions.some((x) => x.kind === "Risk") || attainment(a) < 0.75) return "At risk";
  if (a.workloads.some((w) => (openBlocker(w, cleared)?.daysOpen ?? 0) > 30) || attainment(a) < 0.9) return "Watch";
  return "On plan";
}

export function scorecard(a: Account, cleared: string[] = []) {
  const now = monthly(a);
  return {
    id: a.id, name: a.name, sector: a.sector, engineers: a.engineers,
    runRate: now * 12, growth: now / monthly(a, 3) - 1, attainment: attainment(a), health: health(a, cleared),
    blocked: a.workloads.filter((w) => openBlocker(w, cleared)).reduce((s, w) => s + w.monthlyAtScale * 12, 0),
    next: nextActions(a, cleared)[0]?.text ?? "No open action",
  };
}

/** Monthly list-price consumption for each plan year: today's run rate plus each workload's remaining ramp. */
export function forecast(a: Account, years: number, cleared: string[] = []): number[] {
  const base = monthly(a);
  const gain = a.workloads.reduce((sum, w) => {
    const current = w.stage === "In production" || w.stage === "Ramping" ? (a.history[w.product]?.at(-1) ?? 0) : 0;
    const room = Math.max(0, w.monthlyAtScale - current);
    return sum + room * STAGE_WEIGHT[w.stage] * (openBlocker(w, cleared) ? BLOCKED_FACTOR : 1);
  }, 0);
  return Array.from({ length: years }, (_, y) => {
    let total = 0;
    for (let m = y * 12; m < (y + 1) * 12; m++) total += base + gain * Math.min(1, (m + 1) / RAMP_MONTHS);
    return Math.round(total);
  });
}

export interface Terms { years: number; annualCommit: number; discount: number; ramp: boolean }

export function structureDeal(a: Account, t: Terms, cleared: string[] = []) {
  const list = forecast(a, t.years, cleared);
  const rows = list.map((gross, i) => {
    // A ramped deal asks for less in year one and more later, keeping the same total.
    const shape = !t.ramp || t.years === 1 ? 1 : 0.7 + (0.6 * i) / (t.years - 1);
    const commit = Math.round(t.annualCommit * shape);
    const net = Math.round(gross * (1 - t.discount / 100));
    return { year: i + 1, list: gross, net, commit, gap: net - commit };
  });
  const total = (k: "list" | "net" | "commit") => rows.reduce((s, r) => s + r[k], 0);
  const shortfall = rows.reduce((s, r) => s + Math.max(0, -r.gap), 0);
  const approvals = [
    ...(t.discount > 15 ? [{ who: "Deal Desk", why: `discount of ${t.discount}% is above 15%` }] : []),
    ...(t.discount > 25 ? [{ who: "Finance", why: `discount of ${t.discount}% is above 25%` }] : []),
    ...(t.years > 1 || t.ramp ? [{ who: "Legal", why: "multi-year or ramped terms" }] : []),
    ...(shortfall > 0 ? [{ who: "Finance", why: `forecast is ${money(shortfall)} short of commit` }] : []),
  ];
  const fit = shortfall > total("commit") * 0.1 ? "Over-committed"
    : total("net") > total("commit") * 1.25 ? "Under-committed" : "Fits the forecast";
  return { rows, totalNet: total("net"), totalCommit: total("commit"), shortfall, approvals, fit };
}

export const suggestedCommit = (a: Account, t: Omit<Terms, "annualCommit">, cleared: string[] = []): number => {
  const list = forecast(a, t.years, cleared);
  const avg = (list.reduce((s, x) => s + x, 0) / t.years) * (1 - t.discount / 100);
  return Math.floor((avg * 0.9) / 50_000) * 50_000;
};

/** What Product should hear: asks from limits and pricing, ranked by yearly spend waiting on them. */
export function productSignals(accounts: Account[], cleared: string[] = []) {
  return accounts.flatMap((a) => a.workloads.flatMap((w) => {
    const b = openBlocker(w, cleared);
    return b?.ask ? [{ account: a.name, product: w.product as Product, kind: b.kind, ask: b.ask, evidence: b.note,
      waiting: w.monthlyAtScale * 12, daysOpen: b.daysOpen }] : [];
  })).sort((x, y) => y.waiting - x.waiting);
}
