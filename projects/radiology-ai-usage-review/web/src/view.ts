import type { Analysis } from "./core/analyse";
import type { Sooner } from "./core/claims";
import { longDate } from "./core/dates";
import type { Facts } from "./core/note";
import type { Plan } from "./core/plan";
import type { Cause, Segment, Settings, Step } from "./core/types";

/** Below this a single week of odd cases moves the percentage by several points. */
export const FEW = 100;

export const pct = (share: number) => `${(share * 100).toFixed(1)}%`;
export const points = (from: number, to: number) => {
  const d = Math.round(to * 1000 - from * 1000) / 10;
  return `${d > 0 ? "+" : ""}${d.toFixed(1)} points`;
};
export const hours = (h: number) => (h < 48 ? `${h.toFixed(1)} h` : `${(h / 24).toFixed(1)} days`);

const LABEL = { description: "studies called", device: "studies from", source: "referrals from", hours: "studies acquired on" };
export const segmentText = (s: Segment) => `${LABEL[s.dimension]} ${s.dimension === "description" ? `"${s.value}"` : s.value}`;

export const STEP_TEXT: Record<Step, { title: string; lost: string }> = {
  not_sent: { title: "Sent to the AI", lost: "never sent" },
  no_result: { title: "Result came back", lost: "no result" },
  late: { title: "Result before the report", lost: "too late" },
  not_opened: { title: "Opened before the report was signed", lost: "not opened" },
};

export function onsetText(c: Cause): string {
  if (!c.onset) return "No clear start date in this log.";
  if (c.onset.kind === "first_seen") return `This name first appears on ${longDate(c.onset.day)}. Ask what changed that day.`;
  return `The loss went from ${pct(c.onset.before)} to ${pct(c.onset.after)} on ${longDate(c.onset.day)}. Ask what changed that day.`;
}

/** The two or three sentences a specialist would say first, worst loss first. */
export function diagnosis(a: Analysis, p: Plan): string[] {
  if (!a.eligible) return ["No reported study in this log counts as eligible. Check the words under \"What counts as eligible\"."];
  if (a.eligible < FEW) return [`Only ${a.eligible} eligible studies. That is too few to quote a percentage or judge a cause. Export at least four weeks.`];
  const lines: { size: number; text: string }[] = a.causes.map((c) => ({ size: c.lost, text: c.step === "not_sent"
    ? `${c.lost} ${segmentText(c.segment)} never reached the AI.${c.onset ? ` It began on ${longDate(c.onset.day)}.` : ""}`
    : `${c.lost} ${segmentText(c.segment)} came back without a result (${c.reason}).` }));
  for (const o of p.options) {
    const f = o.fix;
    if (f.kind === "access") {
      const n = a.readers.filter((r) => f.readers.includes(r.reader)).reduce((t, r) => t + r.total, 0);
      lines.push({ size: n, text: `${f.readers.join(" and ")} opened 0 of ${n} results. That is missing access, not a habit.` });
    }
    if (f.kind === "display") lines.push({ size: a.lost.not_opened, text: `${a.lost.not_opened} results were ready and nobody opened them. Even the middle reader opens ${pct(1 - middleLoss(a))}.` });
    if (f.kind === "speed") lines.push({ size: a.late.slowAi, text: `${a.late.slowAi} results came back after the report was signed.` });
  }
  const out = lines.sort((x, y) => y.size - x.size).slice(0, 2).map((l) => l.text);
  const training = p.options.find((o) => o.fix.kind === "training");
  if (training && p.verdict !== "already") out.push(`A training day would move use by ${points(p.base, training.alone)}.`);
  return out.length ? out : ["No single device, name or reader explains the losses."];
}

function middleLoss(a: Analysis): number {
  const rates = a.readers.filter((r) => r.total >= 20 && r.opened > 0).map((r) => r.opened / r.total).sort((x, y) => x - y);
  if (!rates.length) return 1;
  const m = rates.length >> 1;
  return 1 - (rates.length % 2 ? rates[m] : (rates[m - 1] + rates[m]) / 2);
}

export function verdictText(p: Plan, s: Settings): { tone: "good" | "bad" | "plain"; title: string; body: string } {
  const days = `${p.daysSpent} of your ${s.daysAvailable} days`, review = longDate(s.reviewDay), target = pct(s.target);
  switch (p.verdict) {
    case "no_data": return { tone: "plain", title: "Nothing to plan yet", body: "No eligible, reported study in this log." };
    case "past": return { tone: "plain", title: "This review date has passed", body: `The log runs past ${review}. Set the next review date to plan again.` };
    case "already": return { tone: "good", title: "Spend no days here", body: `Use is ${pct(p.base)}, already at or above ${target}. The review on ${review} holds if nothing else breaks. Take your days to another trust.` };
    case "reaches": return { tone: "good", title: `This plan reaches ${target}`, body: `The estimate for the review on ${review} is ${pct(p.projected)}, using ${days}. It is the cheapest set of fixes that gets there.` };
    case "short": return p.firstPass
      ? { tone: "bad", title: `Do not promise ${target} for ${review}`, body: `The best estimate for that date is ${pct(p.projected)}, because the fixes are live for too little of the ${s.windowDays} days that count. The first review date that would pass is ${longDate(p.firstPass)}.` }
      : { tone: "bad", title: `Do not promise ${target}`, body: `The best estimate is ${pct(p.projected)} within ${s.daysAvailable} days of your time. No later date within a year gets there. ${p.full >= s.target ? "More of your days, or a fix you ruled out, would." : `Even with every fix in, use would be ${pct(p.full)}, so the target itself needs a conversation.`}` };
  }
}

const NOTE_OWNER: Record<string, string> = { You: "radiology clinical lead", "Our engineering": "our engineering team", "Trust PACS team": "your PACS team" };

export function buildFacts(a: Analysis, p: Plan, s: Settings, sooner: Sooner): Facts {
  return {
    used: pct(a.usedShare), usedCount: a.used, eligible: a.eligible, target: pct(s.target),
    period: `${longDate(a.from)} to ${longDate(a.to)}`, review: longDate(s.reviewDay),
    reaches: p.verdict === "already" || p.verdict === "reaches", projected: pct(p.projected),
    firstPass: p.firstPass ? longDate(p.firstPass) : null, sooner: sooner.holds ? pct(sooner.saving) : null,
    asks: p.options.filter((o) => o.chosen).map((o) => ({ owner: NOTE_OWNER[o.fix.owner] ?? o.fix.owner, ask: o.fix.ask, by: longDate(o.lands) })),
  };
}
