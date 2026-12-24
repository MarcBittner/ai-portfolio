import type { Plan, Stage, Start } from "./types";

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
export const shortDay = (d: string) => `${Number(d.slice(8))} ${MONTHS[Number(d.slice(5, 7)) - 1]}`;
export const count = (n: number, word: string) => `${n.toLocaleString("en-US")} ${word}${n === 1 ? "" : "s"}`;
export const usd = (v: number) => "$" + v.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

export const TABLES: Record<string, string> = {
  sessions: "A visit ends after 30 minutes without a view and belongs to the day it starts on",
  signup_credit: "A signup is credited to the last article read in the 7 days before",
  ad_revenue: "Each network's daily amount, split over the articles by views",
  article_day: "Views, sessions, revenue and signups of an article on a day",
  article_week: "The weekly report",
};

/** The columns a row of the grid has: one a day, or one a week that is as wide as its days. */
export function spans(model: string, s: Start): { day: string; span: number }[] {
  if (model !== "article_week") return s.days.map((day) => ({ day, span: 1 }));
  return s.weeks.map((day, i) => ({ day, span: s.days.filter((d) => d >= day && (i + 1 === s.weeks.length || d < s.weeks[i + 1])).length }));
}

export function cell(model: string, day: string, s: Start, plan: Plan | null, stage: Stage) {
  const index = plan ? plan.steps.findIndex((x) => x.model === model && x.day === day) : -1;
  const done = stage.at === "crashed" ? stage.done : ["built", "proved", "published"].includes(stage.at) ? Infinity : 0;
  const proof = "proof" in stage ? stage.proof : null;
  const habit = model === "article_week" ? s.habit.some((h) => h >= day && !s.weeks.some((w) => w > day && w <= h)) : s.habit.includes(day);
  return {
    planned: index >= 0,
    built: index >= 0 && index < done,
    missed: proof?.habit.wrong_days.some((w) => w.model === model && w.day === day) ?? false,
    habit,
    why: index >= 0 ? plan!.steps[index].why : "",
  };
}

/** Finished and planned steps of each table that the plan touches. A week counts as one step. */
export function ledger(s: Start, plan: Plan | null, stage: Stage) {
  return s.models.map((model) => {
    const cells = (plan?.steps ?? []).filter((x) => x.model === model).map((x) => cell(model, x.day, s, plan, stage));
    return { model, steps: cells.length, done: cells.filter((c) => c.built).length };
  }).filter((x) => x.steps > 0);
}

export function headline(s: Start, plan: Plan | null, stage: Stage, ask: string): string {
  if (!plan || stage.at === "file") return ask;
  const n = plan.steps.length;
  if (plan.check.held) return "The file is held. No row of it reaches the warehouse until the finding below is settled.";
  if (n === 0 && stage.at === "planned" && plan.check.changed > 0) return `${count(plan.check.changed, "corrected row")} ${plan.check.changed === 1 ? "changes" : "change"} no table of the report. Only the raw rows have to be replaced.`;
  if (n === 0 && plan.check.changed === 0 && plan.check.known === 0) return "No row of this file can be loaded. The reasons are below, with the line numbers.";
  if (n === 0 && plan.check.changed === 0) return `Nothing to rebuild. ${count(plan.check.known, "row")} ${plan.check.known === 1 ? "is" : "are"} in the warehouse already, and loading them again changes no number.`;
  switch (stage.at) {
    case "planned":
      return `${n} of ${s.full_steps} table days have to be rebuilt. The nightly job would rebuild its last ${s.habit.length} days instead.`;
    case "crashed":
      return `The job stopped after ${stage.done} of ${n} steps. The step it was in is undone, and the report still shows the old numbers.`;
    case "built":
      return `All ${n} steps are built in a copy. ${stage.skipped ? `This run did the ${stage.ran} that were missing and left the ${stage.skipped} finished ones alone. ` : ""}The report still shows the old numbers.`;
    case "proved":
      return stage.proof.plan.wrong_rows === 0
        ? `The copy equals a full rebuild, row by row. The nightly job would have left ${count(stage.proof.habit.wrong_rows, "wrong row")}.`
        : `${count(stage.proof.plan.wrong_rows, "row")} differ from a full rebuild. Do not publish.`;
    case "published":
      return stage.steps === 0 ? "Published. The corrected raw rows are in the warehouse, and the report stays as it was."
        : `Published. ${count(stage.steps, "table day")} went live in one transaction. Tell the people who use the weeks below.`;
  }
}
