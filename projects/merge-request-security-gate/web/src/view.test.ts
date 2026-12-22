import { describe, expect, it } from 'vitest'
import type { Finding, MergeRequest } from './types'
import { split, stages, status, tone } from './view'

const mr = (over: Partial<MergeRequest>): MergeRequest => ({
  iid: 1, title: 't', author: 'a', sourceBranch: 'b', headSha: 'c', state: 'opened', mergeable: false,
  jobs: [], findings: [], rules: [], events: [], ...over,
})

describe('view', () => {
  it('counts unmet rules', () => {
    const rules = [{ name: 'a', passed: false, detail: '' }, { name: 'b', passed: true, detail: '' }]
    expect(status(mr({ rules }))).toBe('Blocked: 1 rule unmet')
    expect(tone(mr({ rules }))).toBe('bad')
  })
  it('shows a merged request as done', () => expect(tone(mr({ state: 'merged' }))).toBe('done'))
  it('separates old debt from new findings', () => {
    const f = (onTarget: boolean) => ({ onTarget }) as Finding
    expect(split([f(true), f(false)]).introduced).toHaveLength(1)
  })
  it('groups jobs by stage in order', () => {
    const job = (stage: string, name: string) => ({ stage, name, status: 'passed', detail: null })
    expect(stages(mr({ jobs: [job('build', 'x'), job('test', 'y'), job('test', 'z')] })).map((s) => s.jobs.length)).toEqual([1, 2])
  })
})
