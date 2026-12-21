import type { Plan } from "./allocate.ts";

export type Note = { text: string; source: string; replaced: boolean };

const SYSTEM =
  "You brief a donations coordinator. Given a proposed split of one surplus lot across charities, reply with one or two plain sentences saying where it goes and the main reason. " +
  "Use only the names and numbers you are given.";

export function facts(p: Plan): string {
  return `Lot: ${p.lot.item}, ${p.lot.remaining} units, ${p.lot.category}${p.lot.needs_cold ? ", chilled" : ""}, expires ${p.lot.expires}.\n` +
    p.lines.map((l) => `- ${l.charity}: ${l.units} units, ${l.pallets} pallets, ${l.miles} miles, delivery ${l.delivery}`).join("\n") +
    (p.excluded.length ? `\nNot eligible: ${p.excluded.map((e) => `${e.charity} (${e.why[0]})`).join("; ")}` : "");
}

export function template(p: Plan): string {
  if (!p.lines.length) return `No charity can take ${p.lot.item} right now: every one fails a check.`;
  const where = p.lines.map((l) => `${l.units} units to ${l.charity}`).join(", ");
  return `${where}. ${p.excluded.length} charities were ruled out by the checks${p.unplaced ? `, and ${p.unplaced} units have no home yet` : ""}.`;
}

/** A note may name only charities in the plan and quote only numbers from it. */
export function grounded(text: string, p: Plan): boolean {
  const allowed = new Set<number>();
  const add = (s: string) => s.match(/\d+/g)?.forEach((n) => allowed.add(Number(n)));
  add(facts(p));
  for (const n of [p.lines.length, p.excluded.length]) allowed.add(n);
  const nums = (text.match(/\d[\d,]*/g) ?? []).map((n) => Number(n.replace(/,/g, "")));
  const names = [...p.lines, ...p.excluded].map((x) => x.charity);
  const mentioned = names.some((n) => text.includes(n));
  return mentioned && nums.every((n) => allowed.has(n));
}

export async function explain(p: Plan, useModel = true): Promise<Note> {
  const rules = (why: string): Note => ({ text: template(p), source: `built-in template (${why})`, replaced: false });
  const url = process.env.LLM_GATEWAY_URL?.replace(/\/$/, "");
  if (!useModel) return rules("no model");
  if (!url) return rules("no model configured");
  try {
    const res = await fetch(`${url}/v1/chat/completions`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ messages: [{ role: "system", content: SYSTEM }, { role: "user", content: facts(p) }], max_tokens: 90, temperature: 0 }),
      signal: AbortSignal.timeout(Number(process.env.LLM_TIMEOUT_MS ?? 45_000)),
    });
    if (!res.ok) return rules(`model returned HTTP ${res.status}`);
    const data: any = await res.json();
    if (data.x_tier === "offline") return rules("model offline");
    const text = String(data.choices?.[0]?.message?.content ?? "").trim().slice(0, 400);
    const source = `${data.x_tier ?? "model"}: ${data.model ?? "unknown"}`;
    if (!text) return rules("model reply was empty");
    return grounded(text, p) ? { text, source, replaced: false } : { text: template(p), source: `${source}, note replaced: it quoted a figure or name not in the plan`, replaced: true };
  } catch {
    return rules("model did not answer");
  }
}
