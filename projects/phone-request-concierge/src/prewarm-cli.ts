import { SAMPLES } from "./data";
import { EXTRACT_SYSTEM, extractRules, missing } from "./extract";
import { NOTE_SYSTEM, verdict } from "./monitor";
import { simulate } from "./sim";

const line = (system: string, user: string, max_tokens: number) =>
  JSON.stringify({ messages: [{ role: "system", content: system }, { role: "user", content: user }], model: null, max_tokens });
for (const s of SAMPLES) {
  const e = extractRules(s.transcript);
  if (!e.emergency && missing(e).length) console.log(line(EXTRACT_SYSTEM, s.transcript.slice(0, 700), 60));
}
console.log(line(NOTE_SYSTEM, verdict(simulate("single"), simulate("failover")).facts, 60));
