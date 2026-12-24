export interface Case {
  old: { name: string; ip: string }
  new: { name: string; ip: string }
  domain: string
  start: string
  off: string
  hand_days: number
  takes_address: boolean
  marks: Record<string, string>
  files: Record<string, string>
  later: Record<string, string>
  later_on: string | null
}
export interface Finding {
  key: string
  source: string
  place: string
  value: string
  how: 'name' | 'address' | 'alias' | 'role'
  breaks: string
  level: 'stops' | 'weaker' | 'cleanup'
  wait: number
  wait_why: string
  by_hand: boolean
  new: string
  change: string
  check: string
  undo: string
  follows: string
}
export interface Item {
  finding: Finding
  state: 'open' | 'denied' | 'waiting' | 'clear' | 'kept'
  why: string
  changed: string | null
  ready: string
  change_by: string
  blocks: boolean
  new_in_later: boolean
}
export interface Verdict {
  answer: 'yes' | 'no' | 'unsure'
  items: Item[]
  earliest: string
  held_by: string | null
  gaps: string[]
  warnings: string[]
  errors: Record<string, string>
  aliases: Record<string, string>
}
export interface Sample {
  case: Case
  after: { later: Record<string, string>; later_on: string }
  sources: Record<string, string>
  blind: { what: string; command: string }[]
}

async function call(path: string, body?: unknown): Promise<Response> {
  let r: Response
  try {
    r = await fetch(path, body === undefined ? {} : {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
    })
  } catch {
    throw new Error('The server did not answer. Your entries are still here.')
  }
  if (!r.ok) {
    const told = await r.json().catch(() => null)
    throw new Error(told?.error ?? `The server answered with ${r.status}.`)
  }
  return r
}

export const getSample = async (): Promise<Sample> => (await call('/api/sample')).json()
export const check = async (c: Case): Promise<Verdict> => (await call('/api/check', c)).json()
export const plan = async (c: Case): Promise<Blob> => (await call('/api/plan', c)).blob()

/** Shared secrets have no use here, so they are blanked before a file leaves the browser. */
export function redact(text: string): string {
  return text
    .replace(/(<((?:\w+:)?\w*(?:Secret|Password|cpassword)\w*)(?:\s[^>]*)?>)[^<]*(<\/\2>)/gi, '$1removed$3')
    .replace(/(\bcpassword=")[^"]*"/gi, '$1removed"')
    // A private key runs over many lines inside one pair of quotes.
    .replace(/^([ \t]*set[ \t]+\S*(?:secret|passw|psk|key|token|community)\S*[ \t]+)(?:"[^"]*"|.+)[^\n]*$/gim, '$1removed')
}

/** Windows tools write UTF-16 as often as UTF-8. */
export function decode(bytes: Uint8Array): string {
  if (bytes[0] === 0xff && bytes[1] === 0xfe) return new TextDecoder('utf-16le').decode(bytes)
  if (bytes[0] === 0xfe && bytes[1] === 0xff) return new TextDecoder('utf-16be').decode(bytes)
  if (bytes.length > 3 && bytes[1] === 0 && bytes[3] === 0) return new TextDecoder('utf-16le').decode(bytes)
  return new TextDecoder().decode(bytes)
}
