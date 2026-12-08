import { evaluate, NAIVE, SPIKES } from "./capacity";
import { CAP_MAX_TOKENS, CAP_SYSTEM, capPrompt, RULES_MAX_TOKENS, RULES_SYSTEM, rulesPrompt } from "./propose";
import { RULES_SCENARIOS } from "./scenarios";
import { runSuite } from "./suite";

const line = (system: string, user: string, max_tokens: number) =>
  JSON.stringify({ messages: [{ role: "system", content: system }, { role: "user", content: user }], model: null, max_tokens });
for (const sc of RULES_SCENARIOS.filter((s) => s.id !== "main")) console.log(line(RULES_SYSTEM, rulesPrompt(runSuite(sc.policy)), RULES_MAX_TOKENS));
for (const sp of SPIKES) console.log(line(CAP_SYSTEM, capPrompt(sp, evaluate(sp, NAIVE)), CAP_MAX_TOKENS));
