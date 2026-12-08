import { Finding } from "./types";

export interface ModelAnswer { text: string; tier: string; label: string }
export type Ask = (system: string, prompt: string) => Promise<ModelAnswer>;
export const MAX_TOKENS = 60;

export const SYSTEM = "You write one short plain sentence for a building designer, telling them what a plan reviewer found. Use the element name and both numbers exactly as given and no other numbers. Do not add advice.";

export function gatewayAsk(visitor: string, base = process.env.LLM_GATEWAY_URL): Ask | undefined {
  if (!base) return undefined;
  return async (system, prompt) => {
    let res: Response | undefined;
    for (let attempt = 0; attempt < 6; attempt++) {
      res = await fetch(base.replace(/\/$/, "") + "/v1/chat/completions", {
        method: "POST",
        headers: { "content-type": "application/json", "x-visitor-id": visitor },
        body: JSON.stringify({ messages: [{ role: "system", content: system }, { role: "user", content: prompt }], max_tokens: MAX_TOKENS, temperature: 0 }),
        signal: AbortSignal.timeout(70_000),
      });
      if (res.status !== 429) break;
      const body = (await res.json().catch(() => ({}))) as { error?: { retryable?: boolean } };
      if (!body.error?.retryable) throw new Error("model allowance used up for now");
      await new Promise((r) => setTimeout(r, Math.min(12, Number(res!.headers.get("retry-after") ?? 10)) * 1000));
    }
    if (!res || res.status === 429) throw new Error("the model lane is busy");
    if (!res.ok) throw new Error(`gateway answered ${res.status}`);
    const d = (await res.json()) as { choices: { message: { content: string } }[]; x_tier?: string; x_label?: string };
    return { text: d.choices[0].message.content.trim(), tier: d.x_tier ?? "unknown", label: d.x_label ?? "" };
  };
}

export const fmtValue = (n: number, unit: string) => (unit === "slope" ? `1:${+(1 / n).toFixed(1)}` : String(+n.toFixed(2)));

export function factsPrompt(f: Finding): string {
  const verdict = f.verdict === "judgment" ? "within measuring tolerance of the limit; a human reviewer decides" : "does not comply";
  return `Rule: ${f.text.split(",")[0]}. Element: ${f.element}. Measured: ${fmtValue(f.measured, f.unit)} ${f.unit === "slope" ? "" : f.unit}. Required: ${f.op === "min" ? "at least" : "at most"} ${fmtValue(f.required, f.unit)} ${f.unit === "slope" ? "" : f.unit}. Result: ${verdict}.`;
}

/** A model sentence is used only if it states the measured and required numbers and invents none. */
export function groundingProblem(text: string, f: Finding): string | null {
  if (!text || text.length > 300) return "empty or too long";
  const nums = (s: string) => (s.match(/\d+(?:\.\d+)?/g) ?? []).map(Number);
  const said = nums(text);
  const need = [...nums(fmtValue(f.measured, f.unit)), ...nums(fmtValue(f.required, f.unit))];
  const allowed = new Set([...need, ...nums(f.element)]);
  for (const n of need) if (!said.includes(n)) return `missing the number ${n}`;
  const stray = said.find((n) => !allowed.has(n));
  return stray === undefined ? null : `invented the number ${stray}`;
}

export function templateComment(f: Finding): string {
  return `${f.text}. Revise ${f.sheet} to meet ${f.clause}.`;
}
