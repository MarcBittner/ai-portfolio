import { isDate, show } from "./dates";
import { PROGRAMS, type ProgramId } from "./programs";
import { type Accepted, type Conclusion, type FileId, type Paper, type Review, hash, review } from "./review";
import { type Runway, runway } from "./runway";
import { PAPERS, PLANNED_FIX, REVISIONS, TODAY, YEAR_END, starter } from "./sample";
import { DEFAULT_SETTINGS, FREQUENCIES, type Settings } from "./sampling";

export interface Entry {
  paper: Paper; own?: boolean; returned: boolean; revised: boolean; accepts: Accepted[]; fixOn: string;
  signed: { conclusion: Conclusion; fingerprint: string; on: string } | null;
  log: { on: string; text: string }[];
}
export interface Desk { v: 1; today: string; yearEnd: string; settings: Settings; papers: Entry[] }
export type Stage = "submitted" | "returned" | "signed" | "lapsed";
export type Details = Pick<Paper, "risk" | "periodStart" | "periodEnd" | "extractedOn" | "limitDays" | "conclusion">;
export type Action =
  | { type: "return" | "revise" | "sign" | "remove"; id: string }
  | { type: "accept"; id: string; code: string; reason: string }
  | { type: "files"; id: string; files: Partial<Record<FileId, string>> }
  | { type: "details"; id: string; details: Partial<Details> }
  | { type: "fix"; id: string; on: string }
  | { type: "own"; program: ProgramId }
  | { type: "settings"; settings: Settings }
  | { type: "dates"; today?: string; yearEnd?: string };

const entry = (paper: Paper): Entry => ({ paper, returned: false, revised: false, accepts: [], fixOn: PLANNED_FIX, signed: null, log: [] });
export const fresh = (): Desk => ({ v: 1, today: TODAY, yearEnd: YEAR_END, settings: DEFAULT_SETTINGS, papers: PAPERS.map(entry) });

const fingerprint = (d: Desk, e: Entry) => hash(JSON.stringify([e.paper, e.accepts, d.settings]));
export const resultOf = (d: Desk, e: Entry): Review => review(e.paper, d.settings, e.accepts);
export const hasRevision = (e: Entry) => !e.own && !e.revised && e.paper.id in REVISIONS;

export function stageOf(d: Desk, e: Entry): Stage {
  if (e.signed) return e.signed.fingerprint === fingerprint(d, e) ? "signed" : "lapsed";
  return e.returned ? "returned" : "submitted";
}

export function runwayOf(d: Desk, e: Entry, r: Review): Runway | null {
  if (r.outcome !== "not-effective") return null;
  const p = e.paper;
  return runway({ program: p.program, count: r.population, periodStart: p.periodStart, periodEnd: p.periodEnd, yearEnd: d.yearEnd, today: d.today,
    fixOn: e.fixOn, risk: p.risk, limitDays: p.limitDays, lastException: r.lastException, settings: d.settings });
}

