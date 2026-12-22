import type { Analysis } from "./analyze.js";

export interface Note { source: "model" | "template"; label: string; text: string; rejected?: string }
export type Ask = (system: string, user: string) => Promise<{ text: string; label: string }>;

export function facts(r: Analysis) {
  return {
    changed: r.callouts.filter((c) => c.changed),
    holeNotes: [
      r.holeChanges.added.length ? `${r.holeChanges.added.length} hole(s) added` : "",
      r.holeChanges.removed.length ? `${r.holeChanges.removed.length} hole(s) removed` : "",
      r.holeChanges.moved.length ? `${r.holeChanges.moved.length} hole(s) moved` : "",
    ].filter(Boolean),
    held: r.parts.filter((p) => p.disposition !== "pass"),
  };
}

export function templateNote(r: Analysis): string {
  const { changed, holeNotes, held } = facts(r);
  const lines = [`Engineering change ${r.revA} to ${r.revB}.`, ""];
  lines.push("Changed on the drawing:");
  for (const c of changed) lines.push(`- ${c.name}: ${c.before} to ${c.after}`);
  for (const h of holeNotes) lines.push(`- ${h}`);
  if (!changed.length && !holeNotes.length) lines.push("- nothing");
  if (r.ligaments.length) lines.push("", `Return to design: ${r.ligaments.length} ligament(s) under ${r.ligamentLimit} mm, thinnest ${r.ligaments[0]!.gap} mm.`);
  lines.push("", "Parts to hold:");
  for (const p of held) lines.push(`- ${p.serial} (${p.stage}): ${p.disposition}. ${p.why}`);
  if (!held.length) lines.push("- none");
  return lines.join("\n");
}

/** A model draft is shown only if it names every held serial and every new limit, and invents no serial. */
export function checkDraft(text: string, r: Analysis): string | null {
  const { changed, held } = facts(r);
  const missing = held.filter((p) => !text.includes(p.serial)).map((p) => p.serial);
  if (missing.length) return `it left out ${missing.join(", ")}`;
  const lost = changed.filter((c) => !text.includes(c.after)).map((c) => c.name);
  if (lost.length) return `it did not state the new value of ${lost.join(", ")}`;
  const known = new Set(r.parts.map((p) => p.serial));
  const invented = (text.match(/TS-\d{3,}/g) ?? []).filter((s) => !known.has(s));
  if (invented.length) return `it named a part that does not exist (${invented[0]})`;
  return null;
}

export async function writeNote(r: Analysis, ask: Ask | undefined): Promise<Note> {
  const template = templateNote(r);
  if (!ask) return { source: "template", label: "no model configured", text: template };
  try {
    const out = await ask(
      "You write a short engineering change note for a machine shop. Use only the facts given. Keep every serial number and every dimension exactly as written. Under 200 words, plain text.",
      template,
    );
    const rejected = checkDraft(out.text, r);
    if (rejected) return { source: "template", label: out.label, text: template, rejected };
    return { source: "model", label: out.label, text: out.text };
  } catch (e) {
    return { source: "template", label: "model unavailable", text: template, rejected: e instanceof Error ? e.message : String(e) };
  }
}

export function gatewayAsk(visitor: string, base = process.env.LLM_GATEWAY_URL): Ask | undefined {
  if (!base) return undefined;
  return async (system, user) => {
    const res = await fetch(base.replace(/\/$/, "") + "/v1/chat/completions", {
      method: "POST",
      headers: { "content-type": "application/json", "x-visitor-id": visitor },
      body: JSON.stringify({ messages: [{ role: "system", content: system }, { role: "user", content: user }], max_tokens: 600, temperature: 0 }),
      signal: AbortSignal.timeout(25_000),
    });
    if (!res.ok) throw new Error(`model gateway answered ${res.status}`);
    const d = (await res.json()) as { choices: { message: { content: string } }[]; x_label?: string; x_tier?: string };
    return { text: d.choices[0]!.message.content.trim(), label: d.x_label ?? d.x_tier ?? "model" };
  };
}
