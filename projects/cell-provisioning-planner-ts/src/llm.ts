import type { Rec } from "./model.js";

const SYSTEM = "You are a platform engineer writing a short note for the on-call channel about an infrastructure change. In at most two short sentences, in plain words, say what the problem or plan is and what the fix or next step is. Use only the facts given. Do not add numbers that are not in the facts.";

export interface Explanation {
  text: string;
  tier: string;
  label: string;
  grounded: boolean;
}

const numbers = (s: string): Set<string> => new Set(s.match(/\d+/g) ?? []);

export function grounded(reply: string, facts: string): boolean {
  const allowed = numbers(facts);
  return reply.trim().length > 0 && reply.length <= 600 && [...numbers(reply)].every((n) => allowed.has(n));
}

export function findingFacts(f: Rec): [string, string] {
  return [
    `Problem: ${f.title}. Cells: ${f.cells.join(", ")}. Detail: ${f.evidence[0].text}. Fix: ${f.fix.summary}.`,
    `${f.title}. ${f.evidence[0].text}. Proposed: ${f.fix.summary}.`,
  ];
}

export function planFacts(rev: Rec): [string, string] {
  const req: Rec[] = rev.requested.waves;
  const prop: Rec[] = rev.proposed.waves;
  const big = Math.max(0, ...req.map((w) => w.traffic));
  const pbig = Math.max(0, ...prop.map((w) => w.traffic));
  const n = rev.findings.length;
  const opsN = (rev.cells as Rec[]).reduce((a, c) => a + c.ops.length, 0);
  const facts = `Change set ${rev.title}. ${rev.cells.length} of ${rev.fleet_cells} cells change, ${opsN} operations. Requested rollout: ${req.length} waves, largest ${big}% of traffic. ${n} findings. Proposed rollout: ${prop.length} waves, largest ${pbig}% of traffic, ${rev.proposed.findings_left.length} findings left. Approval is required before apply.`;
  const template = `${rev.cells.length} of ${rev.fleet_cells} cells change. The requested rollout has ${req.length} waves with up to ${big}% of traffic in one; ${n} safety finding(s) were raised. The proposed rollout has ${prop.length} waves, largest ${pbig}% of traffic, and still needs approval before apply.`;
  return [facts, template];
}

async function gateway(url: string, prompt: string, visitor: string, maxTokens: number): Promise<Response> {
  return fetch(`${url.replace(/\/$/, "")}/v1/chat/completions`, {
    method: "POST",
    headers: { "content-type": "application/json", "x-visitor-id": visitor },
    body: JSON.stringify({ messages: [{ role: "system", content: SYSTEM }, { role: "user", content: prompt }], max_tokens: maxTokens }),
    signal: AbortSignal.timeout(40_000),
  });
}

export async function explain(facts: string, template: string, visitor = "", maxTokens = 70): Promise<Explanation> {
  const url = process.env.LLM_GATEWAY_URL;
  if (!url) return { text: template, tier: "offline", label: "deterministic template (no gateway configured)", grounded: true };
  let res: Response;
  try {
    res = await gateway(url, facts, visitor, maxTokens);
    if (res.status === 429) {
      const body: any = await res.clone().json().catch(() => null);
      if (body?.error?.retryable ?? body?.retryable) {
        await new Promise((r) => setTimeout(r, Math.min(Number(res.headers.get("retry-after")) || 10, 12) * 1000));
        res = await gateway(url, facts, visitor, maxTokens);
      }
    }
  } catch {
    return { text: template, tier: "offline", label: "gateway unreachable: deterministic template", grounded: true };
  }
  if (!res.ok) return { text: template, tier: "offline", label: `gateway busy or limited (HTTP ${res.status}): deterministic template`, grounded: true };
  let body: any;
  try {
    body = await res.json();
  } catch {
    return { text: template, tier: "offline", label: "gateway unreachable: deterministic template", grounded: true };
  }
  const text = String(body?.choices?.[0]?.message?.content ?? "").trim();
  const tier = String(body?.x_tier ?? "");
  const label = String(body?.x_label ?? "");
  if (tier === "offline" || !text) return { text: template, tier: "offline", label: label || "gateway offline tier: deterministic template", grounded: true };
  if (!grounded(text, facts)) return { text: template, tier, label: `${label}: reply rejected (stated a number not in the facts), template shown`, grounded: false };
  return { text, tier, label, grounded: true };
}
