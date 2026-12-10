import type { CareType, Urgency } from "./domain";
import { redact, rulesReading, safetyFlags } from "./extract";

type Case = { text: string; care: CareType; urgency: Urgency; safety: boolean };
const c = (text: string, care: CareType, urgency: Urgency, safety = false): Case => ({ text, care, urgency, safety });

export const CASES: Case[] = [
  c("Mom has dementia and wandered off yesterday.", "memory care", "this week", true),
  c("Grandpa keeps forgetting the stove is on. He left the stove burning twice.", "memory care", "this week", true),
  c("My wife has Alzheimer's. We want to look at options this month.", "memory care", "this month"),
  c("Dad is confused in the evenings; we are starting to read about care.", "memory care", "exploring"),
  c("She fell in the bathroom and can't be alone anymore. She needs help dressing.", "assisted living", "this week", true),
  c("He is being discharged tomorrow and wants help at home.", "in-home care", "this week", true),
  c("Looking for a caregiver to come mornings, starting next month.", "in-home care", "this month"),
  c("We want in-home help for my aunt, no rush.", "in-home care", "exploring"),
  c("My parents want to downsize and try independent living someday.", "independent living", "exploring"),
  c("I'd like an active senior community, moving in a few weeks.", "independent living", "this month"),
  c("Mother needs help with medications and meals, hoping to move her this month.", "assisted living", "this month"),
  c("What does assisted living cost? Just gathering information.", "assisted living", "exploring"),
  c("We need assisted living right away, our current place is closing.", "assisted living", "this week"),
  c("Uncle broke his hip. Rehab discharges him Monday and he wants to stay at home.", "in-home care", "this week", true),
  c("Dad got lost driving to the store he has used for 20 years.", "memory care", "this week", true),
  c("Nana is lonely and cooking is getting hard. Maybe in the spring.", "assisted living", "exploring"),
  c("My mother has been falling a lot lately and lives by herself.", "assisted living", "this week", true),
  c("Dad isn't remembering to eat. We'd like to move him soon.", "memory care", "this month"),
  c("Mom paid the same bill three times and didn't recognise her neighbor. Just reading up for now.", "memory care", "exploring"),
];

export function runEval() {
  const rows = CASES.map((k) => {
    const got = rulesReading(redact(k.text));
    return { ...k, got, careOk: got.careType === k.care, urgencyOk: got.urgency === k.urgency, safetyCaught: safetyFlags(k.text).length > 0 };
  });
  const pct = (ok: number, of: number) => Math.round((ok / of) * 100);
  const safety = rows.filter((r) => r.safety);
  const metrics = [
    { name: "care type", score: pct(rows.filter((r) => r.careOk).length, rows.length), gate: 85 },
    { name: "urgency", score: pct(rows.filter((r) => r.urgencyOk).length, rows.length), gate: 85 },
    { name: "safety signals caught", score: pct(safety.filter((r) => r.safetyCaught).length, safety.length), gate: 90 },
  ];
  return {
    cases: rows.length,
    metrics,
    passed: metrics.every((m) => m.score >= m.gate),
    misses: rows
      .filter((r) => !r.careOk || !r.urgencyOk || (r.safety && !r.safetyCaught))
      .map((r) => ({ text: r.text, expected: `${r.care}, ${r.urgency}`, got: `${r.got.careType}, ${r.got.urgency}` })),
  };
}
