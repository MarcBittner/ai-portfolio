import { type Firm, type FirmResult, NEVER, type Outcome, type Plan, type Reason, type Remedy, SKILLS, fromDay, toDay, weekDate } from "./engine";

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
export const day = (iso: string): string => `${Number(iso.slice(8))} ${MONTHS[Number(iso.slice(5, 7)) - 1]}`;
export const dayYear = (iso: string): string => `${day(iso)} ${iso.slice(0, 4)}`;
export const count = (n: number): string => n.toLocaleString("en-US");
export const plural = (n: number, one: string, many = `${one}s`): string => `${count(n)} ${n === 1 ? one : many}`;
export const and = (list: string[]): string => (list.length < 2 ? list.join("") : `${list.slice(0, -1).join(", ")} and ${list[list.length - 1]}`);
export const firmOf = (plan: Plan, id: string): Firm => plan.firms.find((f) => f.id === id)!;
export const names = (plan: Plan, ids: string[]): string => and(ids.map((id) => firmOf(plan, id).name));
/** The Friday of the week in which something is finished. */
export const finished = (plan: Plan, week: number): string => (week >= NEVER ? "not within 80 weeks" : week < 0 ? "done" : day(fromDay(toDay(weekDate(plan.start, week)) + 4)));

export function headline(plan: Plan, out: Outcome): string {
  if (!out.belowFirms.length) return "No firm goes through its busy season below the security floor.";
  return `${out.belowFirms.length} of ${plural(plan.firms.length, "firm")} ${out.belowFirms.length === 1 ? "goes" : "go"} through busy season below the security floor, with ${count(out.belowFiles)} client files.`;
}

export function why(plan: Plan, id: string, reason: Reason): string {
  const firm = firmOf(plan, id);
  const need = (n: number) => (n >= NEVER ? "more than 80 weeks" : plural(n, "week"));
  if (reason.kind === "sequence") {
    const waits = plan.steps.some((s) => s.floor && !s.inFreeze && !firm.done.includes(s.id));
    if (reason.closesInSeason && !waits) return `It closes on ${day(firm.closes)}, inside its own busy season, so it starts below the floor. More hours do not change that.`;
    if (reason.closesInSeason) return `It closes on ${day(firm.closes)}, inside its own busy season. The steps that touch staff must wait until after ${day(firm.freezeTo)}, whatever hours you add.`;
    return `The steps must follow each other and need ${need(reason.needWeeks)}. ${reason.haveWeeks ? `There ${reason.haveWeeks === 1 ? "is" : "are"} ${plural(reason.haveWeeks, "week")}` : "There is no week"} left before ${day(firm.freezeFrom)}. More hours do not help.`;
  }
  if (reason.kind === "skill" && reason.alone) return `Too few ${and(reason.skills.map((k) => SKILLS[k]))} hours before ${day(firm.freezeFrom)}, even with this firm at the top.`;
  if (reason.kind === "skill") return `${and(reason.skills.map((k) => SKILLS[k]))} hours run out before ${day(firm.freezeFrom)}. The firms above it use them first.`;
  return `The firms above it use the hours before ${day(firm.freezeFrom)}.`;
}

const extraHours = (extra: number[]): string => and(extra.flatMap((n, k) => (n ? [`${n} ${SKILLS[k]} hours`] : [])));

export function remedyTitle(plan: Plan, r: Remedy): string {
  if (r.kind === "closing") return `Make the security floor a closing condition for ${firmOf(plan, r.firm!).name}`;
  if (r.kind === "later") return `Ask ${firmOf(plan, r.firm!).name} to start its freeze a week later`;
  const h = r.hours!;
  return `${plan.extra.some(Boolean) ? "Change the extra help to" : "Add"} ${extraHours(h.extra)} a week for ${plural(h.weeks, "week")}`;
}

