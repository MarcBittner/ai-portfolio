import { expandLine, rollbackLine } from "./engine";
import type { Decision, Judged, Plan, Session } from "./engine";
import type { Experiment } from "./sample";

export const COLUMNS = "home,provider,app,arm,started,said_fixed,called,technician";
export const MAX_ROWS = 100_000;
export const pts = (x: number) => { const v = Math.round(x * 1000) / 10; return `${v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(v).toFixed(1)}`; };
export const pct = (x: number) => `${(x * 100).toFixed(1)}%`;
export const num = (x: number) => Math.round(x).toLocaleString("en-US");
export const day = (t: number) => new Date(t).toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short", timeZone: "UTC" });
export const stamp = (t: number | null) => (t === null ? "" : new Date(t).toISOString().slice(0, 16) + "Z");

export function toCsv(log: Session[]): string {
  const cell = (s: string) => (/[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s);
  return [COLUMNS, ...log.map((s) => [cell(s.home), cell(s.provider), cell(s.app), s.arm, stamp(s.started), s.saidFixed ? "yes" : "no", stamp(s.called), stamp(s.technician)].join(","))].join("\n");
}

function split(line: string): string[] {
  const out: string[] = [];
  let cur = "", quoted = false;
  for (let i = 0; i < line.length; i++) {
    const c = line[i];
    if (quoted) { if (c === '"' && line[i + 1] === '"') { cur += '"'; i++; } else if (c === '"') quoted = false; else cur += c; }
    else if (c === '"') quoted = true;
    else if (c === ",") { out.push(cur.trim()); cur = ""; } else cur += c;
  }
  if (quoted) throw new Error("a quote is opened and not closed");
  return [...out, cur.trim()];
}

const YES = new Set(["yes", "y", "true", "1"]), NO = new Set(["no", "n", "false", "0"]);
const NEW = new Set(["new", "b", "treatment", "variant"]), OLD = new Set(["old", "a", "control"]);
function when(text: string, column: string): number {
  const m = /^(\d{4})-(\d\d)-(\d\d)(?:[T ](\d\d):(\d\d)(?::\d\d(?:\.\d+)?)?)?(Z|[+-]\d\d:?\d\d)?$/.exec(text);
  const [y, mo, d] = m ? [+m[1], +m[2], +m[3]] : [0, 0, 0];
  const real = new Date(Date.UTC(y, mo - 1, d));
  // A time without a zone is read as UTC, so the same log gives the same answer in every office.
  const t = m && real.getUTCMonth() === mo - 1 && real.getUTCDate() === d ? Date.parse(`${m[1]}-${m[2]}-${m[3]}T${m[4] ?? "00"}:${m[5] ?? "00"}:00${m[6] ?? "Z"}`) : NaN;
  if (Number.isNaN(t)) throw new Error(`${column} "${text.slice(0, 30)}" is no date. Write 2026-03-09 14:05`);
  return t;
}

/** Reads a pasted log, or throws an error that names the line. */
export function parseLog(text: string): Session[] {
  const lines = text.replace(/^\uFEFF/, "").split(/\r?\n/);
  const head = lines.findIndex((l) => l.trim());
  if (head < 0) throw new Error("The box is empty. Paste a log with the columns shown above.");
  const names = split(lines[head]).map((x) => x.toLowerCase().replace(/ /g, "_"));
  const at = Object.fromEntries(COLUMNS.split(",").map((c) => [c, names.indexOf(c)]));
  const missing = ["home", "arm", "started", "said_fixed", "called"].filter((c) => at[c] < 0);
  if (missing.length) throw new Error(`The first line must name the columns. Missing: ${missing.join(", ")}.`);
  const out: Session[] = [];
  lines.forEach((line, i) => {
    if (i <= head || !line.trim()) return;
    try {
      const c = split(line), get = (k: string) => (at[k] >= 0 ? (c[at[k]] ?? "").slice(0, 80) : "");
      const arm = get("arm").toLowerCase(), said = get("said_fixed").toLowerCase();
      if (!get("home")) throw new Error("home is empty");
      if (!NEW.has(arm) && !OLD.has(arm)) throw new Error(`arm "${arm}" is neither new nor old`);
      if (!YES.has(said) && !NO.has(said)) throw new Error(`said_fixed "${said}" is neither yes nor no`);
      const started = when(get("started"), "started");
      const later = (k: string) => { const v = get(k); if (!v) return null; const t = when(v, k); if (t < started) throw new Error(`${k} is before started`); return t; };
      out.push({ home: get("home"), provider: get("provider") || "All homes", app: get("app") || "any", arm: NEW.has(arm) ? "new" : "old", started, saidFixed: YES.has(said), called: later("called"), technician: later("technician") });
    } catch (e) { throw new Error(`Line ${i + 1}: ${(e as Error).message}.`); }
    if (out.length > MAX_ROWS) throw new Error(`The page reads up to ${num(MAX_ROWS)} sessions. Split the log.`);
  });
  if (!out.length) throw new Error("There is a header but no session under it.");
  return out;
}

/** The log ends with the last thing that happened in it. */
export const endOf = (log: Session[]) => log.reduce((m, s) => Math.max(m, s.started, s.called ?? 0, s.technician ?? 0), 0);

export const LABEL: Record<Decision["call"], string> = { ship: "Ship", part: "Ship in part", stop: "Stop", wait: "Keep running", repair: "Repair first" };
export const days = (n: number) => `${n} ${n === 1 ? "day" : "days"}`;
const range = (j: Judged) => `${pts(j.range.low)} to ${pts(j.range.high)} points`;
const perDay = (j: Judged) => (j.perDay < 10 ? j.perDay.toFixed(1) : num(j.perDay));

/** The reason for a call, in one to three sentences, from the numbers of the log. */
export function why(d: Decision, plan: Plan): string {
  // Where the new version does harm it is switched off, so the numbers are those of the other providers.
  const j = d.rest ?? d.judged, { arms } = j, small = `${(plan.minGain * 100).toFixed(1).replace(/\.0$/, "")} points`;
  const again = (a: "new" | "old") => pct((arms[a].said - arms[a].fixed) / (arms[a].said || 1));
  const at = d.rest ? `At ${d.keepOut.join(" and ")} it does harm, so keep it out there. ` : "", other = d.rest ? " elsewhere" : "";
  switch (d.reason) {
    case "oneside": return arms.new.homes + arms.old.homes ? "The log has homes for only one version, so there is nothing to compare." : "Every home is left out, so there is nothing to compare.";
    case "both": return `${num(j.both)} homes saw both versions. Give each home one version for the whole test, then start again.`;
    case "split": return `The draw should give the new version ${pct(plan.share)} of homes. It got ${pct(arms.new.homes / (arms.new.homes + arms.old.homes))}: ${num(arms.new.homes)} against ${num(arms.old.homes)}. Homes are missing, so the gain cannot be trusted.${d.culprit ? ` The gap comes from ${d.culprit.field === "app" ? "app version" : "provider"} ${d.culprit.value}.` : ""}`;
    case "young": return `${at}${arms.new.counted ? "The old version has" : arms.old.counted ? "The new version has" : "The log has"} no home${other} older than ${days(plan.window)}, so nobody can know yet who will call back.`;
    case "technicians": return `Technician visits go up by ${pts(j.tech.value)} points (${pts(j.tech.low)} to ${pts(j.tech.high)}).`;
    case "harm": return `${at}Fewer homes${other} are fixed the first time: ${range(j)}.`;
    case "gain": return `${at}More homes${other} stay fixed: ${range(j)}.`;
    case "delayed": return `${at}Of the homes that tapped "fixed"${other}, ${again("new")} asked for help again within ${days(plan.window)}, against ${again("old")} with the old version. The real gain is ${range(j)}, less than the ${small} you need.`;
    case "small": return `${at}The gain${other} is ${range(j)}, less than the ${small} you need.`;
    case "tooslow": return `${at}The range${other} is still ${range(j)}. ${d.readyOn ? `At ${perDay(j)} homes a day it settles about ${day(d.readyOn)} ${new Date(d.readyOn).getUTCFullYear()}` : "At this traffic it does not settle"}, after your last day, ${day(plan.lastDay)}.`;
    case "open": return `${at}The range${other} is still ${range(j)}. At ${perDay(j)} homes a day it should settle about ${day(d.readyOn!)}, before your last day, ${day(plan.lastDay)}.`;
  }
}

export function next(d: Decision): string {
  switch (d.reason) {
    case "gain": return "Go to the release check below.";
    case "delayed": return "Switch it off. Then find out why homes that tapped \"fixed\" came back.";
    case "tooslow": return "Switch it off, or run it at more providers.";
    case "split": return d.culprit ? "Fix that version, or judge the test without it." : "Find where homes drop out between the draw and the first screen.";
    case "oneside": if (!d.judged.arms.new.homes && !d.judged.arms.old.homes) return "Put a provider or an app version back.";
    // falls through
    case "both": return "Fix the draw and start the test again.";
    case "open": case "young": return d.keepOut.length ? `Switch it off at ${d.keepOut.join(" and ")} now. Leave the rest alone until then.` : "Leave it alone until then.";
    default: return "Switch it off.";
  }
}

export function note(list: { x: Experiment; d: Decision }[], signed: string[]): string {
  const free = [...new Set(list.filter(({ d }) => d.call === "stop").flatMap(({ x }) => x.people))].filter((p) => !list.some(({ x, d }) => d.call !== "stop" && x.people.includes(p)));
  return [`# Experiment calls, log up to ${day(Math.max(...list.map(({ x }) => endOf(x.log))))}`, "",
    ...list.flatMap(({ x, d }) => [`## ${LABEL[d.call]}: ${x.name}`, why(d, x.plan),
      ...(x.plan.leaveOut?.length ? [`Judged without ${x.plan.leaveOut.map((c) => `${c.field === "app" ? "app version" : "provider"} ${c.value}`).join(", ")}.`] : []),
      `Next: ${signed.includes(x.id) ? "release signed off, rollout starts at 10%" : next(d).replace(/\.$/, "").replace(" below", "")}.`, ""]),
    ...(free.length ? [`Free for the next item: ${free.join(", ")}.`] : [])].join("\n").trim() + "\n";
}

export interface Stage { share: number; homes: number; line: number; catches: number }
/** Two days at each stage. The line counts homes that ask again within a day of the session, the one signal that is in by then. */
export function stages(j: Judged): { rate: number; stages: Stage[] } {
  const n = j.arms.new, rate = n.counted ? n.sameDay / n.counted : 0;
  return { rate, stages: [0.1, 0.5, 1].map((share) => stageOf(Math.max(1, Math.round(j.perDay * 2 * share)), rate, share)) };
}
export function stageOf(homes: number, rate: number, share: number): Stage {
  const line = rollbackLine(homes, rate);
  return { share, homes, line, catches: line > homes ? 1 : expandLine(homes, line) };
}
