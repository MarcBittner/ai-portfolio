export interface SourceFile { path: string; content: string; fixed?: string | null }
export interface Change {
  id: string
  title: string
  author: 'agent' | 'engineer'
  asked: string
  specLink: string
  reviewer: string
  files: SourceFile[]
  fixAdds: SourceFile[]
}
export interface Finding {
  rule: string
  area: string
  severity: 'blocker' | 'warning'
  title: string
  why: string
  agentInstruction: string
  file: string | null
  line: number | null
}
export type Verdict = 'blocked' | 'warnings' | 'ready'
export interface Review { verdict: Verdict; findings: Finding[]; checks: { name: string; passed: boolean }[] }

export const verdictLabel: Record<Verdict, string> = { blocked: 'Blocked', warnings: 'Ready with warnings', ready: 'Ready to ship' }

export function platforms(files: SourceFile[]): string[] {
  const names: [RegExp, string][] = [[/(?<!Test)\.php$/, 'PHP'], [/\.(ts|vue)$/, 'Web'], [/\.swift$/, 'iOS'], [/\.kt$/, 'Android']]
  return names.filter(([re]) => files.some((f) => re.test(f.path))).map(([, n]) => n)
}

/** Each distinct instruction, most often needed first: what to add to the brief the coding agents read. */
export function agentBrief(reviews: Review[]): { instruction: string; times: number }[] {
  const counts = new Map<string, number>()
  for (const r of reviews)
    for (const i of new Set(r.findings.map((f) => f.agentInstruction))) counts.set(i, (counts.get(i) ?? 0) + 1)
  return [...counts].map(([instruction, times]) => ({ instruction, times })).sort((a, b) => b.times - a.times)
}
