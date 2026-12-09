import { CATEGORIES, HOMES } from "./domain.ts";
import { CASES } from "./cases.ts";
import { type Chat, gatewayChat, readMessage } from "./model.ts";
import { decide } from "./policy.ts";

// Regression floors for the offline run (rules + policy).
export const GATE = { category: 0.8, emergencyRecall: 1 };

const offline: Chat = async () => ({ text: "", tier: "offline", label: "offline eval" });

export async function evaluate(chat: Chat = offline, visitor = "eval", cases = CASES) {
  const rows: { text: string; category: string; urgency: string; got: string; gotUrgency: string; source: string }[] = [];
  for (const [homeId, text, category, urgency] of cases) {
    const read = await readMessage(text, chat, visitor);
    const d = decide(text, read, HOMES.find((h) => h.id === homeId)!);
    rows.push({ text, category, urgency, got: d.category, gotUrgency: d.urgency, source: read.source });
  }
  const perClass = CATEGORIES.map((c) => {
    const of = rows.filter((r) => r.category === c);
    return { category: c, cases: of.length, correct: of.filter((r) => r.got === c).length };
  }).filter((c) => c.cases);
  const emergencies = rows.filter((r) => r.urgency === "emergency");
  const accuracy = rows.filter((r) => r.got === r.category).length / rows.length;
  const emergencyRecall = emergencies.filter((r) => r.gotUrgency === "emergency").length / (emergencies.length || 1);
  return {
    cases: rows.length, accuracy, emergencyRecall, perClass,
    modelAnswered: rows.filter((r) => r.source.startsWith("model")).length,
    misses: rows.filter((r) => r.got !== r.category),
    pass: accuracy >= GATE.category && emergencyRecall >= GATE.emergencyRecall,
  };
}

if (process.argv[1]?.endsWith("eval.ts")) {
  const live = process.argv.includes("--model");
  const r = await evaluate(live ? gatewayChat : offline);
  console.table(r.perClass);
  console.log(`category ${(r.accuracy * 100).toFixed(0)}% · emergency recall ${(r.emergencyRecall * 100).toFixed(0)}% · model answered ${r.modelAnswered}/${r.cases}`);
  for (const m of r.misses) console.log(`miss: ${m.category} read as ${m.got}: ${m.text}`);
  if (!r.pass) process.exitCode = 1;
}
