import type { Choices, Design, Module, Report, State, Verdict, Work } from "./api";

export const VERDICT: Record<Verdict, { mark: string; text: string; tone: string }> = {
  next: { mark: "✓", text: "Cut next", tone: "good" },
  can: { mark: "✓", text: "Can be cut", tone: "good" },
  unsafe: { mark: "✕", text: "Not safe", tone: "bad" },
  no_room: { mark: "✕", text: "No room", tone: "bad" },
  gap: { mark: "?", text: "Not proven", tone: "warn" },
  leave: { mark: "–", text: "Leave in", tone: "quiet" },
};
export const DESIGN: Record<Design, string> = {
  call: "Plain call", retry: "Plain call, retried", outbox: "Outbox and key", reserve: "Reserve, then outbox",
};
export const FAILURE: Record<string, string> = {
  none: "Nothing fails", caller_stops: "Caller stops halfway", other_down: "Other side is down",
  reply_lost: "Reply is lost after the other side saved", stops_after_reply: "Sender stops after the reply",
  row_changes: "Row changes between read and write",
};
export const STATE: Record<State, { text: string; ok: boolean }> = {
  whole: { text: "All saved once", ok: true }, nothing: { text: "Nothing saved, error shown", ok: true },
  half: { text: "Half saved", ok: false }, twice: { text: "Saved twice", ok: false },
  stale: { text: "Decided on old data", ok: false }, stuck: { text: "Row stays locked", ok: false },
};

export const num = (x: number) => String(Math.round(x * 100) / 100);

export const gain = (m: Module) => `${m.at_least ? "≤ " : ""}${m.first_year > 0 ? "+" : ""}${num(m.first_year)}`;

/** What the reader changed, so that an answer built on it is not taken for the sample's own. */
export function changes(c: Choices): string[] {
  return [
    ...Object.entries(c.owners).map(([table, module]) => `${table} belongs to ${module}`),
    ...Object.entries(c.designs).map(([entry, d]) => `${entry} uses “${DESIGN[d]}”`),
    ...Object.entries(c.fixed).map(([item, fixed]) => `the date of ${item} ${fixed ? "is fixed" : "can move"}`),
    ...(c.engineers === null ? [] : [`${num(c.engineers)} engineers`]),
  ];
}

export function headline(r: Report): string {
  if (r.next) return `Cut ${r.next} next.`;
  return "Cut nothing yet.";
}

/** The module people ask about first: the one that lost the most time and is still not the advice. */
export function loudest(r: Report): Module | null {
  const others = r.modules.filter((m) => m.name !== r.next && m.lost_days > 0);
  return others.sort((a, b) => b.lost_days - a.lost_days)[0] ?? null;
}

export const weeks = (x: number) => `${num(x)} ${x === 1 ? "week" : "weeks"}`;

export function sharedText(w: Work): string {
  if (w.remote.length) return `writes ${[...w.local, ...w.remote].join(", ")} in one transaction`;
  const locked = w.tables.filter((t) => !w.local.includes(t));
  return `locks a row in ${locked.join(", ")} while it writes ${w.local.join(", ")}`;
}

export function workText(w: Work, module: string): string {
  const side = w.caller_moves ? "the rest" : module;
  if (w.kind === "command") return `${w.entry} writes ${w.remote.join(", ")}, which will belong to ${side}. It needs one command endpoint.`;
  if (w.kind === "join") return `${w.entry} joins ${w.tables.join(" and ")} in one query. The join has to be replaced.`;
  if (w.kind === "batch") return `${w.entry} reads ${w.tables[0]} ${w.per_request} times in one request. ${w.per_request} calls over the network are too many, so it needs a batch endpoint.`;
  return `${w.entry} reads ${w.tables[0]}. It needs a read endpoint on ${side}.`;
}

export function weekEnd(startsOn: string, week: number | null): string {
  if (week === null) return "never";
  const d = new Date(`${startsOn}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + 7 * week - 3);
  return d.toLocaleDateString("en-GB", { day: "numeric", month: "short", timeZone: "UTC" });
}
