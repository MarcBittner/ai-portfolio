import { ASKS, PATCHES } from "./data";
import { questionsFor } from "./gaps";
import { narrate, shipReport } from "./loop";
import { commentary, reviewCode } from "./review";
import { Ask } from "./types";

const out: object[] = [];
const capture = (): Ask => async (system, user, maxTokens) => {
  out.push({ messages: [{ role: "system", content: system }, { role: "user", content: user }], max_tokens: maxTokens ?? 110, temperature: 0 });
  return { text: "", tier: "offline", label: "" };
};

(async () => {
  for (const a of ASKS) await questionsFor(a.ask, capture());
  await narrate(shipReport("flatbed", 10).report, capture());
  for (const p of PATCHES) await commentary(p.code, reviewCode(p.code), capture());
  for (const o of out) console.log(JSON.stringify(o));
})();
