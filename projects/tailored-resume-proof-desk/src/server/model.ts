import { checkLine } from '../core/check.ts'
import type { Term } from '../core/score.ts'
import type { ResumeLine } from '../core/types.ts'
import { postingSpelling } from '../core/wording.ts'

export type Chat = (messages: { role: 'system' | 'user' | 'assistant'; content: string }[]) => Promise<{ text: string; label: string }>

export interface Wording {
  text: string
  by: 'model' | 'rules'
  /** Which model answered, or why none did. */
  note: string
  /** What the model wrote that the check refused, with the reasons. */
  refused: { text: string; why: string[] }[]
}

const SYSTEM = `You reword one line of a person's resume for one job posting.
Use only facts in the resume line and in the other lines from the same job. Never add a number, tool, name, title or result.
If the line says "helped", keep that. Keep words such as "about" and "nearly" in front of numbers.
Where the line already names a skill the posting asks for, use the posting's spelling.
One plain sentence, at most 30 words, no full stop. Answer with JSON only: {"text": "..."}`

export const MAX_LINE = 400

/** Speaks the OpenAI chat format, so another service with the same address layout can answer. */
export function gateway(url: string): Chat {
  return async (messages) => {
    const res = await fetch(`${url.replace(/\/$/, '')}/v1/chat/completions`, {
      method: 'POST',
      headers: { 'content-type': 'application/json', ...(process.env.LLM_API_KEY && { authorization: `Bearer ${process.env.LLM_API_KEY}` }) },
      body: JSON.stringify({ messages, max_tokens: 200, ...(process.env.LLM_MODEL && { model: process.env.LLM_MODEL }) }),
      signal: AbortSignal.timeout(Number(process.env.LLM_TIMEOUT_MS ?? 15_000)),
    })
    if (!res.ok) throw new Error(`model answered ${res.status}`)
    const body = (await res.json()) as { choices?: { message?: { content?: string } }[]; x_tier?: string; x_label?: string; model?: string }
    const text = body.choices?.[0]?.message?.content
    if (!text || body.x_tier === 'offline') throw new Error('no model available')
    return { text, label: body.x_label ?? body.model ?? 'language model' }
  }
}

function readAnswer(raw: string): string | null {
  const json = /\{[^{}]*\}/.exec(raw)
  if (!json) return null
  try {
    const { text } = JSON.parse(json[0]) as { text?: unknown }
    if (typeof text !== 'string') return null
    const line = text.replace(/\s+/g, ' ').trim()
    return line && line.length <= MAX_LINE ? line : null
  } catch {
    return null
  }
}

/** Asks the model twice at most. Whatever it writes passes the same check as the person's own words. */
export async function reword(line: ResumeLine, resume: ResumeLine[], posting: string, terms: Term[], chat: Chat | null): Promise<Wording> {
  const rules = (note: string, refused: Wording['refused'] = []): Wording => ({ text: postingSpelling(line.text, terms), by: 'rules', note, refused })
  if (!chat) return rules('No model is connected, so this is your own resume line in the spelling of the posting.')

  const sameJob = resume.filter((l) => l.id !== line.id && l.job !== null && l.job === line.job).map((l) => `- ${l.text}`)
  const messages: Parameters<Chat>[0] = [
    { role: 'system', content: SYSTEM },
    { role: 'user', content: `Resume line: ${line.text}\nOther lines from the same job:\n${sameJob.join('\n') || '- none'}\nThe posting asks for: ${terms.map((t) => t.shown).join(', ')}\nPosting:\n${posting.slice(0, 3000)}` },
  ]
  const refused: Wording['refused'] = []
  for (let attempt = 0; attempt < 2; attempt++) {
    let answer: Awaited<ReturnType<Chat>>
    try {
      answer = await chat(messages)
    } catch {
      return rules('The model did not answer, so this is your own resume line in the spelling of the posting.', refused)
    }
    const text = readAnswer(answer.text)
    const why = text ? checkLine(text, line.id, resume).map((f) => f.message) : ['The answer was not one readable line.']
    if (text && !why.length) return { text, by: 'model', note: answer.label, refused }
    refused.push({ text: text ?? answer.text.slice(0, 200), why })
    messages.push({ role: 'assistant', content: answer.text.slice(0, 1000) }, { role: 'user', content: `Not allowed: ${why.join(' ')} Write it again with only the facts given.` })
  }
  return rules('The check refused what the model wrote, so this is your own resume line in the spelling of the posting.', refused)
}
