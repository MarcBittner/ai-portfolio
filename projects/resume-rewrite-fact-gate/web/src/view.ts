import type { Finding, Row, State } from "./types";

export const START: State = {
  run: "v8", guard: false, live_run: "v7", live_guard: false, labels: {}, watch: [],
  max_cents: 2.5, max_seconds: 10, min_caught: 0.9, own: null,
};

export type Piece = { text: string; finding?: Finding };

/** Cuts a line into plain and marked pieces. Python counts code points, so this does too. */
export function pieces(text: string, findings: Finding[]): Piece[] {
  const chars = [...text];
  const out: Piece[] = [];
  let at = 0;
  for (const f of [...findings].sort((a, b) => a.start - b.start)) {
    if (f.start < at) continue;
    if (f.start > at) out.push({ text: chars.slice(at, f.start).join("") });
    out.push({ text: chars.slice(f.start, f.end).join(""), finding: f });
    at = f.end;
  }
  if (at < chars.length) out.push({ text: chars.slice(at).join("") });
  return out;
}

/** The doubtful words next to each other, offered as the phrase to teach the checker. */
export function suggestPhrase(row: Pick<Row, "text" | "findings">): string {
  const chars = [...row.text];
  let best = "";
  let run: Finding[] = [];
  for (const f of row.findings.filter((x) => x.level === "read")) {
    const last = run[run.length - 1];
    run = last && chars.slice(last.end, f.start).join("").trim() === "" ? [...run, f] : [f];
    const phrase = chars.slice(run[0].start, f.end).join("");
    if (phrase.length > best.length) best = phrase;
  }
  return best;
}

export type Filter = "invented" | "unread" | "all";

export function shown(rows: Row[], filter: Filter): Row[] {
  if (filter === "all") return rows;
  if (filter === "unread") return rows.filter((r) => r.state === "unread" || (r.findings.length > 0 && !r.flagged));
  return rows.filter((r) => r.state === "invented" || r.flagged);
}

export const pct = (x: number) => `${Math.floor(x * 100 + 0.5 + 1e-9)}%`;

/** A saved session is only used when it still has the right shape. */
export function restore(saved: string | null): State {
  try {
    const s = JSON.parse(saved ?? "");
    const ok = s && typeof s === "object" && Object.entries(START).every(([k, v]) =>
      k === "own" ? s.own === null || Array.isArray(s.own) : typeof s[k] === typeof v && Array.isArray(s[k]) === Array.isArray(v));
    return ok ? (Object.fromEntries(Object.keys(START).map((k) => [k, s[k]])) as State) : START;
  } catch {
    return START;
  }
}
