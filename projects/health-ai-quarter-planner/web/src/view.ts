import type { Agreement, Decision, Finding, Portfolio, Reading, Status, Work } from "./types";

export const WEEKS = 13;

export const PURPOSES: Record<string, string> = {
  quality_improvement: "quality improvement", utilization_review: "utilization review",
  external_quality_review: "external quality review", program_evaluation: "program evaluation",
  public_reporting: "public reporting", payment_integrity: "payment integrity",
  research: "research", internal_operations: "internal operations",
};

export function money(k: number): string {
  if (Math.abs(k) < 1000) return `$${k}k`;
  return `$${(k / 1000).toFixed(2).replace(/0$/, "")}m`;
}

export function signed(k: number): string {
  return k === 0 ? "no change" : `${k > 0 ? "+" : "-"}${money(Math.abs(k))}`;
}

export function weekDate(start: string, week: number): string {
  const d = new Date(`${start}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + 7 * (week - 1));
  return d.toLocaleDateString("en-US", { month: "short", day: "numeric", timeZone: "UTC" });
}

export function verdict(decisions: Decision[]): string {
  const n = (...s: Status[]) => decisions.filter((d) => s.includes(d.status)).length;
  const parts = [`Go ahead with ${n("start", "later")}`];
  if (n("hold", "late")) parts.push(`hold ${n("hold", "late")}`);
  if (n("stop")) parts.push(`stop ${n("stop")}`);
  return parts.length === 1 ? parts[0] : `${parts.slice(0, -1).join(", ")} and ${parts[parts.length - 1]}`;
}

const ORDER: Status[] = ["start", "later", "hold", "late", "stop"];
export function sorted(decisions: Decision[]): Decision[] {
  return [...decisions].sort((a, b) =>
    ORDER.indexOf(a.status) - ORDER.indexOf(b.status) || (a.start_week ?? 0) - (b.start_week ?? 0) || b.worth_k - a.worth_k);
}

export function reply(p: Portfolio, work: string, f: Finding, answer: "granted" | "refused" | null): Portfolio {
  const others = p.replies.filter((r) => !(r.work === work && r.agreement === f.agreement && r.rule === f.rule));
  return { ...p, replies: answer ? [...others, { work, agreement: f.agreement, rule: f.rule as string, answer }] : others };
}

export function replaceWork(p: Portfolio, work: Work): Portfolio {
  return { ...p, works: p.works.map((w) => (w.id === work.id ? work : w)) };
}

export function replaceAgreement(p: Portfolio, a: Agreement): Portfolio {
  return { ...p, agreements: p.agreements.map((x) => (x.id === a.id ? a : x)) };
}

/** An agreement without a table could never be used, so a new one comes with a table of its own. */
export function addAgreement(p: Portfolio, name: string): [Portfolio, string] {
  const taken = new Set([...p.agreements.map((a) => a.id), ...p.tables.map((t) => t.id)]);
  let n = 1;
  while (taken.has(`added-${n}`)) n++;
  const id = `added-${n}`;
  const agreement: Agreement = {
    id, name, owner: "Data owner", person_level: true, text: "", quotes: {}, confirm: [],
    terms: { purposes: null, train: "silent", outside: "silent", abroad: "silent", link: "silent",
      human_review: null, smallest_cell: null, ends: null, notice_days: null },
  };
  const table = { id, name: `${name} table`.slice(0, 90), agreements: [id], tables: [], build_weeks: 0 };
  return [{ ...p, agreements: [...p.agreements, agreement], tables: [...p.tables, table] }, id];
}

export function applyReading(a: Agreement, text: string, r: Reading): Agreement {
  return { ...a, text, terms: r.terms, quotes: r.quotes, confirm: r.confirm };
}

/** Which weeks of a 13 week row each bar covers. Bars that overlap go on their own line. */
export function lanes<T extends { from: number; to: number }>(bars: T[]): T[][] {
  const out: T[][] = [];
  for (const b of bars) {
    const lane = out.find((l) => l.every((x) => x.to < b.from || x.from > b.to));
    if (lane) lane.push(b);
    else out.push([b]);
  }
  return out;
}
