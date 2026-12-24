import { decide } from "./rules";
import type { Decision, Incident, Read, Settings, Stream, Template } from "./types";

export interface Input { streams: Stream[]; reads: Read[]; incidents: Incident[]; templates: Record<string, Template>; settings: Settings }
export type JobKind = "reread" | "spot" | "template" | "read" | "hand";
export interface Job {
  kind: JobKind; stream: Stream;
  /** Letters somebody has to work on, and how many of them the hours reach. */
  letters: number; done: number;
  /** Letters that cannot go out this week because this work is not finished. */
  waiting: number;
  hours: number; given: number;
}
export interface LanguagePlan { language: string; hours: number; need: number; jobs: Job[]; waiting: number }
export interface Move { stream: Stream; saves: number; cost: number; waitingNow: number; waitingAfter: number }

const KINDS: JobKind[] = ["reread", "spot", "template", "read", "hand"];
const STAKES = ["rights", "action", "information"];

function jobsOf(d: Decision, input: Input): Omit<Job, "done" | "waiting" | "given">[] {
  const s = d.stream;
  const out: Omit<Job, "done" | "waiting" | "given">[] = [];
  const open = input.incidents.find((i) => i.stream === s.id);
  if (open && open.found === null && open.toReread) out.push({ kind: "reread", stream: s, letters: open.toReread, hours: (open.toReread * s.readMin) / 60 });
  const template = input.templates[s.id];
  const fixed = template ? Math.round((s.volume * s.fixed) / 100) : 0;
  if (template === "planned") out.push({ kind: "template", stream: s, letters: fixed, hours: s.templateHours });
  const rest = s.volume - fixed;
  if (!rest) return out;
  if (d.verdict === "spot") {
    const sample = Math.min(d.sample, rest);
    out.push({ kind: "spot", stream: s, letters: sample, hours: (sample * s.readMin) / 60 });
  } else {
    const kind = d.verdict === "read" ? "read" : "hand";
    out.push({ kind, stream: s, letters: rest, hours: (rest * (kind === "read" ? s.readMin : s.handMin)) / 60 });
  }
  return out;
}

export function planLanguage(language: string, input: Input): LanguagePlan {
  const hours = input.settings.hours[language] ?? 0;
  const jobs = input.streams.filter((s) => s.language === language)
    .flatMap((s) => jobsOf(decide(s, input.reads, input.settings, input.incidents), input));
  const rank = (j: (typeof jobs)[number]) => (j.kind === "hand" ? KINDS.indexOf("read") : KINDS.indexOf(j.kind)) * 10 + STAKES.indexOf(j.stream.stakes);
  jobs.sort((a, b) => rank(a) - rank(b) || a.hours - b.hours);
  let left = hours;
  const served = jobs.map((j): Job => {
    const fits = j.hours <= left + 1e-9;
    if (j.kind === "spot" || j.kind === "template") {
      if (fits) left -= j.hours;
      const held = j.kind === "template" ? j.letters
        : j.stream.volume - (input.templates[j.stream.id] ? Math.round((j.stream.volume * j.stream.fixed) / 100) : 0);
      return { ...j, done: fits ? j.letters : 0, waiting: fits ? 0 : held, given: fits ? j.hours : 0 };
    }
    const done = fits ? j.letters : Math.floor((left / j.hours) * j.letters + 1e-9);
    const given = (done / j.letters) * j.hours;
    left -= given;
    // Letters to re-read are out already, so they are late help, not letters that wait to go out.
    return { ...j, done, given, waiting: j.kind === "reread" ? 0 : j.letters - done };
  });
  return { language, hours, jobs: served, need: jobs.reduce((n, j) => n + j.hours, 0), waiting: served.reduce((n, j) => n + j.waiting, 0) };
}

/** The one letter whose fixed text is worth translating once. Judged on the weeks after, when that work is done. */
export function bestMove(language: string, input: Input): Move | null {
  const now = planLanguage(language, input);
  if (!now.waiting) return null;
  const rightsWaiting = (p: LanguagePlan) => p.jobs.reduce((n, j) => n + (j.stream.stakes === "rights" ? j.waiting : 0), 0);
  let best: Move | null = null;
  let bestScore: number[] = [];
  for (const stream of input.streams) {
    if (stream.language !== language || input.templates[stream.id] || !stream.fixed) continue;
    const later = planLanguage(language, { ...input, templates: { ...input.templates, [stream.id]: "ready" } });
    const move = { stream, cost: stream.templateHours, saves: now.need - later.need, waitingNow: now.waiting, waitingAfter: later.waiting };
    if (move.waitingAfter >= now.waiting) continue;
    const score = [rightsWaiting(later), move.waitingAfter, move.cost];
    const differs = score.findIndex((x, i) => x !== bestScore[i]);
    if (!best || (differs >= 0 && score[differs] < bestScore[differs])) [best, bestScore] = [move, score];
  }
  return best;
}

export const languagesOf = (streams: Stream[]): string[] => [...new Set(streams.map((s) => s.language))];
