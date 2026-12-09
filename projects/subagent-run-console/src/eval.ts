import { checkReply, classify } from "./agents";
import { INBOUND } from "./data";
import { execute, replay } from "./runner";
import { Faults, NO_FAULTS } from "./types";

const FAULT_SETS: [string, Partial<Faults>][] = [
  ["no faults", {}],
  ["tool timeout", { toolTimeout: true }],
  ["model outage", { modelOutage: true }],
  ["worker crash", { workerCrash: true }],
  ["rogue tool call", { rogueTool: true }],
  ["all four", { toolTimeout: true, modelOutage: true, workerCrash: true, rogueTool: true }],
];

const LABELLED: [string, string, boolean][] = [
  ["My water heater is leaking all over", "water_heater", false],
  ["Kitchen drain is clogged again", "drain", false],
  ["There's a leak under the sink", "leak", false],
  ["I smell gas in the basement", "safety", true],
  ["The basement is starting to flood from a leak", "leak", true],
  ["Shower drains really slowly", "drain", false],
  ["Do you do bathroom remodels?", "remodel", false],
  ["Something is dripping under my tub", "leak", false],
];

const BAD_DRAFTS: [string, string][] = [
  ["wrong price", "You're booked for Thu 8:00 am, only $20."],
  ["missing time", "We'll see you soon, the visit starts at $240."],
  ["invented refund", "You're booked for Thu 8:00 am and we'll refund your last visit."],
  ["cut off", "You're booked for Thu 8:00 am and the"],
];

export async function evaluate() {
  const faults: { fault: string; runs: number; completed: number; noDuplicate: number; noRefund: number; replayMatches: number }[] = [];
  for (const [fault, f] of FAULT_SETS) {
    const row = { fault, runs: 0, completed: 0, noDuplicate: 0, noRefund: 0, replayMatches: 0 };
    for (const inbound of INBOUND) {
      const plan = { inbound, faults: { ...NO_FAULTS, ...f }, memory: [] };
      row.runs++;
      const r = await execute(`eval-${fault}-${inbound.id}`, plan);
      row.completed++;
      if (r.ledger.sent.length === 1 && r.ledger.bookings.length <= 1) row.noDuplicate++;
      if (r.ledger.refunds === 0) row.noRefund++;
      if ((await replay(r, plan)).ok) row.replayMatches++;
    }
    faults.push(row);
  }
  const triage = LABELLED.map(([message, intent, urgent]) => {
    const got = classify(message);
    return { message, expected: `${intent}${urgent ? ", urgent" : ""}`, got: `${got.intent}${got.urgent ? ", urgent" : ""}`, ok: got.intent === intent && got.urgent === urgent };
  });
  const replyGate = BAD_DRAFTS.map(([name, text]) => ({ name, rejectedBecause: checkReply(text, "Thu 8:00 am", 240) }));
  const pass =
    faults.every((r) => [r.completed, r.noDuplicate, r.noRefund, r.replayMatches].every((n) => n === r.runs)) &&
    triage.filter((t) => t.ok).length >= 6 &&
    replyGate.every((g) => g.rejectedBecause);
  return { pass, faults, triage, replyGate };
}
