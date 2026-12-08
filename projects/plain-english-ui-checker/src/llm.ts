import { Action, El } from './types';

export interface LlmPick {
  ref: number | null;
  tier: string;
  label: string;
  error?: string;
}

export function llmAvailable(): boolean {
  return !!process.env.LLM_GATEWAY_URL;
}

const SYSTEM =
  'You drive a web page for a test. Reply with ONLY a JSON object {"ref": <number>} choosing the single element that performs the step, or {"ref": null} if none fits. No prose.';

export function buildPrompt(a: Action, els: El[]): string {
  const list = els
    .map((e) => `${e.ref}: ${e.role} "${e.name}"${e.context ? ` in "${e.context}"` : ''}${e.collapsed ? ' (collapsed menu toggle)' : ''}`)
    .join('\n');
  return `Step: ${a.clause}\nWanted control: ${a.want === 'textbox' ? 'text box' : a.want === 'submit' ? 'submit button' : 'button or link'}\nElements:\n${list}`;
}

export function parsePick(text: string, els: El[], a: Action): number | null {
  const m = text.match(/\{[^{}]*\}/);
  if (!m) return null;
  try {
    const ref = (JSON.parse(m[0]) as { ref: unknown }).ref;
    if (typeof ref !== 'number') return null;
    const el = els.find((e) => e.ref === ref);
    if (!el) return null;
    if (a.want === 'textbox' ? el.role !== 'textbox' : el.role === 'textbox') return null;
    return ref;
  } catch {
    return null;
  }
}

export async function llmChoose(a: Action, els: El[], visitor: string): Promise<LlmPick> {
  const base = process.env.LLM_GATEWAY_URL!.replace(/\/$/, '');
  try {
    const r = await fetch(`${base}/v1/chat/completions`, {
      method: 'POST',
      headers: { 'content-type': 'application/json', 'x-visitor-id': visitor },
      body: JSON.stringify({ messages: [{ role: 'system', content: SYSTEM }, { role: 'user', content: buildPrompt(a, els) }], max_tokens: 60 }),
      signal: AbortSignal.timeout(45000),
    });
    if (r.status === 429) return { ref: null, tier: 'limited', label: 'visitor limit reached', error: 'rate limited' };
    if (!r.ok) return { ref: null, tier: 'error', label: `gateway ${r.status}`, error: `HTTP ${r.status}` };
    const d = (await r.json()) as { choices: { message: { content: string } }[]; x_tier?: string; x_label?: string };
    return { ref: parsePick(d.choices[0].message.content, els, a), tier: d.x_tier ?? 'unknown', label: d.x_label ?? '' };
  } catch (e) {
    return { ref: null, tier: 'error', label: 'gateway unreachable', error: String(e) };
  }
}
