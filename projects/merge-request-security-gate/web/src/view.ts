import type { Finding, MergeRequest } from './types'

export function status(mr: MergeRequest): string {
  if (mr.state === 'merged') return 'Merged'
  if (mr.mergeable) return 'Ready to merge'
  const open = mr.rules.filter((r) => !r.passed).length
  return `Blocked: ${open} rule${open === 1 ? '' : 's'} unmet`
}

export function tone(mr: MergeRequest): 'good' | 'bad' | 'done' {
  if (mr.state === 'merged') return 'done'
  return mr.mergeable ? 'good' : 'bad'
}

export function split(findings: Finding[]) {
  return { introduced: findings.filter((f) => !f.onTarget), existing: findings.filter((f) => f.onTarget) }
}

export function stages(mr: MergeRequest) {
  const names = [...new Set(mr.jobs.map((j) => j.stage))]
  return names.map((stage) => ({ stage, jobs: mr.jobs.filter((j) => j.stage === stage) }))
}
