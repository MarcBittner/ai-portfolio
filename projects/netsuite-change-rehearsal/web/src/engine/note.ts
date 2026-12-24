import { diffLines } from './diff'
import { mapOf } from './rehearse'
import type { Change, Input, Report, SourceFile } from './types'

export const changedLines = (before: string, after: string) => diffLines(before, after).filter((l) => l.mark !== ' ')

/** Files of a change that differ from what the partner sent. */
export function edited(change: Change): { name: string; before: string; after: string }[] {
  const received = mapOf(change.received)
  const now = mapOf(change.files)
  return [...new Set([...received.keys(), ...now.keys()])]
    .map((name) => ({ name, before: received.get(name) ?? '', after: now.get(name) ?? '' }))
    .filter((f) => f.before !== f.after)
}

const edits = (change: Change, indent: string) =>
  edited(change).flatMap((f) => [
    `${indent}${f.name}`,
    ...changedLines(f.before, f.after).map((l) => `${indent}${l.mark} ${l.text}`),
  ])

function undo(files: SourceFile[], production: Map<string, string>): string {
  const names = [...mapOf(files).keys()]
  const old = names.filter((n) => production.has(n))
  const fresh = names.filter((n) => !production.has(n))
  return [old.length && `put back today's version of ${old.join(', ')}`, fresh.length && `remove ${fresh.join(', ')}`]
    .filter(Boolean)
    .join('; ')
}

export function releaseNote(input: Input, report: Report): string {
  const production = mapOf(input.production)
  const byId = new Map(input.changes.map((c) => [c.id, c]))
  const lines: string[] = []
  if (report.release.length) {
    lines.push('RELEASE TONIGHT, IN THIS ORDER')
    report.release.forEach((id, i) => {
      const c = byId.get(id)!
      lines.push(`${i + 1}. ${id} ${c.title}`)
      if (edited(c).length) lines.push('   Only with these edits to the files you sent:', ...edits(c, '   '))
      lines.push(`   To undo: ${undo(c.files, production) || 'nothing to put back'}.`)
    })
    lines.push(`Rehearsed with ${report.advice.arrived} order${report.advice.arrived === 1 ? '' : 's'}: ${report.advice.sent} reach the warehouse, ${report.advice.stopped} stop by mistake.`)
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
