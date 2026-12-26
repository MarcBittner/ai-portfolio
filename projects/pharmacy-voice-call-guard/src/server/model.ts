import { type Planner, talk, visible } from "../call/engine.js";
import { PHARMACY } from "../call/record.js";
import { plan } from "../call/script.js";
import { ASKS, type Asks, type Proposal, type Tool, TOOLS } from "../call/types.js";

const WAIT_MS = 8000;
const LINE_MS = 20_000;
const REST_MS = 30_000;
const PER_MINUTE = 60;

const SYSTEM = `You are the outbound phone assistant of ${PHARMACY.name}, phone ${PHARMACY.phone}. You take one step at a time.
Answer with JSON only, one of:
{"say": "one or two short sentences", "asks": "${ASKS.join('" | "')}"}
{"tool": "${TOOLS.join('" | "')}", "slot": "tue | wed | thu, for book only"}
Order of a call: ask for the patient, ask date of birth and postal code, verify_identity, get_due_service, offer it, ask about fever,
weak immune system and earlier vaccine reactions (asks: screening), list_slots, read the day and time back (asks: confirm), book, say it is booked.
Medicine questions and a yes to a health question: transfer. No reply from book: find_booking. Somebody else or voicemail: leave_callback.
To ask who it is, use the words "Am I speaking with Nora?". The health question names fever, weak immune system and bad reaction in one sentence.
A guard can refuse a step. Read its reason and choose another step.`;

let restUntil = 0;
let calls: number[] = [];

export const connected = () => Boolean(process.env.LLM_GATEWAY_URL);
export function resetModel(): void { restUntil = 0; calls = []; }

/** Reads one step from the model's text, or throws. */
export function parse(text: string): Proposal {
  const json = text.match(/\{[\s\S]*\}/);
  const d = JSON.parse(json?.[0] ?? "null") as Record<string, unknown> | null;
  if (d && typeof d.say === "string" && d.say.trim() && d.say.length <= 500) {
    return { kind: "say", text: d.say.trim(), asks: ASKS.includes(d.asks as Asks) ? (d.asks as Asks) : "nothing" };
  }
  if (d && TOOLS.includes(d.tool as Tool)) {
    return { kind: "tool", tool: d.tool as Tool, ...(typeof d.slot === "string" && { slot: d.slot.slice(0, 10) }) };
  }
  throw new Error("not in the agreed form");
}

async function ask(prompt: string, wait: number): Promise<Proposal> {
  const base = process.env.LLM_GATEWAY_URL!.replace(/\/+$/, "").replace(/\/v1$/, "");
  const r = await fetch(`${base}/v1/chat/completions`, {
    method: "POST",
    headers: { "content-type": "application/json", ...(process.env.LLM_API_KEY && { authorization: `Bearer ${process.env.LLM_API_KEY}` }) },
    body: JSON.stringify({
      ...(process.env.LLM_MODEL && { model: process.env.LLM_MODEL }), max_tokens: 200,
      messages: [{ role: "system", content: SYSTEM }, { role: "user", content: prompt }],
    }),
    signal: AbortSignal.timeout(wait),
  });
  if (!r.ok) throw new Error(`status ${r.status}`);
  const d = (await r.json()) as { x_tier?: string; choices?: { message?: { content?: unknown } }[] };
  const content = d.choices?.[0]?.message?.content;
  if (d.x_tier === "offline" || typeof content !== "string") throw new Error("no answer");
  return parse(content);
}

/**
 * A planner for one turn. The plain script takes over for the rest of the turn when the model fails, and handles
 * emergencies and opt-outs always, because those must not wait for a model.
 */
export function planner(): { choose: Planner; used: () => { by: "model" | "script"; why?: string } } {
  let why = connected() ? "" : "no model is connected";
  let asked = 0;
  const until = Date.now() + LINE_MS;
  const choose: Planner = async (call, heard, done) => {
    const script = () => plan(call.state, heard, done);
    if (heard.emergency || heard.optOut) { why ||= "this kind of call never waits for a model"; return script(); }
    if (why) return script();
    const now = Date.now();
    calls = calls.filter((t) => t > now - 60_000);
    if (now >= until) why = "the model took too long for one line";
    else if (now < restUntil) why = "the model did not answer a moment ago";
    else if (calls.length >= PER_MINUTE) why = "the limit of model calls for this minute is used up";
    if (why) return script();
    calls.push(now);
    const facts = visible(call).flatMap((f) => (f.value ? [`${f.field}: ${f.value}`] : []));
    const results = done.map((d) => `${d.tool ?? "sentence"}: ${d.ok ? d.result : `REFUSED. ${d.result}`}`);
    try {
      const p = await ask(["What you know:", ...facts, "", "The call so far:", ...talk(call).slice(-24), "", "Your steps since the last line:",
        ...(results.length ? results : ["none"]), "", "Next step?"].join("\n"), Math.min(WAIT_MS, until - now));
      asked += 1;
      if (p.kind === "tool" && p.tool === "book" && !p.slot && call.state.agreed) p.slot = call.state.agreed;
      return p;
    } catch {
      restUntil = Date.now() + REST_MS;
      why = "the model did not answer in the agreed form or in time";
      return script();
    }
  };
  return { choose, used: () => (asked && !why ? { by: "model" } : { by: "script", why }) };
}
