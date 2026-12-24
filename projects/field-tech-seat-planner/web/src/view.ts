import type { Advice, Cover, Need, Office, Option, Route, Scenario, Seat, Stress } from "./types";

export const usd = (x: number) => `${x < 0 ? "-" : ""}$${Math.abs(Math.round(x)).toLocaleString("en-US")}`;
export const one = (x: number) => x.toLocaleString("en-US", { minimumFractionDigits: 1, maximumFractionDigits: 1 });

export const seatName = (city: string | null) => city ?? "No seat";

export function savingLine(a: Advice): string {
  if (!a.passes) return "Every option breaks a limit. This one misses by the least.";
  if (a.city === a.reference) {
    if (a.kind === "none") return "One more seat would cost more than it saves, or save less than your threshold.";
    return "No other option passes the checks and saves enough to change the seat.";
  }
  const other = a.reference ? `refilling in ${a.reference}` : "adding no seat";
  return `${usd(Math.abs(a.saving))} a year ${a.saving >= 0 ? "less" : "more"} than ${other}.`;
}

/** Cheapest first, but options that break a limit go last. */
export function ranked(options: Option[]): Option[] {
  return [...options].sort((a, b) => Number(a.fails.length > 0) - Number(b.fails.length > 0) || a.yearly - b.yearly);
}

/** The rows a decision needs: the advice, its near equals, the reference, no seat at all, and what was refused. */
export function shortlist(options: Option[], a: Advice): Option[] {
  const keep = new Set([a.city, a.reference, null, ...a.equal, ...(a.blocked ? [a.blocked.city] : [])]);
  return ranked(options).filter((o) => keep.has(o.city));
}

/** What the stress test means for the choice among cities that cost nearly the same. */
export function sturdiest(s: Stress, options: Option[], a: Advice): string {
  const holds = (city: string | null) => s.score[s.contenders.indexOf(city)] ?? 0;
  const cost = (city: string | null) => options.find((o) => o.city === city)!.yearly;
  const n = s.cases.length, mine = holds(a.city);
  const best = [...a.equal].filter((c) => s.contenders.includes(c)).sort((x, y) => holds(y) - holds(x))[0];
  if (best !== undefined && holds(best) > mine)
    return `${best} holds in ${holds(best)} of ${n} cases, ${seatName(a.city)} in ${mine}. ${best} costs ${usd(cost(best) - cost(a.city))} a year more today, inside your threshold: hire in ${best} first.`;
  if (mine === 0) return `The advice holds in none of the ${n} cases. Check the numbers above before you act on it.`;
  if (mine === Math.max(...s.score)) return `The advice holds in ${mine} of ${n} cases, as often as any other candidate.`;
  return `The advice holds in ${mine} of ${n} cases. ${seatName(s.contenders[s.score.indexOf(Math.max(...s.score))])} holds in ${Math.max(...s.score)}.`;
}

export type CostLine = { name: string; value: number; sum?: boolean };

export function costLines({ cost }: Option): CostLine[] {
  const paid = cost.seats + cost.partner + cost.mileage + cost.ship, time = cost.desk + cost.lost;
  return [
    { name: "Technician seats", value: cost.seats }, { name: "Partner", value: cost.partner },
    { name: "Driving", value: cost.mileage }, { name: "Shipping", value: cost.ship },
    { name: "Paid out", value: paid, sum: true },
    { name: "Help desk hours", value: cost.desk }, { name: "Lost working days", value: cost.lost },
    { name: "Working time", value: time, sum: true },
  ];
}

const RULE_NAMES = [
  "stopped_days", "routine_days", "partner_days", "max_drive", "load", "walkups_to_desk", "desk_spare", "seat_cost", "mile_cost",
  "callout", "partner_hour", "lost_day", "desk_hour", "ship_cost", "min_saving", "growth", "gap_weeks",
];

