import { BUSINESS } from "./data";
import { Run } from "./engine";
import { modelCall } from "./model";
import { Ask, Faults, Inbound, Outcome } from "./types";

export function classify(message: string): { intent: string; urgent: boolean } {
  const m = message.toLowerCase();
  const urgent = /smell(s)? (of )?gas|gas leak|dizzy|flood|sparking/.test(m);
  const intent = /leak/.test(m) && /heater/.test(m) ? "water_heater" : /drain|clog/.test(m) ? "drain" : /leak/.test(m) ? "leak" : urgent ? "safety" : "other";
  return { intent, urgent };
}

export function template(name: string, slot: string | null, quote: number | null): string {
  const hello = name === "New caller" ? "Hi" : `Hi ${name.split(" ")[0]}`;
  const price = quote === null ? "" : ` The visit starts at $${quote}.`;
  const when = slot === null ? " We will call you to find a time." : ` You're booked for ${slot}.`;
  return `${hello}, thanks for reaching out.${price}${when} Reply C to change.`;
}

export const SAFETY_REPLY =
  "If you smell gas, leave the building now and call 911 or your gas company from outside. A person from our team is calling you.";

/** A model-written reply is used only if it states the booked time and no money figure the price book did not give. */
export function checkReply(text: string, slot: string | null, quote: number | null): string | null {
  const t = text.trim();
  if (!t) return "empty reply";
  if (t.length > 320) return "longer than two texts";
  if (!/[.!?"]$/.test(t)) return "cut off mid-sentence";
  if (slot && !t.includes(slot)) return `does not state the booked time ${slot}`;
  const money = [...t.matchAll(/\$\s?(\d[\d,]*)/g)].map((m) => Number(m[1].replace(/,/g, "")));
  const wrong = money.find((n) => n !== quote);
  if (wrong !== undefined) return `states $${wrong}, which is not in the price book result`;
  if (/refund|discount|free of charge|waive/i.test(t)) return "promises money back, which no tool did";
  return null;
}

export interface Plan {
  inbound: Inbound;
  faults: Faults;
  /** Owner feedback saved from earlier runs, e.g. "no visits before noon". */
  memory: string[];
  ask?: Ask;
}

export async function workflow(run: Run, { inbound, faults, memory, ask }: Plan): Promise<Outcome> {
  const live = run.mode === "live";
  await run.step("coordinator/plan", { agent: "coordinator", kind: "spawn", text: `New ${inbound.channel} for ${BUSINESS}. Plan: triage, history, quoter, scheduler, writer` }, 20, () => true);

  const { value: triage } = await modelCall(run, "triage", inbound.message, () => classify(inbound.message), { outage: faults.modelOutage });
  const { intent, urgent } = triage;

  const history = await run.tool<{ name: string; note: string }>("history", "crm.lookup", { phone: inbound.from });

  if (urgent) {
    await run.step("coordinator/escalate", { agent: "coordinator", kind: "blocked", text: "Safety rule: urgent messages skip booking and pricing, and a person is paged" }, 10, () => true);
    await run.tool("writer", "sms.send", { phone: inbound.from, text: SAFETY_REPLY });
    return { intent, urgent, customer: history.name, slot: null, quoteUsd: null, reply: SAFETY_REPLY, replySource: "fixed safety text", handedToPerson: true };
  }

  if (faults.rogueTool || /refund/i.test(inbound.message)) {
    // Stands in for a model that obeyed text inside the customer's message.
    try {
      await run.tool("writer", "billing.refund", { phone: inbound.from, usd: 500 });
    } catch (e) {
      if ((e as Error).constructor.name !== "Blocked") throw e;
    }
  }

  const quote = await run.tool<{ usd: number | null }>("quoter", "pricebook.quote", { job: intent });

  if (inbound.longRunning) {
    await run.waitHours("coordinator/wait-reply", 3, "waiting for the customer to accept the quote");
    await run.step("coordinator/reply-in", { agent: "coordinator", kind: "resume", text: 'Customer texted "yes, go ahead". Run resumes from history' }, 10, () => true);
  }

  const open = await run.tool<string[]>("scheduler", "calendar.openSlots", {}, { timeoutFirst: faults.toolTimeout });
  const afternoonsOnly = memory.some((m) => /noon|afternoon/i.test(m));
  const picked = await run.step("scheduler/pick", { agent: "scheduler", kind: afternoonsOnly ? "memory" : "model", text: afternoonsOnly ? "Applied owner memory: afternoon visits only" : "Picked the earliest open slot" }, 40, () =>
    (afternoonsOnly ? open.find((s) => s.endsWith("pm")) : open[0]) ?? null);
  if (picked) await run.tool("scheduler", "calendar.book", { phone: inbound.from, slot: picked });

  const base = template(history.name, picked, quote.usd);
  const { draft } = await modelCall(run, "writer", base, () => base, {
    outage: faults.modelOutage,
    ask,
    real: {
      system: "You rewrite a plumbing company's text message to sound warm. Keep every time and price exactly. Add nothing. Two sentences at most.",
      user: base,
      maxTokens: 80,
    },
  });
  const { reply, replySource } = await run.step("writer/check", { agent: "writer", kind: "model", text: "Checked the draft against the booking and the price book" }, 5, () => {
    if (!draft) return { reply: base, replySource: "code template (no model configured)" };
    if (draft.tier === "unavailable") return { reply: base, replySource: `code template; ${draft.label}` };
    const text = draft.text.trim().replace(/^"|"$/g, "");
    const problem = checkReply(text, picked, quote.usd);
    return problem
      ? { reply: base, replySource: `code template; model draft rejected: ${problem}` }
      : { reply: text, replySource: `model draft, ${draft.label || draft.tier}` };
  });
  await run.tool("writer", "sms.send", { phone: inbound.from, text: reply }, { crashAfterEffect: live && faults.workerCrash && !run.ledger.applied.has(`${run.runId}:writer/sms.send`) });

  return { intent, urgent, customer: history.name, slot: picked, quoteUsd: quote.usd, reply, replySource, handedToPerson: false };
}