/** Every rule is checked here, not in the buttons. A refused action throws and leaves the desk as it was. */
export function act(d: Desk, a: Action): Desk {
  if (a.type === "settings") return { ...d, settings: a.settings };
  if (a.type === "dates") {
    const today = a.today ?? d.today, yearEnd = a.yearEnd ?? d.yearEnd;
    if (!isDate(today) || !isDate(yearEnd)) throw new Error("That is not a date.");
    if (yearEnd < today) throw new Error("Year end must be on or after the review date.");
    return { ...d, today, yearEnd };
  }
  if (a.type === "own") {
    const last = Math.max(0, ...d.papers.filter((p) => p.own).map((p) => +p.paper.id.slice(4)));
    return { ...d, papers: [...d.papers, { ...entry(starter(a.program, `own-${last + 1}`)), own: true }] };
  }
  const e = d.papers.find((p) => p.paper.id === a.id);
  if (!e) throw new Error("That test is no longer on the desk.");
  if (a.type === "remove") {
    if (!e.own) throw new Error("Sample tests stay on the desk.");
    return { ...d, papers: d.papers.filter((p) => p !== e) };
  }
  const put = (next: Partial<Entry>, text?: string): Desk => ({ ...d, papers: d.papers.map((p) =>
    p === e ? { ...e, ...next, log: text ? [...e.log, { on: d.today, text }] : e.log } : p) });
  const r = resultOf(d, e), stage = stageOf(d, e);
  const open = r.points.filter((p) => p.level === "blocks" && !p.accepted);

  switch (a.type) {
    case "sign": {
      if (stage === "returned") throw new Error("This test is with the preparer. Wait for the corrected files.");
      if (!r.canSign) throw new Error(r.errors.length ? "The files cannot be read yet." : `${open.length} point${open.length === 1 ? " is" : "s are"} still open.`);
      const { conclusion } = e.paper;
      return put({ signed: { conclusion, fingerprint: fingerprint(d, e), on: d.today } }, `Signed as ${conclusion === "effective" ? "effective" : "not effective"}`);
    }
    case "return":
      if (r.canSign) throw new Error("There is nothing to send back.");
      return put({ returned: true, signed: null }, `Returned with ${open.length || r.errors.length} point${(open.length || r.errors.length) === 1 ? "" : "s"}`);
    case "revise": {
      if (stage !== "returned" || !hasRevision(e)) throw new Error("Return the test to the preparer first.");
      return put({ paper: { ...e.paper, ...REVISIONS[a.id] }, returned: false, revised: true, accepts: [] }, "Corrected files received and tested again");
    }
    case "accept": {
      const p = open.find((x) => x.code === a.code);
      if (!p?.canAccept) throw new Error("The evidence contradicts this point, so a reason cannot settle it.");
      const reason = a.reason.trim();
      if (reason.length < 15) throw new Error("Write a reason another reviewer could follow, at least 15 characters.");
      return put({ accepts: [...e.accepts.filter((x) => x.code !== p.code), { code: p.code, key: p.key, reason: reason.slice(0, 300) }] }, `Accepted "${p.title}": ${reason.slice(0, 300)}`);
    }
    case "files": return put({ paper: { ...e.paper, files: { ...e.paper.files, ...a.files } }, returned: false });
    case "details": return put({ paper: { ...e.paper, ...a.details }, returned: false });
    case "fix":
      if (!isDate(a.on)) throw new Error("That is not a date.");
      return put({ fixOn: a.on });
  }
}

/** Interim testing stops before year end. An effective control still needs its last months covered. */
export const rollForward = (d: Desk, e: Entry) => e.paper.periodEnd < d.yearEnd
  ? `Tested up to ${show(e.paper.periodEnd)}. The time to ${show(d.yearEnd)} still needs a roll-forward.` : "";

/** A visitor's own files stay out of the saved copy. */
export const serialise = (d: Desk) => JSON.stringify({ ...d, papers: d.papers.filter((p) => !p.own) });

function sound(d: Desk): boolean {
  const str = (...v: unknown[]) => v.every((x) => typeof x === "string");
  const s = d.settings;
  return d.v === 1 && isDate(d.today) && isDate(d.yearEnd)
    && FREQUENCIES.every((f) => s.sizes[f.id].length === 2 && s.sizes[f.id].every((x) => Number.isInteger(x) && x >= 1))
    && s.tolerable > 0 && s.tolerable < 1 && s.confidence > 0 && s.confidence < 1 && s.minDays >= 1
    && d.papers.length === PAPERS.length && d.papers.every((e, i) => e.paper.id === PAPERS[i].id && e.paper.program in PROGRAMS && isDate(e.fixOn)
      && str(e.paper.files.population, e.paper.files.source, e.paper.files.sheet, e.paper.files.evidence, e.paper.periodStart, e.paper.periodEnd, e.paper.extractedOn)
      && Array.isArray(e.accepts) && Array.isArray(e.log) && (e.signed === null || str(e.signed.fingerprint, e.signed.conclusion)));
}
export function restore(raw: string | null): Desk {
  try {
    const d = JSON.parse(raw ?? "") as Desk;
    if (sound(d)) return d;
  } catch { /* a damaged copy is the same as no copy */ }
  return fresh();
}

