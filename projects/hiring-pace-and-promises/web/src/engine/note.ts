import type { Plan } from "./model";
import { forecastOf, mondayList, type Option } from "./options";
import { slip } from "./team";
import { fridayOf, mondayOf } from "./time";

const TITLES = { written: "the plan as written", dates: "keep the held dates", number: "reach the number" };
const seats = (n: number) => `${n} ${n === 1 ? "seat" : "seats"}`;

/** The decision as plain text, built from the numbers on the page. */
export function writeNote(plan: Plan, option: Option, other: Option | null): string {
  const m = mondayList(plan, option);
  const target = mondayOf(plan.monday, plan.targetWeek);
  const at = (week: number | null) => (week === null ? "no workable week found" : mondayOf(plan.monday, week));
  const out = [
    `Hiring pace, week of ${mondayOf(plan.monday, 0)}. Choice: ${TITLES[option.key]}.`,
    "",
    `People: ${option.peopleToday} today, ${option.peopleAtTarget} by ${target}. The plan asks for ${option.peopleWanted}.` +
      (option.allInWeek !== null && option.allInWeek > plan.targetWeek ? ` The last planned start is ${at(option.allInWeek)}.` : ""),
  ];
  if (other && other.peopleAtTarget !== option.peopleAtTarget)
    out.push(`The other choice, ${TITLES[other.key]}: ${other.peopleAtTarget} people by then, ${other.heldMissed.length} of ${other.heldTotal} held dates missed.`);
  if (option.key === "written") out.push(`Problems: ${option.noBuddy} starts without a buddy, ${option.overLimit} teams over the limit of reports per manager.`);
  out.push("", "Promised dates:");
  for (const c of plan.commitments) {
    const f = forecastOf(option.teams, c);
    const late = slip(f);
    const end = f.finish === null ? "not within three years" : fridayOf(plan.monday, f.finish);
    out.push(`- ${c.name} (${c.team}${c.held ? ", held" : ""}): due ${fridayOf(plan.monday, c.due)}, ends ${end}${late && f.finish !== null ? `, ${late} ${late === 1 ? "week" : "weeks"} late` : ""}`);
  }
  const list = (title: string, lines: typeof m.openNow, why: boolean) => {
    if (!lines.length) return;
    out.push("", title);
    for (const l of lines)
      out.push(`- ${l.start.id}, ${l.start.role === "manager" ? "manager" : `${l.start.level} engineer`}, ${l.start.team}, ${l.start.place}: start ${at(l.week)}${why && l.reasons[0] ? `. ${l.reasons[0].text}` : ""}`);
  };
  list(`Open ${seats(m.openNow.length)} this week:`, m.openNow, false);
  list(`Open ${seats(m.openSoon.length)} in the four weeks after:`, m.openSoon, false);
  if (option.key !== "written") list(`Do not open ${seats(m.wait.length)} yet:`, m.wait, true);
  list("Signed, and still without a buddy:", m.signedNoBuddy, false);
  return out.join("\n");
}
