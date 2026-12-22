import { readRestrictionsByRules, validateRestrictions, type Problem, type Restriction } from "./breakdown.js";

export type ModelDeps = { fetcher?: typeof fetch; baseUrl?: string };

/** No patient identifiers are ever passed in: callers send payer free text and rule findings only. */
async function ask(system: string, user: string, deps: ModelDeps): Promise<{ json: unknown; label: string } | { error: string }> {
  const base = deps.baseUrl ?? process.env.LLM_GATEWAY_URL;
  if (!base) return { error: "no model configured" };
  try {
    const res = await (deps.fetcher ?? fetch)(`${base.replace(/\/$/, "")}/v1/chat/completions`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ messages: [{ role: "system", content: system }, { role: "user", content: user }], max_tokens: 160 }),
      signal: AbortSignal.timeout(20_000),
    });
    if (!res.ok) return { error: `model unavailable (HTTP ${res.status})` };
    const body = (await res.json()) as { choices?: { message?: { content?: string } }[]; x_tier?: string; x_label?: string };
    const text = body.choices?.[0]?.message?.content?.match(/\{[\s\S]*\}/)?.[0];
    if (body.x_tier === "offline" || !text) return { error: "model gave no usable answer" };
    return { json: JSON.parse(text), label: body.x_label || body.x_tier || "model" };
  } catch {
    return { error: "model did not answer in time" };
  }
}

export async function readRestrictions(messages: string[], deps: ModelDeps = {}): Promise<{ restrictions: Restriction[]; by: string; rejected: string[] }> {
  const rules = readRestrictionsByRules(messages);
  if (!messages.length) return { restrictions: [], by: "rules (no payer notes)", rejected: [] };
  const reply = await ask(
    'List the coverage restrictions in these dental payer notes. Reply with JSON only: {"restrictions":[{"kind":"waiting-period"|"missing-tooth"|"prior-authorization"|"other","quote":"copied word for word"}]}',
    messages.join("\n"),
    deps,
  );
  if ("error" in reply) return { restrictions: rules, by: `rules (${reply.error})`, rejected: [] };
  const { accepted, rejected } = validateRestrictions(messages, reply.json);
  // The model may add a restriction the rules missed, never remove one they found.
  const merged = [...rules];
  for (const m of accepted) if (m.kind !== "other" && !rules.some((r) => r.kind === m.kind)) merged.push(m);
  return { restrictions: merged, by: `${reply.label} + rules`, rejected };
}

export type Decision = { tool: "write_to_pms" | "escalate_to_person"; reason: string; by: string };

/** The model picks the last tool. It can always stop for a person; it can never write past a failed check. */
export async function decide(problems: Problem[], blocking: Restriction[], deps: ModelDeps = {}): Promise<Decision> {
  const must = problems.length > 0 || blocking.length > 0;
  const why = [...problems.map((p) => p.detail), ...blocking.map((r) => `${r.kind}: ${r.quote}`)].join("; ");
  const safe: Decision = must
    ? { tool: "escalate_to_person", reason: why, by: "guardrail" }
    : { tool: "write_to_pms", reason: "All checks passed", by: "rules" };
  const reply = await ask(
    'You finish a dental insurance verification. Tools: write_to_pms, escalate_to_person. Reply with JSON only: {"tool":"...","reason":"one short sentence"}',
    must ? `Open findings: ${why}` : "Open findings: none. Every value matches the payer response.",
    deps,
  );
  if ("error" in reply) return safe;
  const { tool, reason } = reply.json as { tool?: string; reason?: string };
  if (tool === "escalate_to_person") return { tool, reason: must ? why : String(reason ?? "model asked for a person").slice(0, 200), by: reply.label };
  if (tool === "write_to_pms" && !must) return { ...safe, by: reply.label };
  return { ...safe, by: must ? `guardrail (overrode ${reply.label})` : safe.by };
}
