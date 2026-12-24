import { merge3 } from './diff'
import { fileKey } from './setup'
import type { Change, Correction, Finding, SourceFile } from './types'

export type Correct = Correction

const bare = (formula: string) => formula.trim()

/** Drafts a correction from the finding, the production file and the request. The caller rehearses it before it is shown. */
export function corrections(change: Change, inPlay: Change[], production: Map<string, string>, findings: Finding[]): Correct | undefined {
  let target = change
  const files = () => new Map(target.files.map((f): [string, SourceFile] => [fileKey(f), f]))
  const changed = new Set<string>()
  const explains: string[] = []
  const put = (key: string, text: string, why: string) => {
    const own = files()
    own.set(key, { name: own.get(key)?.name ?? key, text })
    target = { ...target, files: [...own.values()] }
    changed.add(key)
    if (!explains.includes(why)) explains.push(why)
  }

  const over = findings.find((f) => f.kind === 'overwritten')
  if (over) {
    const key = over.file
    const shippers = inPlay.filter((c) => c.files.some((f) => fileKey(f) === key))
    target = shippers.at(-1)!
    const texts = shippers.map((c) => c.files.find((f) => fileKey(f) === key)!.text)
    const merged = texts.reduce<string | null>((sum, t) => (sum === null ? null : merge3(production.get(key) ?? '', sum, t)), production.get(key) ?? '')
    if (merged === null) return undefined
    put(key, merged, `Ship one ${key} that holds the edits of ${shippers.map((c) => c.id).join(' and ')}.`)
  }

  const formula = /(<formula>\s*<!\[CDATA\[)([\s\S]*?)(\]\]>\s*<\/formula>)/g
  for (const [key, file] of files()) {
    const base = production.get(key)
    if (base === undefined) continue

    if (/<workflow\b/.test(file.text) && change.who.trim() && change.mayWait && findings.some((f) => ['stopped', 'loosened', 'missed'].includes(f.kind))) {
      const before = [...base.matchAll(formula)].map((m) => m[2])
      const after = [...file.text.matchAll(formula)].map((m) => m[2])
      const at = after.findIndex((t, i) => t !== before[i])
      if (at >= 0 && before.length === after.length) {
        let n = 0
        const rule = `(${bare(before[at])}) AND NOT (${bare(change.who)})`
        put(key, file.text.replace(formula, (all, a, _b, c) => (n++ === at ? a + rule + c : all)), "Keep today's approval rule and hold only the orders the request names.")
      }
    }
    if (/<customrole\b/.test(file.text) && findings.some((f) => f.kind === 'duties' && f.file === key)) {
      const PERMISSION = /(<permkey>(\w+)<\/permkey>\s*<permlevel>)(CREATE|EDIT|FULL)(<\/permlevel>)/g
      const had = new Set([...base.matchAll(PERMISSION)].map((m) => m[2]))
      const text = file.text.replace(PERMISSION, (all, a, permission, _level, c) => (had.has(permission) ? all : `${a}VIEW${c}`))
      if (text !== file.text) put(key, text, 'Give the new permission at VIEW: clerks can look, not edit.')
    }
  }

  const field = findings.some((f) => f.kind === 'stopped' && f.orders[0].stage === 'enters')
    ? [...files().values()].find((f) => /<transactionbodycustomfield\b/.test(f.text) && /<ismandatory>T</.test(f.text))
    : undefined
  const id = field && /scriptid="(\w+)"/.exec(field.text)?.[1].toLowerCase()
  if (id)
    for (const [key, base] of production) {
      if (!key.endsWith('.json')) continue
      const text = files().get(key)?.text ?? base
      const data = JSON.parse(text) as { connector: string; mappings: { generate: string }[] }
      if (data.mappings.some((m) => m.generate.toLowerCase() === id)) continue
      const end = text.lastIndexOf(']')
      const line = `,\n    { "generate": "${id}", "hardCodedValue": ${JSON.stringify(data.connector)} }\n  `
      put(key, text.slice(0, end).trimEnd() + line + text.slice(end), 'Let each connector send its own name as the value, in the same release.')
    }

  return changed.size ? { target: target.id, files: target.files, changed: [...changed], explains } : undefined
}