export function remedyCost(plan: Plan, r: Remedy, rate: number): string {
  if (r.kind === "closing") return "The seller does the work before the deal closes. That can move the closing date.";
  if (r.kind === "later") return `Sign-in changes go on until ${day(firmOf(r.plan, r.firm!).freezeFrom)}, when its staff are already busy.`;
  return `${plural(r.hours!.total, "hour")} of outside help, $${count(r.hours!.total * rate)} at $${count(rate)} an hour.`;
}

/** Floor steps a firm still lacks when its season starts, and those among them the plan does before the season ends. */
export function seasonWork(plan: Plan, r: FirmResult): { open: string[]; during: string[] } {
  const firm = firmOf(plan, r.id);
  const end = Math.floor((toDay(firm.freezeTo) - toDay(weekDate(plan.start, 0))) / 7);
  const open = plan.steps.filter((s) => s.floor && !firm.done.includes(s.id) && (r.runs.find((x) => x.step === s.id)?.last ?? NEVER) >= r.seasonWeek);
  return { open: open.map((s) => s.name), during: open.filter((s) => (r.runs.find((x) => x.step === s.id)?.last ?? NEVER) <= end).map((s) => s.name) };
}

/** What has to be agreed or paid before the plan holds. */
function countsOn(plan: Plan, rate: number): string[] {
  const lines: string[] = [];
  for (const f of plan.firms) {
    if (f.closing) lines.push(`- ${f.name} closes only with the security floor in place. The seller does the work before ${day(f.closes)}.`);
    if (f.freezeWas) lines.push(`- ${f.name} starts its busy season freeze on ${day(f.freezeFrom)}, not on ${day(f.freezeWas)}.`);
  }
  const hours = plan.extra.reduce((a, b) => a + b, 0) * plan.extraWeeks;
  if (hours) lines.push(`- Outside help: ${extraHours(plan.extra)} a week for ${plural(plan.extraWeeks, "week")}, $${count(hours * rate)} at $${count(rate)} an hour.`);
  return lines;
}

export function note(plan: Plan, out: Outcome, rate: number): string {
  const lines = [`Security plan for new firms, week of ${dayYear(weekDate(plan.start, 0))}`, "", headline(plan, out), ""];
  lines.push("Order of work:");
  out.firms.forEach((r, i) => {
    const firm = firmOf(plan, r.id);
    const safe = firm.closing && r.floorWeek < 0 ? `floor in place at closing, ${day(firm.closes)}` : r.floorWeek < 0 ? "floor already in place" : `floor in place ${r.floorWeek >= NEVER ? "" : "by "}${finished(plan, r.floorWeek)}`;
    lines.push(`${i + 1}. ${firm.name}: ${safe}${r.slack === 0 ? ", no week to spare" : ""}`);
  });
  const terms = countsOn(plan, rate);
  if (terms.length) lines.push("", "What this plan counts on:", ...terms);
  if (out.belowFirms.length) {
    lines.push("", "To accept, or to decide otherwise:");
    for (const r of out.firms.filter((f) => f.below)) {
      const firm = firmOf(plan, r.id), work = seasonWork(plan, r);
      lines.push(`- ${firm.name}, ${count(firm.files)} client files, works from ${day(r.seasonWeek > 0 ? weekDate(plan.start, r.seasonWeek) : firm.freezeFrom)} to ${day(firm.freezeTo)} without: ${work.open.join("; ")}.`);
      if (work.during.length) lines.push(`  Still done during the season: ${work.during.join("; ")}.`);
      if (!firm.done.includes("connect")) lines.push("  It stays off the shared platform until the floor is in place.");
    }
  }
  const late = out.firms.filter((f) => f.late);
  if (late.length) {
    lines.push("", "Connection dates that move:");
    for (const r of late) lines.push(`- ${firmOf(plan, r.id).name}: promised ${day(firmOf(plan, r.id).connectBy)}, now ${finished(plan, r.connectWeek)}`);
  }
  const fails = plan.firms.filter((f) => f.failsFirst.length);
  if (fails.length) lines.push("", ...fails.map((f) => `Planned with a failed first try at ${f.name}: ${f.failsFirst.map((id) => plan.steps.find((s) => s.id === id)!.name).join("; ")}.`));
  return lines.join("\n");
}
