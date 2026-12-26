import corrected from "../../research/corrected.py?raw";
import prototype from "../../research/prototype.py?raw";
import tokens from "../../engine/src/tokens.rs?raw";
import type { Case, Drill, Report, Seen, Settings } from "./types";

export const DEFAULTS: Settings = { threshold: 1.5, cost_bps: 5, notional: 100_000, delay: 0, margin: 3 };

export type CodeLine = { file: string; line: number; text: string };

function find(file: string, source: string, text: string): CodeLine {
  const line = source.split("\n").findIndex((l) => l.includes(text));
  if (line < 0) throw new Error(`${file} has no line with ${text}`);
  return { file, line: line + 1, text: source.split("\n")[line].trim() };
}

const nb = (t: string) => find("research/prototype.py", prototype, t);
const ok = (t: string) => find("research/corrected.py", corrected, t);
const rs = (t: string) => find("engine/src/tokens.rs", tokens, t);

export const CAUSES = [
  {
    name: "Uses headlines before they arrived",
    side: "notebook",
    why: "The notebook sorts news by the vendor's publish time. Live, a headline exists only once it is received.",
    before: nb('time=("published_at", "min")'),
    after: ok('rows["received_at"] <= t'),
  },
  {
    name: "Reads the edited text too early",
    side: "notebook",
    why: "The history file holds the last edit of each story. Live, the edit counts only once it is received.",
    before: nb('text=("text", "last")'),
    after: ok('drop_duplicates("story", keep="last")'),
  },
  {
    name: "Scales with the whole sample",
    side: "notebook",
    why: "The notebook's mean and deviation include days that had not happened yet. Live, only the last 192 bars are known.",
    before: nb("raw.mean()"),
    after: ok("raw.rolling(192"),
  },
  {
    name: "Books the bar it has just seen",
    side: "notebook",
    why: "The notebook decides at the close, yet books the move before that close. A shift by one bar is missing.",
    before: nb("pct_change()"),
    after: ok("shift(-1)"),
  },
  {
    name: "Port splits words at the hyphen",
    side: "port",
    why: 'The model was trained on "de-listed". The port hands it "de" and "listed", which reads as good news.',
    before: rs(".split(|c: char|"),
    after: rs("let joins"),
  },
] as const;

export type Field = { key: keyof Settings; name: string; unit: string; step: string; min: number; max: number; whole?: boolean };
/** The same limits as `Settings::check` in the engine. */
export const FIELDS: Field[] = [
  { key: "threshold", name: "Entry threshold", unit: "z-score", step: "0.1", min: 0.1, max: 10 },
  { key: "cost_bps", name: "Cost per trade", unit: "basis points", step: "1", min: 0, max: 100 },
  { key: "delay", name: "Extra feed delay", unit: "minutes", step: "1", min: 0, max: 240, whole: true },
  { key: "margin", name: "Delay it must survive", unit: "minutes", step: "1", min: 0, max: 30, whole: true },
];

/** What is wrong with a typed setting, or null. */
export function problem(f: Field, text: string): string | null {
  const n = Number(text);
  const range = `from ${f.min} to ${f.max}`;
  if (text.trim() === "" || !Number.isFinite(n) || n < f.min || n > f.max) return `${f.name} needs a number ${range}`;
  return f.whole && !Number.isInteger(n) ? `${f.name} needs whole minutes ${range}` : null;
}

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const two = (n: number) => String(n).padStart(2, "0");

export const clock = (t: number) => {
  const d = new Date(t * 60_000);
  return `${two(d.getUTCHours())}:${two(d.getUTCMinutes())}`;
};
export const day = (t: number) => {
  const d = new Date(t * 60_000);
  return `${d.getUTCDate()} ${MONTHS[d.getUTCMonth()]}`;
};
export const stamp = (t: number) => `${day(t)} ${clock(t)}`;

export function money(v: number): string {
  const r = Math.round(v);
  return `${r < 0 ? "−" : ""}$${Math.abs(r).toLocaleString("en-US")}`;
}
export const signed = (v: number) => (Math.round(v) > 0 ? "+" : "") + money(v);
export const count = (n: number) => n.toLocaleString("en-US");
export const plural = (n: number, one: string, many = `${one}s`) => `${count(n)} ${n === 1 ? one : many}`;
export const position = (p: number) => (p > 0 ? "Long" : p < 0 ? "Short" : "Flat");

export function span(minutes: number): string {
  const d = Math.floor(minutes / 1440);
  const h = Math.floor((minutes % 1440) / 60);
  const m = minutes % 60;
  return [d && plural(d, "day"), h && `${h} h`, (m || minutes === 0) && `${m} min`].filter(Boolean).join(" ");
}

export type Decision = { tone: "stop" | "hold" | "go"; title: string; text: string };

