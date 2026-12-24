import { languagesOf, planLanguage, type Input } from "./plan";
import { decide } from "./rules";
import { READS, SETTINGS, STREAMS } from "./sample";
import type { Decision, Read, Settings, Stream, Template } from "./types";

export interface State extends Input { own: boolean }

const KEY = "letter-desk-1";
export const DEFAULT_HOURS = 10;
export const LIMITS = { hours: [0, 10_000], action: [0.1, 20], information: [0.1, 20], stop: [1, 50] } as const;

export const start = (): State => structuredClone({ streams: STREAMS, reads: READS, incidents: [], templates: {}, settings: SETTINGS, own: false });

export function ownState(streams: Stream[], reads: Read[], old: Settings): State {
  const hours = Object.fromEntries(languagesOf(streams).map((l) => [l, old.hours[l] ?? DEFAULT_HOURS]));
  return { streams, reads, incidents: [], templates: {}, settings: { ...old, hours }, own: true };
}

export const decisionsOf = (s: State): Decision[] => s.streams.map((x) => decide(x, s.reads, s.settings, s.incidents));

const change = (s: State, id: string, part: Partial<Stream>): Stream[] => s.streams.map((x) => (x.id === id ? { ...x, ...part } : x));
const find = (s: State, id: string) => s.streams.find((x) => x.id === id)!;

export function logReads(s: State, id: string, r: Pick<Read, "letters" | "serious" | "qualified" | "note">, date: string): State {
  return { ...s, reads: [...s.reads, { stream: id, date, version: find(s, id).version, reviewer: "Added here", ...r }] };
}

export function reportError(s: State, id: string, what: string, date: string): State {
  if (s.incidents.some((i) => i.stream === id)) return s;
  const { version, unread } = find(s, id);
  const reads = [...s.reads, { stream: id, date, version, reviewer: "Reported by a resident", qualified: true, letters: 1, serious: 1, note: what }];
  return { ...s, reads, incidents: [...s.incidents, { stream: id, what, version, toReread: Math.max(0, unread - 1), found: unread > 1 ? null : 0 }] };
}

export function finishReread(s: State, id: string, found: number, date: string): State {
  const open = s.incidents.find((i) => i.stream === id && i.found === null);
  if (!open) return s;
  const note = "Letters already sent, read again";
  return {
    ...logReads(s, id, { letters: open.toReread, serious: found, qualified: true, note }, date),
    streams: change(s, id, { unread: 0 }),
    incidents: s.incidents.map((i) => (i === open ? { ...i, found } : i)),
  };
}

/** A new version starts with an empty log, so its name must be one this letter has not used. */
export function changeVersion(s: State, id: string, name: string): State | string {
  const version = name.replace(/\s+/g, " ").trim();
  if (!version || version.length > 60) return "Give the new version a name of 1 to 60 characters.";
  const used = [find(s, id).version, ...s.reads.filter((r) => r.stream === id).map((r) => r.version)].map((v) => v.toLowerCase());
  if (used.includes(version.toLowerCase())) return "This name was in use before. A changed model or prompt needs a new name.";
  return { ...s, streams: change(s, id, { version, unread: 0 }) };
}

export function recordFix(s: State, id: string, name: string): State | string {
  const open = s.incidents.find((i) => i.stream === id);
  if (!open) return s;
  if (open.found === null) return "First re-read the letters that were already sent.";
  const next = changeVersion(s, id, name);
  return typeof next === "string" ? next : { ...next, incidents: next.incidents.filter((i) => i !== open) };
}

export function setTemplate(s: State, id: string, to: Template | null): State {
  const templates = { ...s.templates };
  if (to) templates[id] = to; else delete templates[id];
  return { ...s, templates };
}

export function recordText(s: State, partner: string): string {
  const mine = decisionsOf(s).filter((d) => d.stream.partner === partner);
  const waits = new Map(languagesOf(s.streams).flatMap((l) => planLanguage(l, s).jobs).map((j) => [`${j.stream.id}${j.kind}`, j.waiting]));
  const line = (d: Decision) => {
    const { stream: x, evidence: e } = d;
    const template = s.templates[x.id];
    const what = { stopped: "AI drafts are off. A translator writes each letter.", hand: "AI drafts are off. A translator writes each letter.",
      read: "A qualified person reads each AI draft before it is sent.", spot: `Goes out without a person reading each one. A qualified person reads ${d.sample} a week, picked at random.` }[d.verdict];
    const waiting = ["spot", "read", "hand", "template"].reduce((n, k) => n + (waits.get(x.id + k) ?? 0), 0);
    return [`- ${x.letter}, ${x.language} (${x.volume.toLocaleString("en-US")} a week)`, `  ${what}`,
      ...(template ? [`  ${x.fixed}% have no free text and use one text that a translator wrote${template === "planned" ? ", once it is ready" : ""}.`] : []),
      `  Why: ${d.reason.replace("your limit", "our limit").replace("your stop line", "our stop line")}`,
      ...(d.verdict === "read" && x.stakes === "rights" && e.counted
        ? [`  Readers found ${e.serious} serious error${e.serious === 1 ? "" : "s"} in ${e.counted.toLocaleString("en-US")} drafts of this version.`] : []),
      ...(waiting ? [`  Not enough reviewer hours this week: ${waiting.toLocaleString("en-US")} letters wait. Until then they can go out in English with your interpreter line.`] : [])].join("\n");
  };
  return [`How letters from ${partner} are translated`, "",
    "A serious error is one that could cost a resident money, a benefit, a right or a deadline.", "",
    ...mine.map(line), "",
    "When a serious error reaches a resident, AI drafts for that letter stop. The letters already sent are read again, and the log starts at zero for the corrected version.",
    "“At most”, “at least” and “up to” hold with 95% confidence for one look at the log.",
    "A fact check is at hand for single letters. It compares dates, times, amounts, phone and case numbers written in digits. It does not judge meaning."].join("\n");
}

export function save(box: Pick<Storage, "setItem">, s: State): boolean {
  try {
    box.setItem(KEY, JSON.stringify(s));
    return true;
  } catch {
    return false;
  }
}

export function load(box: Pick<Storage, "getItem">): State {
  try {
    const s = JSON.parse(box.getItem(KEY) ?? "null") as State;
    if (!s.streams.length || !Array.isArray(s.incidents) || !s.templates) return start();
    // Runs every rule once, so a stored state that would break a page is dropped here.
    decisionsOf(s).forEach((d) => { if (!Number.isFinite(d.stream.volume + d.evidence.counted + s.settings.hours[d.stream.language])) throw new Error("not a stored state"); });
    s.streams.forEach((x) => recordText(s, x.partner));
    return s;
  } catch {
    return start();
  }
}