/** Settings saved by an older version of the page, or damaged ones, must not break it. */
export function usableScenario(x: unknown): x is Scenario {
  const s = x as Partial<Scenario> | null;
  return !!s && Array.isArray(s.offices) && Array.isArray(s.team) && !!s.playbook && !!s.rules
    && RULE_NAMES.every((k) => typeof (s.rules as Record<string, unknown>)[k] === "number");
}

export function coverText(c: Cover | undefined): string {
  if (!c || c.how === "none") return "Nothing needed";
  if (c.how === "resident") return "Technician on site";
  return c.how === "drive" ? `Drive from ${c.from}` : "Partner";
}

export function byCategory(needs: Need[]): { category: string; tickets: number; hours: number; route: Route }[] {
  const out = new Map<string, { category: string; tickets: number; hours: number; route: Route }>();
  for (const n of needs)
    for (const [category, c] of Object.entries(n.categories)) {
      const row = out.get(category) ?? { category, tickets: 0, hours: 0, route: c.route };
      row.tickets += c.tickets;
      row.hours += c.hours;
      out.set(category, row);
    }
  return [...out.values()].sort((a, b) => b.hours - a.hours);
}

const cell = (x: string | number) => (/[",\n]/.test(String(x)) ? `"${String(x).replaceAll('"', '""')}"` : String(x));
const csv = (rows: (string | number)[][]) => rows.map((r) => r.map(cell).join(",")).join("\n") + "\n";

export const officesCsv = (offices: Office[]) =>
  csv([["office", "people", "lat", "lon"], ...offices.map((o) => [o.office, o.people, o.lat, o.lon])]);
export const teamCsv = (team: Seat[]) => csv([["seat", "home", "hours"], ...team.map((t) => [t.seat, t.home, t.hours])]);

/** A number the server will take, or null while someone is still typing. */
export function readNumber(text: string, min: number, max: number, whole = false): number | null {
  if (text.trim() === "") return null;
  const x = Number(text);
  return Number.isFinite(x) && x >= min && x <= max && (!whole || Number.isInteger(x)) ? x : null;
}

export type Label = { x: number; y: number; anchor: "start" | "middle" | "end" };
type Mark = { name: string; x: number; y: number; r: number };
type Rect = [left: number, top: number, right: number, bottom: number];

/** Puts each name above, below or beside its mark, in the first place that covers no mark and no earlier name. */
export function placeLabels(marks: Mark[], letter = 10, height = 17): Map<string, Label> {
  const taken: Rect[] = marks.map((m) => [m.x - m.r, m.y - m.r, m.x + m.r, m.y + m.r]);
  const out = new Map<string, Label>();
  for (const { name, x, y, r } of marks) {
    const w = name.length * letter;
    const spots: [Label, Rect][] = [
      [{ x: 0, y: -r - 5, anchor: "middle" }, [x - w / 2, y - r - 5 - height, x + w / 2, y - r - 2]],
      [{ x: r + 5, y: 6, anchor: "start" }, [x + r + 5, y - 10, x + r + 5 + w, y + 10]],
      [{ x: -r - 5, y: 6, anchor: "end" }, [x - r - 5 - w, y - 10, x - r - 5, y + 10]],
      [{ x: 0, y: r + height, anchor: "middle" }, [x - w / 2, y + r + 2, x + w / 2, y + r + height + 4]],
      ...[[r, -r, "start"], [-r, -r, "end"], [r, r + 14, "start"], [-r, r + 14, "end"]].map(([dx, dy, anchor]) => {
        const left = x + (dx as number) - (anchor === "end" ? w : 0), base = y + (dy as number);
        return [{ x: dx, y: dy, anchor } as Label, [left, base - 13, left + w, base + 3] as Rect] as [Label, Rect];
      }),
    ];
    const clashes = ([a, b, c, d]: Rect) => taken.filter(([e, f, g, h]) => a < g && c > e && b < h && d > f).length + (a < 0 ? 9 : 0);
    const best = spots.reduce((p, q) => (clashes(q[1]) < clashes(p[1]) ? q : p));
    taken.push(best[1]);
    out.set(name, best[0]);
  }
  return out;
}
