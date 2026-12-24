import type { Area, Effect, Report, Result, Sample } from "./types";

export const num = (n: number) => (Math.abs(n) >= 100 || Math.abs(n - Math.round(n)) < 0.05 ? Math.round(n).toLocaleString("en-US") : n.toFixed(1));
export const plural = (n: number, one: string, many = `${one}s`) => `${num(n)} ${n === 1 ? one : many}`;
export const shown = (r: Report): Result => r.mine ?? r.advised;
export const perChange = (a: Area, k: "now" | "then") => a[k].hours / a[k].changes;

export function headline(r: Report): string {
  const x = shown(r), saved = x.hours_now - x.hours;
  const waiting = Math.abs(saved) < 0.5 ? "saves no waiting" : saved > 0 ? `saves ${plural(saved, "waiting hour")}` : `adds ${plural(-saved, "waiting hour")}`;
  const same = Math.abs(x.major - x.major_now) < 0.05;
  return `${r.mine ? "Your plan" : "The advised plan"} spends ${x.weeks} of ${plural(r.budget, "engineer-week")}, ${waiting} and ${same
    ? `leaves major defects at customers at ${num(x.major)}` : `takes major defects at customers from ${num(x.major_now)} to ${num(x.major)}`}.`;
}

const unread = (r: Report) => r.defects.filter((d) => !d.cause && d.found_by === "customer").length;

/** The sentences under the headline: what is wrong with this plan, worst first. */
export function warnings(r: Report): string[] {
  const x = shown(r), out: string[] = [];
  if (x.weeks > r.budget) out.push(`This plan costs ${plural(x.weeks - r.budget, "engineer-week")} more than the budget.`);
  const over = x.areas.filter((a) => a.over > 0).map((a) => `${a.area} (${num(a.then.major)} expected, limit ${num(a.limit)})`);
  if (over.length) out.push(`Above the limit for major defects: ${over.join(", ")}.`);
  else out.push("Each area stays within its limit for major defects.");
  const open = unread(r);
  if (!r.advised.limits_met) out.push(r.advised.weeks_needed !== null ? `Meeting all limits takes ${plural(r.advised.weeks_needed, "engineer-week")}.`
    : `No budget meets all limits with these seven investments.${open ? ` ${plural(open, "customer defect")} ${open === 1 ? "has" : "have"} no known cause, so no test gets credit for ${open === 1 ? "it" : "them"}.` : ""}`);
  if (r.mine && r.mine.weeks <= r.budget) {
    const more = r.mine.hours - r.advised.hours, risk = r.mine.major - r.advised.major;
    const parts = [...(more > 0.5 ? [`${plural(more, "waiting hour")} more`] : more < -0.5 ? [`${plural(-more, "waiting hour")} less`] : []),
      ...(risk > 0.05 ? [`${plural(risk, "more major defect")} at customers`] : risk < -0.05 ? [`${plural(-risk, "major defect")} fewer at customers`] : [])];
    out.push(parts.length ? `Against the advised plan: ${parts.join(" and ")}.` : "It does as much as the advised plan.");
  }
  return out;
}

export function longestWait(a: Area): string {
  const n = a.now.changes, both = a.now.review_longer >= n / 2;
  const parts: [string, number][] = [[both ? "review" : "pipeline", (both ? a.now.review : a.now.pipeline) / n], ["manual test", a.now.manual / n], ["release day", a.now.wait / n]];
  const [name, h] = parts.reduce((x, y) => (y[1] > x[1] ? y : x));
  return `${name}, ${num(h)} h`;
}

export function effectText(e: Effect): string {
  const parts = [];
  if (Math.abs(e.hours) >= 0.5) parts.push(`${e.hours < 0 ? "saves" : "adds"} ${num(Math.abs(e.hours))} h`);
  if (Math.abs(e.major) >= 0.05) parts.push(`${e.major < 0 ? "catches" : "lets through"} ${num(Math.abs(e.major))} major`);
  if (Math.abs(e.minor) >= 0.05) parts.push(`${e.minor < 0 ? "catches" : "lets through"} ${num(Math.abs(e.minor))} minor`);
  return parts.join(", ") || "no gain";
}

export function memo(r: Report, s: Sample): string {
  const x = shown(r);
  return [headline(r), ...warnings(r), "", "What we buy", ...x.areas.map((a) => `- ${a.area}: ${a.bought.map((o) => `${s.options[o].name} (${r.costs[o]} weeks)`).join(", ") || "nothing this quarter"}. ` +
    `Hours per change ${num(perChange(a, "now"))} to ${num(perChange(a, "then"))}, major defects at customers ${num(a.now.major)} to ${num(a.then.major)}, limit ${num(a.limit)}.`),
  "", "May AI review low-risk changes alone?", ...r.ai_review.map((a) => `- ${a.area}: ${aiAnswer(a)}`),
  "", "How sure is this", `- It replays ${r.changes} past changes. It assumes that a fitting test catches ${r.catch} of 100 defects, and that the next changes look like these.`,
  ...(unread(r) ? [`- ${plural(unread(r), "customer defect")} without a known cause ${unread(r) === 1 ? "is" : "are"} counted as not caught.`] : [])].join("\n");
}

export function aiAnswer(a: Report["ai_review"][number]): string {
  if (a.answer === "no") return `No. People found ${plural(a.found_major, "major defect")} there, and ${num(a.slip_major)} would reach customers.`;
  if (a.found_major) return `Yes, with the tests in this plan. They catch the ${plural(a.found_major, "major defect")} people found there.`;
  return `Yes, on trial. People found no major defect in ${plural(a.low_risk, "low-risk change")}${a.slip_minor >= 0.05 ? `, but ${num(a.slip_minor)} minor would slip through` : ""}.`;
}
