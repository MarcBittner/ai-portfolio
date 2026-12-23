import { describe, expect, it } from 'vitest'
import { agentBrief, platforms, type Review } from './model'

const review = (...instructions: string[]): Review => ({
  verdict: 'blocked',
  checks: [],
  findings: instructions.map((i) => ({ rule: 'r', area: 'a', severity: 'blocker', title: 't', why: 'w', agentInstruction: i, file: null, line: null })),
})

describe('change queue', () => {
  it('lists the platforms a change touches, not its tests', () => {
    expect(platforms([{ path: 'a/XTest.php', content: '' }, { path: 'ios/A.swift', content: '' }])).toEqual(['iOS'])
  })
  it('counts an instruction once per change and puts the commonest first', () => {
    expect(agentBrief([review('b'), review('a', 'a'), review('a')])).toEqual([{ instruction: 'a', times: 2 }, { instruction: 'b', times: 1 }])
  })
})
