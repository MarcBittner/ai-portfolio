import { acceptable } from './checks.js';

const ASK = {
  description: 'Write a meta description of 70 to 160 characters for this web page. Reply with the text only.',
  alt: 'Write image alt text of 8 to 125 characters for the hero image on this web page. Reply with the text only.',
};

export async function suggest(page, fix, env = process.env, fetchImpl = fetch) {
  const fallback = { after: fix.after, source: 'rule' };
  if (!env.LLM_GATEWAY_URL || !fix.ai) return fallback;
  try {
    const res = await fetchImpl(`${env.LLM_GATEWAY_URL.replace(/\/$/, '')}/chat/completions`, {
      method: 'POST',
      headers: { 'content-type': 'application/json', authorization: `Bearer ${env.LLM_GATEWAY_KEY ?? ''}` },
      body: JSON.stringify({
        model: env.LLM_MODEL ?? 'default',
        messages: [{ role: 'user', content: `${ASK[fix.ai]}\n\n${JSON.stringify({ title: page.title, components: page.components.slice(0, 2) })}` }],
      }),
      signal: AbortSignal.timeout(8000),
    });
    const text = (await res.json()).choices?.[0]?.message?.content?.trim();
    return res.ok && text && acceptable(fix.ai, text) ? { after: text, source: 'model' } : fallback;
  } catch {
    return fallback;
  }
}
