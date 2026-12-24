import { diffLines } from './diff'
import { mapOf } from './rehearse'
import type { Change, Input, Report } from './types'

export const changedLines = (before: string, after: string) => diffLines(before, after).filter((l) => l.mark !== ' ')

/** Files of a change that differ from what the partner sent. */
export function edited(change: Change, production = new Map<string, string>()): { name: string; before: string; after: string; added: boolean }[] {
  const received = mapOf(change.received)
  const now = mapOf(change.files)
  return [...new Set([...received.keys(), ...now.keys()])]
    .map((name) => ({ name, before: received.get(name) ?? production.get(name) ?? '', after: now.get(name) ?? '', added: !received.has(name) }))
    .filter((f) => f.before !== f.after)
}

const edits = (change: Change, indent: string, production: Map<string, string>) =>
  edited(change, production).flatMap((f) => [
    `${indent}${f.name}${!f.added ? '' : production.has(f.name) ? ' (not in what you sent; edit the version of today)' : ' (new file)'}`,
    ...changedLines(f.before, f.after).map((l) => `${indent}${l.mark} ${l.text}`),
  ])

/** Undoing goes back one step, not to today: a file shared with an earlier change returns to that change's version. */
function undo(change: Change, released: Change[], production: Map<string, string>): string {
  const at = released.indexOf(change)
  const ships = (c: Change, name: string) => mapOf(c.files).has(name)
  const names = [...mapOf(change.files).keys()]
  const later = released.slice(at + 1).filter((c) => names.some((n) => ships(c, n))).map((c) => c.id).reverse()
  const steps = new Map<string, string[]>()
  for (const n of names) {
    const earlier = released.slice(0, at).filter((c) => ships(c, n)).at(-1)
    const step = earlier ? `put back ${earlier.id}'s version of` : production.has(n) ? "put back today's version of" : 'remove'
    steps.set(step, [...(steps.get(step) ?? []), n])
  }
  const own = [...steps].map(([step, files]) => `${step} ${files.join(', ')}`).join('; ')
  return later.length ? `first undo ${later.join(', then ')}, then ${own}` : own
}

export function releaseNote(input: Input, report: Report): string {
  const production = mapOf(input.production)
  const byId = new Map(input.changes.map((c) => [c.id, c]))
  const released = report.release.map((id) => byId.get(id)!)
  const lines: string[] = []
  if (report.release.length) {
    lines.push('RELEASE TONIGHT, IN THIS ORDER')
    report.release.forEach((id, i) => {
      const c = byId.get(id)!
      lines.push(`${i + 1}. ${id} ${c.title}`)
      const needs = report.verdicts.find((v) => v.id === id)?.needs ?? []
      if (needs.length) lines.push(`   Only safe together with ${needs.join(', ')}.`)
      if (edited(c).length) lines.push('   Only with these edits to the files you sent:', ...edits(c, '   ', production))
      lines.push(`   To undo: ${undo(c, released, production) || 'nothing to put back'}.`)
    })
    lines.push(`Rehearsed with ${report.advice.arrived} order${report.advice.arrived === 1 ? '' : 's'}: ${report.advice.sent} reach the warehouse, ${report.advice.asked ? `${report.advice.asked} are held as asked, ` : ''}${report.advice.stopped} stop by mistake.`)
  } else lines.push('RELEASE NOTHING TONIGHT')
  const held = report.verdicts.filter((v) => v.kind !== 'release')
  if (held.length) lines.push('', 'NOT TONIGHT')
  for (const v of held) {
    lines.push(`- ${v.id} ${byId.get(v.id)!.title}`)
    for (const f of v.findings) {
      lines.push(`  ${f.text}`)
      if (f.orders.length) lines.push(`  Orders: ${f.orders.slice(0, 5).map((o) => o.id).join(', ')}${f.orders.length > 5 ? ` and ${f.orders.length - 5} more` : ''}`)
    }
    if (v.correction) lines.push(`  What would pass: ${v.correction.explains.join(' ')}`)
  }
  return lines.join('\n')
}
