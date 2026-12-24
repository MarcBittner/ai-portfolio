import type { Passage } from './core/data.ts';

const SYSTEM =
  'Eres un asistente interno. Responde en español, en una o dos frases, usando solo el texto de la fuente. No añadas datos, cifras ni consejos.';

export const digits = (s: string) => (s.replace(/(\d)[.\s](?=\d{3}\b)/g, '$1').match(/\d+(,\d+)?/g) ?? []);

export function grounded(answer: string, source: string): boolean {
  const known = new Set(digits(source));
  return digits(answer).every((n) => known.has(n));
}

export interface Written { text: string; origin: string; }

export async function write(question: string, source: Passage, visitor: string): Promise<Written> {
  const quoted: Written = { text: source.text, origin: 'Cita literal de la fuente (sin modelo).' };
  const base = process.env.LLM_GATEWAY_URL;
  if (!base) return quoted;
  try {
    const res = await fetch(`${base.replace(/\/$/, '')}/v1/chat/completions`, {
      method: 'POST',
      headers: { 'content-type': 'application/json', 'x-visitor-id': visitor },
      body: JSON.stringify({
        messages: [
          { role: 'system', content: SYSTEM },
          { role: 'user', content: `Fuente: ${source.text}\n\nPregunta: ${question}` },
        ],
        max_tokens: 120,
      }),
      signal: AbortSignal.timeout(25_000),
    });
    if (!res.ok) return quoted;
    const data = (await res.json()) as { choices?: { message?: { content?: string } }[]; x_tier?: string; model?: string };
    const text = data.choices?.[0]?.message?.content?.trim();
    if (!text || data.x_tier === 'offline') return quoted;
    if (!grounded(text, source.text))
      return { text: source.text, origin: 'El modelo escribió una cifra que no está en la fuente: se muestra la cita literal.' };
    const size = data.x_tier === 'fallback' ? 'modelo pequeño de reserva' : 'modelo';
    return { text, origin: `Redactado por un ${size} (${data.model ?? 'sin nombre'}) a partir de la fuente.` };
  } catch {
    return quoted;
  }
}
