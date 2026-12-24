import { type Row, type Table, parseTable } from "./csv";
import { isDate, monthName, show, spanDays, toDay } from "./dates";
import { PROGRAMS, type ProgramId } from "./programs";
import { type Frequency, type Risk, type Settings, annualised, expansionSize, frequencyLabel, frequencyOf, requiredSize } from "./sampling";

export { workdaysBetween } from "./dates";

export type FileId = "population" | "source" | "sheet" | "evidence";
export type Conclusion = "effective" | "ineffective";
export interface Paper {
  id: string; ref: string; title: string; system: string; program: ProgramId; preparer: string;
  risk: Risk; periodStart: string; periodEnd: string;
  /** Day the sampled list was pulled from the system. */
  extractedOn: string;
  limitDays: number; conclusion: Conclusion; files: Record<FileId, string>;
}

/** blocks: must be settled before sign-off. skip: real, but no longer worth the hours. note: worth asking. */
export type Level = "blocks" | "skip" | "note";
export interface Point { code: string; key: string; level: Level; title: string; ask: string; items: string[]; canAccept: boolean; accepted?: string }
export interface Accepted { code: string; key: string; reason: string }
export interface Item { id: string; on: string; staff: "pass" | "fail"; note: string; result: "pass" | "fail" | "none"; why: string; evidence?: Row; counted: boolean }
export type Outcome = "effective" | "not-effective" | "expand" | "unproven" | "unreadable";
export interface Review {
  outcome: Outcome; canSign: boolean; headline: string; reason: string; errors: string[]; points: Point[]; items: Item[];
  population: number; tested: number; exceptions: number; required: number; frequency: Frequency; perYear: number;
  expandTo: number | null; lastException: string | null;
}

export const LABELS: Record<FileId, string> = { population: "Sampled list", source: "Independent record", sheet: "Test sheet", evidence: "Evidence" };
const n = (k: number, [one, many]: [string, string]) => `${k} ${k === 1 ? one : many}`;

export function hash(s: string): string {
  let h = 5381;
  for (let i = 0; i < s.length; i++) h = ((h * 33) ^ s.charCodeAt(i)) >>> 0;
  return `${h.toString(36)}-${s.length}`;
}

function byKey(t: Table, key: string, date?: string) {
  const m = new Map<string, Row>(), repeated = new Set<string>(), twoDates = new Set<string>();
  for (const r of t.rows) { const first = m.get(r[key]);
    if (!first) { m.set(r[key], r); continue; }
    repeated.add(r[key]);
    if (date && first[date] !== r[date]) twoDates.add(r[key]);
  }
  return { m, repeated: [...repeated], twoDates: [...twoDates] };
}

