import type { Customer, QState, Summary } from "./types";

export type Tone = "bad" | "warn" | "good" | "calm";
export type Step = { label: string; why: string; path: string; body?: unknown };

const n = (count: number, noun: string) => `${count} ${noun}${count === 1 ? "" : "s"}`;

export const STATE: Record<QState, { label: string; tone: Tone }> = {
  untrue: { label: "Untrue here", tone: "bad" },
  out_of_date: { label: "Out of date", tone: "warn" },
  no_answer: { label: "No standard answer", tone: "warn" },
  ready: { label: "Ready to send", tone: "good" },
  waiting: { label: "With another team", tone: "calm" },
  sent: { label: "Sent, still true", tone: "good" },
  recall: { label: "Sent, now untrue", tone: "bad" },
};

export function status(c: Summary): { text: string; tone: Tone } {
  if (c.fails.length) return { text: "Deployment breaks a rule", tone: "bad" };
  if (c.recall) return { text: `${n(c.recall, "sent answer")} now untrue`, tone: "bad" };
  if (c.blocked) return { text: `${n(c.blocked, "draft")} cannot go out`, tone: "bad" };
  if (c.late) return { text: `${n(c.late, "answer")} will be late`, tone: "bad" };
  if (c.ready) return { text: `${c.ready} ready to send`, tone: "warn" };
  if (c.waiting) return { text: `${c.waiting} with other teams`, tone: "calm" };
  return { text: "All answered", tone: "good" };
}

export function headline(c: Customer): string {
  if (c.fails.length) return `${c.model} breaks a rule ${c.name} set`;
  if (c.recall) return `${c.recall} of the ${c.recall + c.sent} answers you sent ${c.name} ${c.recall === 1 ? "is" : "are"} no longer true`;
  if (c.untrue) return `${c.untrue} of ${c.total} standard answers ${c.untrue === 1 ? "is" : "are"} untrue for ${c.name}`;
  if (c.blocked) return `${n(c.blocked, "draft")} cannot go to ${c.name} yet`;
  if (c.ready) return `${n(c.ready, "answer")} ready for ${c.name}`;
  if (c.waiting) return `${c.name}: every answer you sent is true, ${c.waiting} still to come`;
  return `${c.name} has every answer`;
}

function blockedBecause(c: Customer): string {
  const old = c.blocked - c.untrue;
  const parts = [];
  if (c.untrue) parts.push(`${n(c.untrue, "draft")} ${c.untrue === 1 ? "was" : "were"} written for another deployment`);
  if (old) parts.push(`${n(old, "draft")} ${old === 1 ? "has" : "have"} no valid evidence`);
  return `${parts.join(" and ")}.`;
}

export function nextStep(c: Customer): Step | null {
  if (c.fails.length) {
    const best = c.fit.filter((f) => !f.fails.length).sort((a, b) => a.weeks - b.weeks)[0];
    if (!best) return null;
    return {
      label: `Move to ${best.name}`, path: "move", body: { model: best.model },
      why: `They ask: "${c.fails[0].rule}". But for ${c.model} our answer is "${c.fails[0].because}" ${best.name} is the quickest deployment that meets every rule.`,
    };
  }
  if (c.recall) {
    return { label: "Send corrections", path: "correct", why: "The customer still relies on them. Replace each one, or withdraw it until its owner has a new answer." };
  }
  if (c.blocked) {
    return {
      label: `Fix all ${c.blocked}`, path: "fix",
      why: `${blockedBecause(c)} Each gets the approved answer that fits, or goes to the team that owns it.`,
    };
  }
  if (c.ready) return { label: `Send ${n(c.ready, "answer")}`, path: "send", why: c.waiting ? `The other ${c.waiting} follow, each with a date.` : "Nothing else is open." };
  const pending = c.rules.find((r) => !r.on);
  if (pending) {
    return {
      label: "Add the new rule", path: "rule", body: { rule: pending.id, on: true },
      why: `New from their ${pending.by}: "${pending.text}". See what it does to the deployment and to the answers already sent.`,
    };
  }
  return null;
}
