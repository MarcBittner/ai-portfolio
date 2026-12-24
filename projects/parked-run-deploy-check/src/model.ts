import type { Fields } from './tools';

export interface Written { text: string; by: 'model' | 'rules' | 'sample'; note: string; tokensIn: number; tokensOut: number }
export type Writer = (input: Fields) => Promise<Written>;

const numbers = (s: string) => (s.match(/\d+(?:[.,]\d+)*/g) ?? []).map((n) => n.replace(/,/g, '').replace(/\.0+$/, ''));

/** Why a text may not be used, or '' when it may. */
export function problem(text: string, input: Fields): string {
  if (!text) return 'the answer was empty';
  if (text.length > 500) return 'the answer was longer than 500 characters';
  const missing = (input.must_include as string[]).filter((m) => !text.includes(m));
  if (missing.length) return `the answer left out ${missing.join(', ')}`;
  const known = new Set(numbers(JSON.stringify([input.with, input.must_include])));
  const invented = numbers(text).filter((n) => !known.has(n));
  if (invented.length) return `the answer has a number that is not in its input: ${invented[0]}`;
  return '';
}

export const rules = (input: Fields, note: string): Written =>
  ({ text: String(input.fallback), by: 'rules', note, tokensIn: 0, tokensOut: 0 });

let hour = 0, calls = 0;

export const writer: Writer = async (input) => {
  const base = process.env.LLM_GATEWAY_URL;
  if (!base) return rules(input, 'No model is connected, so the fallback text of the workflow was used.');
  const now = Math.floor(Date.now() / 3_600_000);
  if (now !== hour) { hour = now; calls = 0; }
  if (++calls > 200) return rules(input, 'The hourly limit of model calls is reached, so the fallback text was used.');
  const facts = Object.entries(input.with as Fields).map(([k, v]) => `${k}: ${v}`).join('\n');
  const must = (input.must_include as string[]).join(', ');
  try {
    const res = await fetch(`${base.replace(/\/$/, '')}/v1/chat/completions`, {
      method: 'POST',
      signal: AbortSignal.timeout(20_000),
      headers: { 'content-type': 'application/json', ...(process.env.LLM_API_KEY ? { authorization: `Bearer ${process.env.LLM_API_KEY}` } : {}) },
      body: JSON.stringify({
        ...(process.env.LLM_MODEL ? { model: process.env.LLM_MODEL } : {}),
        max_tokens: 160,
        messages: [
          { role: 'system', content: 'You write one short text for a business workflow. Use only the facts given. Add no numbers, dates or promises. Answer with the text alone.' },
          { role: 'user', content: `${input.prompt}\n\nFacts:\n${facts}\n\nThese must appear exactly as written: ${must}` },
        ],
      }),
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const d = await res.json() as any;
    if (d.x_tier === 'offline') throw new Error('offline');
    const text = String(d.choices?.[0]?.message?.content ?? '').trim();
    const usage = { tokensIn: Math.trunc(Number(d.usage?.prompt_tokens)) || 0, tokensOut: Math.trunc(Number(d.usage?.completion_tokens)) || 0 };
    const why = problem(text, input);
    if (why) return { ...rules(input, `The model answered, but ${why}. The fallback text was used.`), ...usage };
    return { text, by: 'model', note: 'Written by the model. It names what it must and has no number of its own.', ...usage };
  } catch {
    return rules(input, 'The model did not answer, so the fallback text of the workflow was used.');
  }
};

/** Sample runs start with recorded texts, so that opening the page costs no model calls. */
export const sampleWriter: Writer = async (input) =>
  ({ text: String(input.fallback), by: 'sample', note: 'Sample text with an invented token count.', tokensIn: 412, tokensOut: 38 });
