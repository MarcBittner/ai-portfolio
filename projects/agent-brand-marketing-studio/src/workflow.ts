import { passed, runChecks } from "./checks.js";
import { CHANNELS, type Check, type Copy, type Step } from "./shared.js";
import { prompt, schemaFor, templateWriter, type Brief } from "./writer.js";

export type Model = (system: string, user: string, visitor: string) => Promise<{ text: string; label: string }>;

export function gateway(base: string): Model {
  return async (system, user, visitor) => {
    const res = await fetch(`${base.replace(/\/$/, "")}/v1/chat/completions`, {
      method: "POST",
      headers: { "content-type": "application/json", "x-visitor-id": visitor, "user-agent": "agent-brand-marketing-studio" },
      body: JSON.stringify({ messages: [{ role: "system", content: system }, { role: "user", content: user }], max_tokens: 350 }),
      signal: AbortSignal.timeout(50_000),
    });
    if (!res.ok) throw new Error(`model answered ${res.status}`);
    const d = (await res.json()) as { x_tier?: string; x_label?: string; choices: { message: { content: string } }[] };
    if (d.x_tier === "offline") throw new Error("no model available");
    return { text: d.choices[0].message.content, label: d.x_label || "language model" };
  };
}

export function parseCopy(text: string, brief: Brief): Copy {
  const match = text.match(/\{[\s\S]*\}/);
  if (!match) throw new Error("reply was not JSON");
  return schemaFor(brief.channel).parse(JSON.parse(match[0])) as Copy;
}

export interface Result { copy: Copy; checks: Check[]; steps: Step[]; writer: string; firstPass: boolean }

/** load -> draft -> check -> one repair -> template fallback. A draft that still fails is shown, never approvable. */
export async function generate(brief: Brief, model: Model | null, visitor = "", off = "no model connected"): Promise<Result> {
  const { agent, listing, channel, version } = brief;
  const steps: Step[] = [
    { name: "Load listing", detail: `${listing.address}: price, rooms, size, ${listing.features.length} features` },
    { name: "Load brand", detail: version === "v2" ? `${agent.name}: voice, phrases, banned words, story` : "Skipped: v1 sends listing facts only" },
  ];
  const check = (copy: Copy) => runChecks(copy, channel, agent, listing, version);
  const summary = (checks: Check[]) => {
    const failed = checks.filter((c) => !c.ok);
    return failed.length ? `Failed: ${failed.map((c) => c.label).join(", ")}` : `All ${checks.length} passed`;
  };
  let firstPass: boolean | null = null;
  let fix: Check[] = [];
  const started = Date.now();
  // No repair after a slow first call: the whole request has to finish inside the proxy limit.
  for (let attempt = 1; model && attempt <= 2 && (attempt === 1 || Date.now() - started < 35_000); attempt++) {
    const name = attempt === 1 ? "Draft" : "Repair";
    try {
      const { system, user } = prompt(brief, fix);
      const reply = await model(system, user, visitor);
      const copy = parseCopy(reply.text, brief);
      steps.push({ name, detail: `${reply.label} returned a valid ${CHANNELS[channel].label.toLowerCase()} object` });
      const checks = check(copy);
      steps.push({ name: "Check", detail: summary(checks) });
      firstPass ??= passed(checks);
      if (passed(checks)) return { copy, checks, steps, writer: reply.label, firstPass };
      // v1 is never told the agent's phrases, so a repair cannot fix that check.
      fix = checks.filter((c) => !c.ok && !(version === "v1" && c.id === "personal"));
      if (!fix.length) return { copy, checks, steps, writer: reply.label, firstPass };
    } catch (e) {
      const bad = e instanceof Error && (e.name === "ZodError" || e.name === "SyntaxError" || e.message.includes("not JSON"));
      steps.push({ name, detail: bad ? "Model reply did not match the required fields" : "Model unavailable" });
      firstPass ??= false;
      if (!bad) break;
      fix = [{ id: "shape", label: "Output shape", ok: false, detail: "reply with the JSON object only" }];
    }
  }
  const copy = templateWriter(brief);
  steps.push({ name: model ? "Fall back" : "Draft", detail: model ? "Built-in template writer used instead" : `Built-in template writer (${off})` });
  const checks = check(copy);
  steps.push({ name: "Check", detail: summary(checks) });
  return { copy, checks, steps, writer: "Built-in template writer (no model)", firstPass: firstPass ?? passed(checks) };
}