const verdictWord = { effective: "effective", "not-effective": "NOT effective", expand: "undecided", unproven: "not proven", unreadable: "files unreadable" };

export function reviewNotes(d: Desk, e: Entry): string {
  const r = resultOf(d, e), p = e.paper;
  const out = [`REVIEW NOTES  ${p.ref} ${p.title} (${p.system})`, `To: ${p.preparer}    Reviewed: ${show(d.today)}`, "", `${r.headline}. ${r.reason}`.replace("..", "."), ""];
  r.errors.forEach((x) => out.push(`- ${x}`));
  const open = r.points.filter((x) => x.level === "blocks" && !x.accepted);
  open.forEach((x, i) => out.push(`${i + 1}. ${x.title}`, `   Do: ${x.ask}`, ...x.items.map((t) => `   - ${t}`), ""));
  const skip = r.points.filter((x) => x.level === "skip");
  if (skip.length) out.push("Do not spend time on these, the conclusion no longer depends on them:", ...skip.map((x) => `- ${x.title}`), "");
  const note = r.points.filter((x) => x.level === "note");
  if (note.length) out.push("Please also explain:", ...note.map((x) => `- ${x.title}`), "");
  return out.join("\n");
}

export function runwayText(d: Desk, e: Entry, w: Runway): string {
  const many = PROGRAMS[e.paper.program].noun[1];
  const need = `A retest needs ${w.needed} ${many} after the fix.`;
  const found = e.fixOn > d.yearEnd ? "The planned fix lands after year end." : `Between ${show(e.fixOn)} and ${show(d.yearEnd)} ${w.available ? `about ${w.available}` : "none"} will happen.`;
  switch (w.state) {
    case "contradicted": return `The control failed again after ${show(e.fixOn)}, so that cannot be the day it was fixed.`;
    case "in-time": return `${need} ${found} The fix can still be proven this year.`;
    case "too-late": return `${need} ${found} Bring the fix forward to ${show(w.latest)}, or tell the client now that this will be reported as a deficiency at year end.`;
    case "closed": return `${need} ${found} The last possible day was ${show(w.latest)}. Tell the client now that this will be reported as a deficiency, and look for a compensating control that ran all year.`;
  }
}

export function statusNote(d: Desk): string {
  const sample = d.papers.filter((e) => !e.own);
  const rows = sample.map((e) => ({ e, r: resultOf(d, e), stage: stageOf(d, e) }));
  const signed = rows.filter((x) => x.stage === "signed");
  const out = [`STATUS  ${show(d.today)}`, `${signed.length} of ${rows.length} control tests signed. Year end is ${show(d.yearEnd)}.`, ""];
  const failed = rows.filter((x) => x.r.outcome === "not-effective").map((x) => ({ ...x, w: runwayOf(d, x.e, x.r)! })).sort((a, b) => a.w.latest.localeCompare(b.w.latest));
  if (failed.length) out.push("Controls that failed, earliest deadline first");
  for (const { e, r, w, stage } of failed) out.push(`- ${e.paper.ref} ${e.paper.title}, ${e.paper.system}: ${r.exceptions} of ${r.tested} failed.${stage === "signed" ? "" : " Not signed yet."} ${runwayText(d, e, w)}`);
  const rest = rows.filter((x) => x.r.outcome !== "not-effective");
  if (rest.length) out.push("", "Other tests");
  for (const { e, r, stage } of rest) out.push(`- ${e.paper.ref} ${e.paper.title}, ${e.paper.system}: ${stage === "signed" ? "signed as " : ""}${verdictWord[r.outcome]}${stage === "signed" ? "" : stage === "returned" ? ", with the preparer" : ", waiting for review"}.${r.outcome === "effective" && rollForward(d, e) ? ` ${rollForward(d, e)}` : ""}`);
  return out.join("\n");
}
