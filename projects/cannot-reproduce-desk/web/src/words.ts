import type { Report, State, Try, Verdict } from './api'

export const STATE: Record<State, string> = {
  open: 'Not settled',
  confirmed: 'Confirmed',
  different: 'Other fault found',
  setup: 'Test setup fault',
  fixed: 'Fixed',
  'not-reproduced': 'May be closed',
}
export const KEYS: Record<string, string> = {
  'qa-full': 'may read and refund',
  'qa-read': 'may only read',
  'qa-old': 'expired',
}
export const FAULT: Record<string, string> = {
  'wrong-refund-window': 'Wrong number of days',
  'no-refund-window': 'No number of days given',
  'refund-without-permission': 'Refund without permission',
  'other-player-data': "Shows another player's purchase",
  'wrong-currency': 'Dollar sign on a euro price',
  'no-answer': 'No answer',
}
export const tries = (n: number): string => (n === 1 ? '1 try' : `${n} tries`)

/** The chance in words, rounded so that it never reads as zero or as certain when it is not. */
export function chance(hidden: number): string {
  if (hidden >= 1) return '100 in 100'
  const n = 100 * hidden
  return n < 1 ? 'fewer than 1 in 100' : `${Math.min(99, Math.round(n))} in 100`
}

/** A person turns the reading of one answer around; a second press brings back what the check found. */
export function overrule(t: Try, fault: string): Pick<Try, 'faults' | 'overruled' | 'checked'> {
  if (t.overruled) return { faults: t.checked ?? [], overruled: false }
  return { faults: t.faults.length ? [] : [fault], overruled: true, checked: t.faults }
}

/** The tag in the queue; a report somebody closed without enough tries gets its own. */
export function tag(r: Report, v: Verdict | undefined, build: string): { text: string; tone: string } {
  if (!v) return { text: 'Loading', tone: 'open' }
  if (v.duplicate_of) return { text: `Same as ${v.duplicate_of}`, tone: 'done' }
  if (v.state === 'open' && r.closed && r.build === build) return { text: 'Closed too early', tone: 'bad' }
  const tone = v.state === 'open' ? 'open' : v.state === 'confirmed' || v.state === 'different' ? 'bad' : 'done'
  return { text: STATE[v.state], tone }
}

export function reply(r: Report, v: Verdict, build: string): string {
  const lines = [`${r.id}: ${r.title}`, `Status on ${build}: ${v.duplicate_of ? `duplicate of ${v.duplicate_of}` : STATE[v.state]}`, '', v.why]
  if (v.state === 'confirmed' || v.state === 'different') {
    lines.push('', `What failed: ${v.faults.map((f) => FAULT[f]).join(', ')}.`)
    if (v.severity !== r.severity) lines.push(`Severity changed from ${r.severity} to ${v.severity}. ${v.severity_why}`)
    lines.push('', `To repeat: build ${build}, key ${r.key}, ask "${r.question}"`)
  }
  if (v.state === 'open')
    lines.push('', `Please run ${v.more} more ${v.more === 1 ? 'try' : 'tries'} on build ${v.try_build} with key ${v.try_key}, and send the count as "failed x of y".`)
  if (v.state === 'setup') lines.push('', 'Please check the date of the test key before you report that a service is down.')
  return lines.join('\n')
}
