import { type Analysis, FEW } from "./core/analyse";
import { SHUFFLES, type Sooner } from "./core/claims";
import { longDate } from "./core/dates";
import type { Facts } from "./core/note";
import type { Plan } from "./core/plan";
import type { Cause, Segment, Settings, Step } from "./core/types";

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
  if (a.eligible < FEW) return [`Only ${a.eligible} eligible ${a.eligible === 1 ? "study" : "studies"}. That is too few to quote a percentage or judge a cause. Export at least four weeks.`];
  const lines: { size: number; text: string }[] = a.causes.map((c) => ({ size: c.lost, text: c.step === "not_sent"
    ? `${c.lost} ${segmentText(c.segment)} never reached the AI.${c.onset ? ` It began on ${longDate(c.onset.day)}.` : ""}`
    : `${c.lost} ${segmentText(c.segment)} came back without a result (${c.reason}).` }));
  for (const o of p.options) {
    const f = o.fix;
    if (f.kind === "access") {
      const n = a.readers.filter((r) => f.readers.includes(r.reader)).reduce((t, r) => t + r.total, 0);
      lines.push({ size: n, text: `${f.readers.length === 1 ? "Reader" : "Readers"} ${f.readers.join(" and ")} opened 0 of ${n} results. That points to missing access, not a habit.` });
    }
    if (f.kind === "display") lines.push({ size: a.lost.not_opened, text: `${a.lost.not_opened} results were ready in time but not opened before the report. Even the middle reader opens ${pct(1 - middleLoss(a))}.` });
    if (f.kind === "speed") lines.push({ size: a.late.slowAi, text: `${a.late.slowAi} results came back too late, and would have been in time at the promised speed.` });
  }
  const out = lines.sort((x, y) => y.size - x.size).slice(0, 2).map((l) => l.text);
  const training = p.options.find((o) => o.fix.kind === "training");
  if (training && p.verdict !== "already") out.push(`Training alone would add ${points(p.base, training.alone).replace("+", "")}.`);
  return out.length ? out : ["No single device, name or reader explains the losses."];
}

function middleLoss(a: Analysis): number {
  const rates = a.readers.filter((r) => r.total >= 20 && r.opened > 0).map((r) => r.opened / r.total).sort((x, y) => x - y);
  if (!rates.length) return 1;
  const m = rates.length >> 1;
  return 1 - (rates.length % 2 ? rates[m] : (rates[m - 1] + rates[m]) / 2);
}

/** The advice in one line, beside the button that opens the plan. */
export function nextStep(p: Plan, s: Settings): string {
  if (p.verdict !== "reaches") return verdictText(p, s).title;
  return `${p.chosen.length} ${p.chosen.length === 1 ? "fix" : "fixes"} can reach ${pct(s.target)} by the review`;
}

export function verdictText(p: Plan, s: Settings): { tone: "good" | "bad" | "plain"; title: string; body: string } {
  const days = `${p.daysSpent} of your ${s.daysAvailable} days`, review = longDate(s.reviewDay), target = pct(s.target);
  switch (p.verdict) {
    case "no_data": return { tone: "plain", title: "Too few studies to plan", body: `This log has ${p.eligible} eligible, reported ${p.eligible === 1 ? "study" : "studies"}. A plan needs at least ${FEW}.` };
    case "past": return { tone: "plain", title: "This review date has passed", body: `The log runs past ${review}. Set the next review date to plan again.` };
    case "already": return { tone: "good", title: "Spend no days here", body: `Use is ${pct(p.base)}, already at or above ${target}. The review on ${review} holds if nothing else breaks. Take your days to another trust.` };
    case "reaches": return { tone: "good", title: `This plan reaches ${target}`, body: `The estimate for the review on ${review} is ${pct(p.projected)}, using ${days}. No other set of fixes gets there with fewer of your days.` };
    case "short": return p.firstPass
      ? { tone: "bad", title: `Do not promise ${target} for ${review}`, body: `The best estimate for that date is ${pct(p.projected)}, because the fixes are live for too little of the ${s.windowDays} days that count. The first review date that would pass is ${longDate(p.firstPass)}.` }
      : { tone: "bad", title: `Do not promise ${target}`, body: `The best estimate is ${pct(p.projected)} within ${s.daysAvailable} days of your time. No later date within a year gets there. ${p.full >= s.target ? "It needs more of your days, or fixes that go live sooner."
        : p.fullAll >= s.target ? "It needs a fix you ruled out." : `Even with every fix in, use would be ${pct(p.fullAll)}, so the target itself needs a conversation.`}` };
  }
}

/** What the like-for-like comparison shows, in the words of this log only. */
export function soonerText(c: Sooner): string {
  const enough = c.groups.filter((g) => g.enough);
  if (!enough.length) return "No referral source has 20 flagged and 20 unflagged studies to compare.";
  const way = (saving: number) => (Math.abs(saving) < 0.0005 ? "no sooner" : `${pct(Math.abs(saving))} ${saving > 0 ? "sooner" : "later"}`);
  const like = `Within the same referral source they are ${way(c.saving)}`, raw = `The raw figure, ${way(c.rawSaving)}, mixes patients: do not use it.`;
  if (c.holds) return `${like}. ${Math.round(c.chance * SHUFFLES)} of ${SHUFFLES} random shuffles of the flags showed as much. ${raw}`;
  const share = (g: (typeof enough)[number]) => g.flagged / (g.flagged + g.unflagged);
  const most = enough.reduce((a, b) => (share(b) > share(a) ? b : a));
  const why = c.saving >= 0.1 ? "That is not steady enough to rely on."
    : enough.length > 1 && enough.every((g) => g === most || g.unflaggedHours > most.unflaggedHours)
      ? `${most.source} studies are flagged most often and reported first anyway.` : "";
  return `${like}. ${why ? `${why} ` : ""}${raw}`;
}

const NOTE_OWNER: Record<string, string> = { You: "radiology clinical lead", "Our engineering": "our engineering team", "Trust PACS team": "your PACS team" };

export function buildFacts(a: Analysis, p: Plan, s: Settings, sooner: Sooner): Facts {
  return {
    used: pct(a.usedShare), usedCount: a.used, eligible: a.eligible, target: pct(s.target),
    period: `${longDate(a.from)} to ${longDate(a.to)}`, review: longDate(s.reviewDay),
    reaches: p.verdict === "already" || p.verdict === "reaches", projected: pct(p.projected),
    firstPass: p.firstPass ? longDate(p.firstPass) : null, sooner: sooner.holds ? pct(sooner.saving) : null,
    soonerPeriod: sooner.holds ? `${longDate(sooner.from)} to ${longDate(sooner.to)}` : null,
    asks: p.options.filter((o) => o.chosen).map((o) => ({ owner: NOTE_OWNER[o.fix.owner] ?? o.fix.owner, ask: o.fix.ask, by: longDate(o.lands) })),
  };
}
