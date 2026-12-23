import type { Finding, Note, Sentence } from '../types';
import { MODE_RULE } from '../types';
import { check } from './checks';

export type Chat = (system: string, prompt: string, visitor: string) => Promise<{ text: string; label: string }>;

export const gateway: Chat = async (system, prompt, visitor) => {
  const base = process.env.LLM_GATEWAY_URL;
  if (!base) throw new Error('no model configured');
  const res = await fetch(`${base.replace(/\/$/, '')}/v1/chat/completions`, {
    method: 'POST',
    headers: { 'content-type': 'application/json', 'x-visitor-id': visitor, 'user-agent': 'flagged-note-triage' },
    body: JSON.stringify({ messages: [{ role: 'system', content: system }, { role: 'user', content: prompt }], max_tokens: 80 }),
    signal: AbortSignal.timeout(25_000)
  });
  if (!res.ok) throw new Error(`model ${res.status}`);
  const body = await res.json();
  if (body.x_tier === 'offline') throw new Error('no model available');
  return { text: String(body.choices[0].message.content), label: body.x_label || body.x_tier || 'language model' };
};

/** The correction code can make without a model: it only copies what was said. */
export function ruleFix(note: Note, f: Finding): Sentence {
  const said = f.turn === null ? '' : note.transcript[f.turn].text;
  if (f.mode === 'followup') {
    const order = f.why.match(/ordered (.+?)\. The Plan/)![1];
    return { section: 'Plan', text: `Order placed in visit: ${order}.` };
  }
  const s = note.sentences[f.sentence];
  if (f.mode === 'dose') {
    const dose = [...said.matchAll(/\d+(?:\.\d+)?\s?(?:mg|mcg)\b/gi)].at(-1)![0];
    return { ...s, text: s.text.replace(/\d+(?:\.\d+)?\s?(?:mg|mcg)\b/i, dose) };
  }
  if (f.mode === 'side') return { ...s, text: s.text.replace(/\b(left|right)\b/i, (m) => (m.toLowerCase() === 'left' ? 'right' : 'left')) };
  if (f.mode === 'negation') return { ...s, text: s.text.replace(/^(denies|no) /i, 'Reports ') };
  return { ...s, text: 'Not examined at this visit.' };
}

function apply(sentences: Sentence[], f: Finding, next: Sentence): Sentence[] {
  if (f.sentence < 0) return [...sentences, next];
  return sentences.map((s, i) => (i === f.sentence ? next : s));
}

/** A model draft is kept only when it passes every check and states the same facts as the rule correction. */
export function acceptable(note: Note, f: Finding, draft: string): string {
  const expected = ruleFix(note, f);
  if (!draft || draft.length > 160 || draft.includes('\n')) return 'Model reply was not a single short sentence';
  if (/\b(write|rewrite|sentence|corrected)\b/i.test(draft)) return 'Model reply repeated its instructions';
  const facts = expected.text.toLowerCase().match(/\d+(?:\.\d+)? ?(?:mg|mcg)|\b(left|right)\b|not examined|ophthalmology|cardiology|echocardiogram|x-ray|a1c|lipid panel|physical therapy|chest tightness/g) ?? [];
  const low = draft.toLowerCase();
  const missing = facts.filter((x) => !low.includes(x));
  if (missing.length) return `Model draft left out "${missing.join(', ')}"`;
  if (/\bdenies\b|\bno chest\b/i.test(draft) && f.mode === 'negation') return 'Model draft still denied the symptom';
  const next = { section: expected.section, text: draft };
  if (check(apply(note.sentences, f, next), note.transcript, [f.mode]).length) return 'Model draft failed the check again';
  return '';
}

export async function rewrite(note: Note, f: Finding, visitor: string, chat: Chat = gateway) {
  const expected = ruleFix(note, f);
  const system = `You correct one sentence of a clinical note. Rule: ${MODE_RULE[f.mode]} Reply with the corrected sentence only.`;
  const prompt = [
    `Problem: ${f.why}`,
    f.turn === null ? 'No exam was performed at this visit.' : `Said in the visit: ${note.transcript[f.turn].text}`,
    f.sentence < 0 ? `Write one new ${expected.section} sentence.` : `Sentence: ${note.sentences[f.sentence].text}`
  ].join('\n');
  let reason = 'Model unavailable';
  try {
    const out = await chat(system, prompt, visitor);
    const draft = out.text.trim().replace(/^["']|["']$/g, '');
    reason = acceptable(note, f, draft);
    if (!reason) {
      return { sentences: apply(note.sentences, f, { section: expected.section, text: draft }), source: out.label, checked: 'Passed the check and states what was said' };
    }
  } catch {
    reason = 'Model unavailable';
  }
  return { sentences: apply(note.sentences, f, expected), source: 'Rule correction (no model text used)', checked: reason };
}
