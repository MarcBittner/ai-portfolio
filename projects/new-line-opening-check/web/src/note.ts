import { money, tidy, whyNot, type Opening, type Plan, type Wish } from "./plan";
import type { Site } from "./site";

export const listed = (x: string[]) => (x.length < 2 ? x.join("") : `${x.slice(0, -1).join(", ")} and ${x[x.length - 1]}`);
export const count = (n: number, one: string, many = `${one}s`) => `${n.toLocaleString("en-US")} ${n === 1 ? one : many}`;

export function verdict(plan: Plan, w: Wish): string {
  if (plan.ok) return plan.stopgaps.length ? `Yes, on day ${w.day}, with ${count(plan.stopgaps.length, "stopgap")}.` : `Yes, on day ${w.day}, without a stopgap.`;
  return `Not on day ${w.day}.`;
}

export function reason(plan: Plan, w: Wish): string {
  if (plan.ok) return "";
  if (!plan.exact) return "This site is too large to try every plan. Rule some fixes out to make it smaller.";
  const parts: string[] = [];
  if (plan.leastMinutes !== null) parts.push(`Everything can be closed by then, but it takes ${tidy(plan.leastMinutes)} minutes of line time a shift. You allow ${tidy(w.minutes)}.`);
  else if (plan.left) parts.push(`With the fixes you have by then, ${plan.left.person} would still reach ${plan.left.thing}: ${plan.left.route.map((r) => r.name).join(", then ")}.`);
  else parts.push("No set of fixes closes everything, keeps the work going and stays within the line time.");
  parts.push(plan.earliest !== null ? `With this line time ${plan.sure ? "the first day that works is" : "it works on"} day ${plan.earliest}.` : !plan.sure ? "No later day was found that works, but this site is too large to try every plan." : "Waiting does not help: change the line time, a ruling or a clearance.");
  return parts.join(" ");
}

/** What has to be ordered, by whom and until when, as a text for the chief executive and the two owners. */
export function decisionNote(site: Site, w: Wish, plan: Plan, open: Opening[]): string {
  const out = [`OPENING DECISION: ${verdict(plan, w)}`, ""];
  if (!plan.ok) return [...out, reason(plan, w)].join("\n");
  const f = (i: number) => site.fixes[i];
  out.push(`As it stands, ${count(new Set(open.map((o) => o.person)).size, "group")} can reach something they are not cleared for, ${count(open.length, "case")} in all. The plan closes them on paper. Each fix must be tried on site before the line opens.`, "",
    `Cost over ${count(w.weeks, "week")}: ${money(plan.cost)}. Line time given up: at most ${tidy(plan.minutes)} person-minutes a shift (limit ${tidy(w.minutes)}).`);
  const owners = [...new Set([...plan.keep, ...plan.stopgaps].map((i) => f(i).owner))].sort();
  for (const o of owners) {
    out.push("", o.toUpperCase());
    for (const i of plan.keep.filter((k) => f(k).owner === o)) {
      const spare = w.day - f(i).days;
      out.push(`- ${f(i).name}. ${spare >= 0 ? `Order ${spare ? `by day ${spare}` : "today"}, in place on day ${w.day}` : `Order today, in place on day ${f(i).days}, after the opening`}.${f(i).controls ? ` Supports ${f(i).controls}.` : ""}`);
    }
    for (const i of plan.stopgaps.filter((k) => f(k).owner === o)) out.push(`- STOPGAP: ${f(i).name}. From day ${w.day} for ${count(plan.stopgapWeeks, "week")}, until day ${plan.until}. Do not end it before the lasting fix has been tested.`);
  }
  if (plan.keep.some((i) => f(i).controls)) out.push("", "Numbers such as 3.10.1 are requirements in NIST SP 800-171 revision 2. A fix supports a requirement; it does not prove it is met.");
  return out.join("\n");
}

/** What a changed limit or ruling did to the plan, with the reason for each fix that fell out. */
export function whatChanged(site: Site, before: Plan, after: Plan, w: Wish): string {
  if (!after.ok) return before.ok ? "There was a plan before this change. Now there is none." : "";
  if (!before.ok) return "Now there is a plan that closes everything.";
  const name = (i: number) => site.fixes[i].name, parts: string[] = [];
  const out = before.keep.filter((i) => !after.keep.includes(i)), into = after.keep.filter((i) => !before.keep.includes(i));
  for (const i of out) parts.push(`Out: ${name(i)}. ${after.stopgaps.includes(i) ? "It is now only a stopgap." : whyNot(site, w, after, i)}`);
  for (const i of into) parts.push(`In: ${name(i)}${before.stopgaps.includes(i) ? ", for good and no longer as a stopgap" : ""}.`);
  if (!out.length && !into.length) parts.push(after.stopgapWeeks !== before.stopgapWeeks ? `Same lasting fixes. The stopgap time goes from ${count(before.stopgapWeeks, "week")} to ${count(after.stopgapWeeks, "week")}.` : "Same fixes.");
  const cost = after.cost - before.cost, minutes = after.minutes - before.minutes;
  parts.push(`Cost ${cost ? `${cost > 0 ? "up" : "down"} ${money(Math.abs(cost))}` : "unchanged"}, line time ${Math.abs(minutes) > 0.05 ? `${minutes > 0 ? "up" : "down"} ${tidy(Math.abs(minutes))} minutes` : "unchanged"}.`);
  return parts.join(" ");
}
