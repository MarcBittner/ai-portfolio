import { WEEKS, type Person, type Program, type Step } from './rules'

export interface Draft { text: string; source: 'model' | 'template'; note: string }
export const nice = (iso: string, shift = 0) => {
  const d = new Date(iso + 'T12:00:00Z')
  d.setUTCDate(d.getUTCDate() + shift)
  return d.toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long', timeZone: 'UTC' })
}
export const windowEnd = (send: string) => nice(send, WEEKS * 7)
/** The last working day before the message goes out. Public holidays are not known here. */
export const answerBy = (send: string) => {
  const day = new Date(send + 'T12:00:00Z').getUTCDay()
  return nice(send, day === 1 ? -3 : day === 0 ? -2 : -1)
}
const list = (names: string[]) => (names.length < 2 ? names.join('') : names.slice(0, -1).join(', ') + ' and ' + names.at(-1))

/** Asks for a text with gaps. The server is told the kind, the dates and the hours; names and questions are filled in here. */
export async function draft(prog: Program, what: Step | { kind: 'held'; dept: string; reason: string }): Promise<Draft> {
  const who = (id: string): Person => prog.people.find(p => p.id === id)!
  const gaps: Record<string, string> = {}
  let hours: number | null = null, changed = false
  if (what.kind === 'catchUp') { gaps.people = list(what.persons.map(p => who(p).name)); gaps.team = list(what.depts) } else gaps.team = what.dept
  if ('person' in what) { gaps.person = who(what.person).name; hours = who(what.person).agreed }
  if (what.kind === 'borrow') gaps.lender = what.from
  if (what.kind === 'held') gaps.reason = what.reason
  if (what.kind === 'question') gaps.question = prog.depts.find(d => d.name === what.dept)!.question!.text
  if (what.kind === 'signOff') changed = prog.depts.find(d => d.name === what.dept)!.signOff === 'changed'
  const r = await fetch('api/draft', {
    method: 'POST', headers: { 'content-type': 'application/json' }, signal: AbortSignal.timeout(45000),
    body: JSON.stringify({ kind: what.kind, hours, changed, by: answerBy(prog.send), send: nice(prog.send), until: windowEnd(prog.send) })
  })
  if (!r.ok) throw new Error()
  const d: Draft = await r.json()
  return { ...d, text: d.text.replace(/\{(\w+)\}/g, (all, k: string) => gaps[k] ?? all) }
}
