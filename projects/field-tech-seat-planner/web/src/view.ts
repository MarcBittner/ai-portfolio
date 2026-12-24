import type { Advice, Cover, Need, Office, Option, Route, Seat } from "./types";

export const usd = (x: number) => `${x < 0 ? "-" : ""}$${Math.abs(Math.round(x)).toLocaleString("en-US")}`;
export const one = (x: number) => x.toLocaleString("en-US", { minimumFractionDigits: 1, maximumFractionDigits: 1 });

export const seatName = (city: string | null) => city ?? "No seat";

export function savingLine(a: Advice): string {
  if (!a.passes) return "Every option breaks a limit. This one misses by the least.";
  if (a.city === a.reference) {
    if (a.kind === "none") return "One more seat would cost more than it saves, or would save less than your threshold.";
    return "No other place is cheaper by more than your threshold and passes the checks.";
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
export function placeLabels(marks: Mark[], letter = 9, height = 17): Map<string, Label> {
  const taken: Rect[] = marks.map((m) => [m.x - m.r, m.y - m.r, m.x + m.r, m.y + m.r]);
  const out = new Map<string, Label>();
  for (const { name, x, y, r } of marks) {
    const w = name.length * letter;
    const spots: [Label, Rect][] = [
      [{ x: 0, y: -r - 5, anchor: "middle" }, [x - w / 2, y - r - 5 - height, x + w / 2, y - r - 2]],
      [{ x: r + 5, y: 6, anchor: "start" }, [x + r + 5, y - 10, x + r + 5 + w, y + 10]],
      [{ x: -r - 5, y: 6, anchor: "end" }, [x - r - 5 - w, y - 10, x - r - 5, y + 10]],
      [{ x: 0, y: r + height, anchor: "middle" }, [x - w / 2, y + r + 2, x + w / 2, y + r + height + 4]],
    ];
    const clashes = ([a, b, c, d]: Rect) => taken.filter(([e, f, g, h]) => a < g && c > e && b < h && d > f).length + (a < 0 ? 9 : 0);
    const best = spots.reduce((p, q) => (clashes(q[1]) < clashes(p[1]) ? q : p));
    taken.push(best[1]);
    out.set(name, best[0]);
  }
  return out;
}
