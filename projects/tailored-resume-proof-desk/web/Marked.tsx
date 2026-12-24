import type { Finding } from '../src/core/types.ts'

/** A line with the words nobody can back up underlined, the way a proofreader would. */
export function Marked({ text, findings }: { text: string; findings: Finding[] }) {
  const parts = []
  let at = 0
  for (const f of findings) {
    parts.push(text.slice(at, f.start), <mark key={f.start}>{text.slice(f.start, f.end)}</mark>)
    at = f.end
  }
  return <>{parts}{text.slice(at)}</>
}

export function Reasons({ findings }: { findings: Finding[] }) {
  return (
    <ul className="reasons">
      {findings.map((f) => <li key={`${f.start}${f.code}`}>{f.message}</li>)}
    </ul>
  )
}