export function review(p: Paper, s: Settings, accepts: Accepted[] = []): Review {
  const prog = PROGRAMS[p.program];
  const listCols = [{ name: prog.key }, { name: prog.date, date: true }];
  const list = parseTable(p.files.population, listCols, LABELS.population);
  const rec = parseTable(p.files.source, listCols, LABELS.source);
  const sheet = parseTable(p.files.sheet, [{ name: prog.key }, { name: "result" }], LABELS.sheet);
  const notes = parseTable(p.files.sheet, [{ name: prog.key }, { name: "note" }], LABELS.sheet);
  const ev = parseTable(p.files.evidence, prog.evidence, LABELS.evidence);

  const errors = [...list.errors, ...rec.errors, ...sheet.errors, ...ev.errors];
  for (const [t, label] of [[list, LABELS.population], [rec, LABELS.source]] as const) {
    const undated = t.rows.find((r) => !r[prog.date]);
    if (undated) errors.push(`${label}: ${undated[prog.key]} has no ${prog.date}.`);
  }
  if (!isDate(p.periodStart) || !isDate(p.periodEnd) || p.periodStart > p.periodEnd) errors.push("Test period: the start must be a date on or before the end.");
  if (!isDate(p.extractedOn)) errors.push("Test details: the day the list was pulled is missing.");
  if (!Number.isInteger(p.limitDays) || p.limitDays < 0) errors.push("Test details: the allowed days must be a whole number.");
  const badResult = sheet.rows.find((r) => !/^(pass|fail)$/i.test(r.result));
  if (badResult) errors.push(`${LABELS.sheet}: result "${badResult.result}" for ${badResult[prog.key]} must be pass or fail.`);
  if (!sheet.errors.length && !sheet.rows.length) errors.push(`${LABELS.sheet}: no items were tested.`);
  const evidence = byKey(ev, prog.key);
  if (evidence.repeated.length) errors.push(`${LABELS.evidence}: more than one row for ${evidence.repeated.slice(0, 3).join(", ")}.`);
  if (!list.errors.length && !rec.errors.length && !list.rows.length && !rec.rows.length) errors.push(`${LABELS.population}: no ${prog.noun[1]} in it.`);

  const empty: Review = { outcome: "unreadable", canSign: false, headline: "Cannot be judged yet", reason: "Fix the problems below. No verdict is given on files that cannot be read in full.",
    errors, points: [], items: [], population: 0, tested: 0, exceptions: 0, required: 0, frequency: "annual", perYear: 0, expandTo: null, lastException: null };
  if (errors.length) return empty;

  const recName = prog.record.startsWith("HR") ? prog.record : prog.record.toLowerCase();
  const inPeriod = (d: string) => d >= p.periodStart && d <= p.periodEnd;
  const L = byKey(list, prog.key, prog.date), R = byKey(rec, prog.key, prog.date);
  const dateOf = (id: string) => (R.m.get(id) ?? L.m.get(id))?.[prog.date] ?? "";
  const within = (m: Map<string, Row>) => [...m.keys()].filter((id) => inPeriod(dateOf(id)));
  const listed = within(L.m), recorded = within(R.m);
  const all = recorded.length ? recorded : listed;
  const N = all.length;
  if (!N) return { ...empty, errors: [`No ${prog.noun[1]} fall inside the test period.`] };
  const perYear = Math.max(1, annualised(N, spanDays(p.periodStart, p.periodEnd)));
  const frequency = frequencyOf(perYear);
  const required = Math.min(N, requiredSize(frequency, p.risk, s));

  const seen = new Set<string>(), repeated = new Set<string>();
  const items: Item[] = [];
  let severe = false;
  sheet.rows.forEach((row, i) => {
    const id = row[prog.key];
    if (seen.has(id)) { repeated.add(id); return; }
    seen.add(id);
    const on = dateOf(id), e = evidence.m.get(id), counted = !!on && inPeriod(on);
    const fails = e && on ? prog.test(e, on, p.limitDays) : [];
    if (counted && fails.some((f) => f.severe)) severe = true;
    items.push({ id, on, counted, evidence: e, staff: row.result.toLowerCase() as "pass" | "fail", note: notes.rows[i]?.note ?? "",
      result: !e || !on ? "none" : fails.length ? "fail" : "pass",
      why: !on ? "Not in the list or the independent record" : !e ? "No evidence on file" : fails.map((f) => f.text).join(". ") || "Meets the rule" });
  });
  const tested = items.filter((i) => i.counted && i.result !== "none");
  const bad = tested.filter((i) => i.result === "fail");
  const x = bad.length;

  const points: Point[] = [];
  const add = (code: string, title: string, ask: string, its: string[] = [], canAccept = true, level: Level = "blocks") => {
    const key = hash(title + its.join("|"));
    const reason = canAccept ? accepts.find((a) => a.code === code && a.key === key)?.reason : undefined;
    points.push({ code, key, level, title, ask, items: its, canAccept, accepted: reason });
  };
  const dated = (id: string) => `${id} (${show(dateOf(id))})`;

  if (!recorded.length) add("no-proof", "Nothing proves the sampled list is complete", `Get the ${recName} for the whole period and compare it with the list.`);
  else {
    const missing = recorded.filter((id) => !L.m.has(id));
    if (missing.length) add("list-incomplete", `${n(missing.length, prog.noun)} in the ${recName} ${missing.length === 1 ? "is" : "are"} missing from the sampled list`,
      "Pick the sample again from the complete list, and test the missing items as well. They could never have been selected.", missing.map(dated));
    const extra = listed.filter((id) => !R.m.has(id));
    if (extra.length) add("list-extra", `${n(extra.length, prog.noun)} in the sampled list cannot be found in the ${recName}`, "Explain where these came from, or take them out.", extra.map(dated));
    const moved = listed.filter((id) => R.m.has(id) && L.m.get(id)![prog.date] !== dateOf(id));
    if (moved.length) add("dates-differ", `${moved.length} date${moved.length === 1 ? "" : "s"} differ between the list and the ${recName}`,
      "The independent record's date was used for testing. Find out why they differ.", moved.map((id) => `${id}: ${show(L.m.get(id)![prog.date])} in the list, ${show(dateOf(id))} in the record`), true, "note");
  }
  const twoDates = [...new Set([...L.twoDates, ...R.twoDates])];
  if (twoDates.length) add("two-dates", `${twoDates.length} id${twoDates.length === 1 ? " appears" : "s appear"} more than once with different dates`,
    "Only the first date was tested. Give each event its own id, or explain the repeat.", twoDates);
  if (p.extractedOn < p.periodEnd) add("pulled-early", `The list was pulled on ${show(p.extractedOn)}, before the period ended on ${show(p.periodEnd)}`, "Pull it again after the period end and test items from the uncovered days.");

  const untraced = items.filter((i) => !i.on);
  if (untraced.length) add("untraced", `${untraced.length} tested item${untraced.length === 1 ? " is" : "s are"} in neither the list nor the record`, "Replace with items picked from the list.", untraced.map((i) => i.id));
  const outside = items.filter((i) => i.on && !i.counted);
  if (outside.length) add("outside", `${outside.length} tested item${outside.length === 1 ? " falls" : "s fall"} outside the test period and ${outside.length === 1 ? "does" : "do"} not count`, "Replace with items from the period.", outside.map((i) => dated(i.id)));
  if (repeated.size) add("repeated", `${repeated.size} item${repeated.size === 1 ? " is" : "s are"} on the test sheet more than once`, "Count each item once and pick a replacement.", [...repeated]);
  const noEv = items.filter((i) => i.on && i.result === "none");
  if (noEv.length) add("no-evidence", `${noEv.length} tested item${noEv.length === 1 ? " has" : "s have"} no evidence on file`, "Attach the evidence. A result without evidence is not a result.", noEv.map((i) => i.id), false);
  const covered = tested.length + noEv.filter((i) => i.counted).length;
  if (covered < required) add("sample-small", `${covered} tested, ${required} needed`,
    `${N} ${prog.noun[1]} in the period is about ${perYear} a year, which is tested like a ${frequencyLabel(frequency)} control. Test ${required - covered} more.`);

  const missed = bad.filter((i) => i.staff === "pass");
  if (missed.length) add("missed", `The evidence fails ${missed.length} item${missed.length === 1 ? "" : "s"} the team passed`, "Record as exceptions. An explanation in the note does not change the result.",
    missed.map((i) => `${i.id}: ${i.why}`), false);
  const over = tested.filter((i) => i.result === "pass" && i.staff === "fail");
  if (over.length) add("overcalled", `${over.length} item${over.length === 1 ? "" : "s"} marked fail ${over.length === 1 ? "passes" : "pass"} on the evidence`, "Say what else was seen and attach it, or change the result.", over.map((i) => i.id));

  const dropped = all.filter((id) => !seen.has(id) && evidence.m.has(id) && prog.test(evidence.m.get(id)!, dateOf(id), p.limitDays).length);
  if (dropped.length) add("left-out", `${dropped.length} item${dropped.length === 1 ? " with failing evidence is" : "s with failing evidence are"} not on the test sheet`,
    "Put them on the sheet as exceptions. The evidence already shows them.", dropped.map((id) => `${id}: ${prog.test(evidence.m.get(id)!, dateOf(id), p.limitDays).map((f) => f.text).join(". ")}`), false);

  // One stray exception can be outvoted by more clean items, but only where the control runs often enough to have them.
  const canExpand = x === 1 && !severe && (frequency === "daily" || frequency === "many");
  const grow = canExpand ? expansionSize(N, 1, s.tolerable, s.confidence) : null;
  const expandTo = grow === null ? null : Math.max(grow, required);
  const tolerated = x === 0 || (expandTo !== null && tested.length >= expandTo);
  const wantsMore = !tolerated && expandTo !== null;
  const failed = x > 0 && (p.conclusion === "ineffective" || (!tolerated && !wantsMore));

  if (failed && p.conclusion === "effective") add("conclusion", `Concluded effective with ${x} exception${x === 1 ? "" : "s"} in ${tested.length}`,
    severe ? "Change to not effective. Access that was really used cannot be outweighed by more clean items."
      : `Change to not effective. ${x > 1 ? "More than one exception is a pattern, and a bigger sample does not remove it." : `At ${perYear} a year there are too few ${prog.noun[1]} to outweigh a failure.`}`, [], false);
  if (x === 0 && p.conclusion === "ineffective") add("conclusion", "Concluded not effective, but nothing tested has failed", "Attach the exception this rests on, or change the conclusion.", [], false);
  if (wantsMore && !failed) add("expand", `1 exception in ${tested.length}. ${expandTo! - tested.length} more clean items are needed`,
    `Find the cause, then test up to ${expandTo} in total. If one more fails, conclude not effective.`, [], false);

  const months = new Set(tested.map((i) => +i.on.slice(5, 7)));
  const last = Math.max(...months, 0);
  const busy = [...new Set(all.map((id) => +dateOf(id).slice(5, 7)))].filter((m) => m > last).sort((a, b) => a - b);
  if (!failed && tested.length >= 5 && p.periodStart.slice(0, 4) === p.periodEnd.slice(0, 4) && busy.length >= 2)
    add("late-months", `Nothing was tested from ${busy.map(monthName).join(", ")}`, "Spread the sample over the whole period.", [], true, "note");

  if (failed) for (const pt of points) if (pt.level === "blocks" && pt.code !== "missed" && pt.code !== "conclusion") pt.level = "skip";

  const open = points.filter((pt) => pt.level === "blocks" && !pt.accepted);
  const canSign = open.length === 0;
  const outcome: Outcome = failed ? "not-effective" : wantsMore ? "expand" : canSign ? "effective" : "unproven";
  const accepted = points.filter((pt) => pt.accepted).length;
  const text: Record<Outcome, [string, string]> = {
    "not-effective": [canSign ? "Not effective, and the paper says so" : p.conclusion === "effective" ? "The control failed. The paper says it works." : "Not effective, but the test sheet is wrong",
      `${x} of ${tested.length} tested ${prog.noun[1]} broke the rule.${points.some((q) => q.level === "skip") ? " More testing will not change this, so stop the open testing points and spend the time on the fix." : ""}`],
    expand: ["One exception. Too early to call.", `Either test up to ${expandTo} in total and find no other failure, or conclude not effective now.`],
    unproven: ["Not proven yet", `${x ? `1 exception in ${tested.length} is within the tolerated share` : "Nothing tested has failed so far"}, but the work does not support the conclusion yet: ${open.length} point${open.length === 1 ? " is" : "s are"} open.`],
    effective: ["The conclusion holds", (x ? `1 exception in ${tested.length} is within the tolerated share. Keep its cause on file.` : `${tested.length} tested from ${N}. Each one passes on its own evidence.`)
      + (accepted ? ` You accepted ${accepted} open point${accepted === 1 ? "" : "s"} with a reason.` : "")],
    unreadable: ["", ""],
  };
  return { outcome, canSign, headline: text[outcome][0], reason: text[outcome][1], errors: [], points, items, population: N, tested: tested.length, exceptions: x, required, frequency, perYear, expandTo,
    lastException: x ? bad.reduce((m, i) => (toDay(i.on) > toDay(m) ? i.on : m), bad[0].on) : null };
}
