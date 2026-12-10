import { money } from "./engine.ts";
import { ACTIONS, type Action, type Difference } from "./reconcile.ts";

export type Proposal = { action: Action; note: string; source: string; note_replaced: boolean };

const SYSTEM =
  "You help a university finance office. One payment record does not match. Reply with only JSON like " +
  '{"action":"escalate","note":"one or two plain sentences for the finance officer"}. Actions: ' +
  '"replay_event" when the bank has the money but our ledger does not. ' +
  '"post_to_school" when the ledger has it but the school system does not. ' +
  '"no_action" when it is only fees, or a payment the bank will deposit tomorrow. ' +
  '"escalate" when the school system shows money the processor never saw. The note must name the student and the amount.';

export function template(d: Difference): string {
  const a = money(Math.abs(d.amount_cents));
  switch (d.cause) {
    case "missed_payment":
      return `${d.student} paid ${a} and the bank has it, but the notice never reached us, so the account still shows a balance due.`;
    case "missed_refund":
      return `A ${a} refund to ${d.student} left the bank, but the account still shows the old payment as paid.`;
    case "school_post_failed":
      return `${d.student}'s ${a} payment is in our ledger and the bank, but the school system never recorded it.`;
    case "settles_tomorrow":
      return `${d.student}'s ${a} payment came in after the bank cutoff and should be in tomorrow's deposit.`;
    case "no_payment_behind_it":
      return `The school system shows ${a} for ${d.student}, but the processor has no such payment. Someone needs to check how it was received.`;
    case "processor_fees":
      return `The deposit is ${a} smaller because the processor takes its fees out before paying the school.`;
    default:
      return `The records for ${d.student} disagree by ${a}.`;
  }
}

/** A note must name the student or the amount, and may not quote any other dollar figure. */
export function noteOk(note: string, d: Difference): boolean {
  const amounts = [...note.matchAll(/\$\s?(\d[\d,]*(?:\.\d+)?)/g)].map((m) => Math.round(Number(m[1].replace(/,/g, "")) * 100));
  const grounded = amounts.length > 0 || note.includes(d.student.split(" ")[0]);
  return grounded && amounts.every((a) => a === Math.abs(d.amount_cents));
}

// Small models often drop quotes, so read the two fields without requiring valid JSON.
export function parseReply(text: string, d: Difference, source: string): Proposal | null {
  const action = text.match(/"?action"?\s*:\s*"?([a-z_]+)/i)?.[1] as Action | undefined;
  if (!action || !ACTIONS.includes(action)) return null;
  const note = (text.match(/"?note"?\s*:\s*"((?:[^"\\]|\\.)*)"/i)?.[1] ?? "").slice(0, 300);
  // A note arguing for an action the records rule out is not shown either.
  const ok = noteOk(note, d) && (action === d.fix || action === "escalate");
  return { action, note: ok ? note : template(d), source, note_replaced: !ok };
}

export function rules(d: Difference, why = "no model"): Proposal {
  return { action: d.fix, note: template(d), source: `built-in rules (${why})`, note_replaced: false };
}

export async function propose(d: Difference, useModel: boolean): Promise<Proposal> {
  const url = process.env.LLM_GATEWAY_URL?.replace(/\/$/, "");
  if (!useModel) return rules(d);
  if (!url) return rules(d, "no model configured");
  const yes = (v: boolean) => (v ? "yes" : "no");
  try {
    const res = await fetch(`${url}/v1/chat/completions`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        messages: [
          { role: "system", content: SYSTEM },
          {
            role: "user",
            content: `Problem: ${d.title}\nStudent: ${d.student}\nAmount: ${money(Math.abs(d.amount_cents))}\nProcessor has it: ${yes(d.seen.processor)}\nBank has it: ${yes(d.seen.bank)}\nOur ledger has it: ${yes(d.seen.ledger)}\nSchool system has it: ${yes(d.seen.school)}`,
          },
        ],
        max_tokens: 90,
        temperature: 0,
      }),
      signal: AbortSignal.timeout(Number(process.env.LLM_TIMEOUT_MS ?? 45_000)),
    });
    if (!res.ok) return rules(d, `model returned HTTP ${res.status}`);
    const data: any = await res.json();
    if (data.x_tier === "offline") return rules(d, "model offline");
    return parseReply(String(data.choices?.[0]?.message?.content ?? ""), d, `${data.x_tier ?? "model"}: ${data.model ?? "unknown"}`) ?? rules(d, "model reply was not usable");
  } catch {
    return rules(d, "model did not answer");
  }
}
