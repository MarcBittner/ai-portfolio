export type Pointer = { field: string; line: number; quote: string };
export type Decision = "callback" | "lawyer" | "keep";
export type State = {
  asOf: string; perDay: number; prep: number;
  answers: Record<string, Record<string, string>>;
  readings: Record<string, Pointer[]>;
  decisions: Record<string, Decision>;
};

const KEY = "turned-away-caller-recheck-v1";
export const fresh = (): State => ({ asOf: "2026-12-28", perDay: 4, prep: 7, answers: {}, readings: {}, decisions: {} });

const map = (v: unknown) => (v && typeof v === "object" && !Array.isArray(v) ? (v as Record<string, never>) : {});
const whole = (v: unknown, low: number, high: number, or: number) =>
  typeof v === "number" && Number.isInteger(v) && v >= low && v <= high ? v : or;

/** Whatever an old or damaged browser entry holds, the page must open. */
export function parse(raw: string | null): State {
  const base = fresh();
  try {
    const s = map(JSON.parse(raw ?? "{}")) as Record<string, unknown>;
    return {
      asOf: validDay(s.asOf) ? s.asOf : base.asOf,
      perDay: whole(s.perDay, 1, 50, base.perDay), prep: whole(s.prep, 0, 60, base.prep),
      answers: map(s.answers), readings: map(s.readings), decisions: map(s.decisions),
    };
  } catch {
    return base;
  }
}

export function validDay(v: unknown): v is string {
  return typeof v === "string" && /^20\d\d-\d\d-\d\d$/.test(v) && !Number.isNaN(Date.parse(v));
}

export function load(): State {
  try { return parse(localStorage.getItem(KEY)); } catch { return fresh(); }
}

export function save(s: State) {
  try { localStorage.setItem(KEY, JSON.stringify(s)); } catch { /* private mode: the page works, it just forgets */ }
}

const MONTHS = "January February March April May June July August September October November December".split(" ");
export function day(iso: string): string {
  const [y, m, d] = iso.split("-").map(Number);
  return `${MONTHS[m - 1]} ${d}, ${y}`;
}

export function weekday(iso: string): string {
  const [y, m, d] = iso.split("-").map(Number);
  const w = new Date(Date.UTC(y, m - 1, d)).getUTCDay();
  return `${["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"][w]}, ${MONTHS[m - 1].slice(0, 3)} ${d}`;
}

export function span(from: string, to: string): string {
  if (from === to) return day(from);
  const [a, b] = [from.split("-"), to.split("-")];
  if (a[0] === b[0] && a[1] === b[1]) return `${MONTHS[+a[1] - 1]} ${+a[2]} to ${+b[2]}, ${a[0]}`;
  return `${day(from)} to ${day(to)}`;
}

export const daysLeft = (n: number) => (n === 0 ? "last day today" : n === 1 ? "1 day left" : `${n} days left`);

/** Which words of a line to mark. Quotes from a masked transcript may not be in the line: then the whole line is marked. */
export function marks(text: string, quotes: string[]): { text: string; on: boolean }[] {
  const on = new Array<boolean>(text.length).fill(false);
  for (const q of quotes) {
    const at = text.toLowerCase().indexOf(q.toLowerCase());
    if (at < 0) on.fill(true); else on.fill(true, at, at + q.length);
  }
  const out: { text: string; on: boolean }[] = [];
  for (let i = 0; i < text.length; i++) {
    const last = out[out.length - 1];
    if (last && last.on === on[i]) last.text += text[i]; else out.push({ text: text[i], on: on[i] });
  }
  return out;
}