export function verdict(r: Report, s: Settings): Decision {
  switch (r.verdict) {
    case "differs": {
      const open = r.causes.filter((c) => c.open).length;
      const what = r.differ
        ? `The notebook and the live port decide differently on ${plural(r.differ, "bar")} of ${count(r.bars)}.`
        : `Both decide the same, yet the notebook counts ${money(Math.abs(r.notebook - r.port))} ${r.notebook > r.port ? "more" : "less"}.`;
      return { tone: "stop", title: "Do not release", text: `${what} ${plural(open, "cause")} ${open === 1 ? "is" : "are"} still open.` };
    }
    case "loses_state_on_restart":
      return {
        tone: "stop",
        title: "Do not release",
        text: `Both sides agree on every bar. But the port forgets what it knew when it stops: it recovers from ${r.restarts_ok} of ${r.restarts} trial restarts.`,
      };
    case "does_not_pay":
      return {
        tone: "stop",
        title: "Stop here",
        text: `The port is right, and the signal is not worth running: ${signed(r.honest)} after costs over ${plural(r.days, "day")}. Send it back to research.`,
      };
    case "too_fragile":
      return {
        tone: "hold",
        title: "Hold",
        text: `The port is right, but the signal must survive ${s.margin} min more feed delay and pays only up to ${r.delay_limit ?? 0} min. Get a faster feed first, or accept less margin.`,
      };
    case "shadow_run": {
      const clear = r.day_mean > 2 * r.day_error;
      return {
        tone: "go",
        title: "Release to a shadow run, without money",
        text: `The port is right and restarts cleanly. It earned ${signed(r.day_mean)} a day, give or take ${money(r.day_error)} (one standard error, ${plural(r.days, "day")}). ${
          clear ? "That is above zero, on one short sample." : "That is too little to tell from luck."
        }`,
      };
    }
  }
}

/** What to watch once it runs: the first delay at which the signal stops earning its costs. */
export function alarm(r: Report): string {
  if (r.delay_limit === null) return "No delay limit: the signal does not pay even today.";
  const tested = r.delays[r.delays.length - 1][0];
  if (r.delay_limit === tested) return `It still pays ${tested} min later than today, the longest delay tried.`;
  return `Page someone when headlines run more than ${r.delay_limit} min later than today. At ${r.delay_limit + 1} min the replay loses money.`;
}

/** A number with a real minus sign. */
export const decimal = (v: number, digits = 2) => v.toFixed(digits).replace(/^-(?=0\.?0*$)/, "").replace("-", "−");
const weight = (v: number) => (v > 0 ? "+" : "") + decimal(v);

/** The words that carry a score, and the rest in one figure, so that the line sums to the score. */
export function wordLine(s: Seen): string[] {
  const big = s.words.filter((w) => Math.abs(w.weight) >= 0.2);
  const rest = s.score - big.reduce((sum, w) => sum + w.weight, 0);
  const line = big.map((w) => `${w.text} ${weight(w.weight)}`);
  return Math.abs(rest) >= 0.005 ? [...line, `${big.length ? "other words" : "all words"} ${weight(rest)}`] : line;
}

/** Why a story on one side should not have been there. */
export function early(s: Seen, at: number): string | null {
  if (s.received <= at) return null;
  return `${s.revision > 0 ? "This edit arrived" : "Arrived"} ${span(s.received - at)} after the decision`;
}

export function caseLine(c: Case, cause: number): string {
  const { notebook: n, port: p } = c;
  if (n.position !== p.position)
    return `The notebook goes ${position(n.position).toLowerCase()}, the live port ${p.position ? "goes " : "stays "}${position(p.position).toLowerCase()}.`;
  if (cause === 3)
    return `Both go ${position(n.position).toLowerCase()}. The notebook earns the bar that is already over, the port the one that follows.`;
  return `Both decide ${position(n.position).toLowerCase()} here.`;
}

export function drillLines(d: Drill, symbols: string[], snapshots: boolean): string[] {
  const out: string[] = [];
  if (snapshots) {
    if (d.refused) out.push(`The last snapshot was refused: ${d.refused}.`);
    out.push(
      d.snapshot_at === null
        ? `There was no ${d.refused ? "older " : ""}snapshot, so it replayed the log from the start: ${plural(d.replayed, "event")}.`
        : `It loaded the ${d.refused ? "one before" : "snapshot"} of ${stamp(d.snapshot_at)} (${(d.snapshot_bytes / 1024).toFixed(1)} KB) and replayed ${plural(d.replayed, "event")}, of which ${count(d.ignored)} were already known and ignored.`,
    );
  } else {
    out.push("It started with an empty memory and believed it held nothing.");
  }
  if (d.missed) out.push(`${plural(d.missed, "bar")} passed without an order while it was down.`);
  out.push(
    d.wrong
      ? `Afterwards ${plural(d.wrong, "decision")} of ${count(d.after)} came out wrong. ${d.right_from === null ? "It was not right again by the end." : `It took until ${stamp(d.right_from)} to be right for good.`}`
      : `Afterwards all ${count(d.after)} decisions are the same as without the stop.`,
  );
  for (const [i, p] of d.unknown)
    out.push(
      `${symbols[i]}: ${Math.abs(p) > 1 ? `${Math.abs(p)} positions` : "one position"} ${p > 0 ? "long" : "short"} stays open at the venue, and the engine does not know.`,
    );
  return out;
}
