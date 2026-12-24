export interface DiffLine {
  mark: ' ' | '-' | '+'
  text: string
}

export function diffLines(before: string, after: string): DiffLine[] {
  const a = before === '' ? [] : before.split('\n')
  const b = after === '' ? [] : after.split('\n')
  // The LCS table would freeze the page on very long files, so those show as one replaced block.
  if (a.length * b.length > 4_000_000)
    return [...a.map((text) => ({ mark: '-' as const, text })), ...b.map((text) => ({ mark: '+' as const, text }))]
  const lcs = Array.from({ length: a.length + 1 }, () => new Uint32Array(b.length + 1))
  for (let i = a.length - 1; i >= 0; i--)
    for (let j = b.length - 1; j >= 0; j--)
      lcs[i][j] = a[i] === b[j] ? lcs[i + 1][j + 1] + 1 : Math.max(lcs[i + 1][j], lcs[i][j + 1])
  const out: DiffLine[] = []
  let i = 0
  let j = 0
  while (i < a.length || j < b.length) {
    if (i < a.length && j < b.length && a[i] === b[j]) {
      out.push({ mark: ' ', text: a[i++] })
      j++
    } else if (i < a.length && (j === b.length || lcs[i + 1][j] >= lcs[i][j + 1])) out.push({ mark: '-', text: a[i++] })
    else out.push({ mark: '+', text: b[j++] })
  }
  return out
}

interface Hunk {
  start: number
  end: number
  lines: string[]
}

function hunks(base: string, next: string): Hunk[] {
  const out: Hunk[] = []
  let at = 0
  let open: Hunk | null = null
  for (const line of diffLines(base, next)) {
    if (line.mark === ' ') {
      open = null
      at++
      continue
    }
    if (!open) out.push((open = { start: at, end: at, lines: [] }))
    if (line.mark === '-') open.end = ++at
    else open.lines.push(line.text)
  }
  return out
}

/** Three-way merge by line. Null when both sides edit the same or touching lines differently. */
export function merge3(base: string, ours: string, theirs: string): string | null {
  if (ours === theirs) return ours
  const mine = hunks(base, ours)
  const other = hunks(base, theirs)
  const all = [...mine]
  for (const h of other) {
    const clash = mine.find((m) => m.start <= h.end && h.start <= m.end)
    if (!clash) all.push(h)
    else if (clash.start !== h.start || clash.end !== h.end || clash.lines.join('\n') !== h.lines.join('\n')) return null
  }
  const lines = base === '' ? [] : base.split('\n')
  for (const h of all.sort((x, y) => y.start - x.start)) lines.splice(h.start, h.end - h.start, ...h.lines)
  return lines.join('\n')
}
