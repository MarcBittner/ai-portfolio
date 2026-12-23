import type { AddressInfo } from 'node:net'
import { afterAll, beforeAll, describe, expect, it } from 'vitest'
import { funnel, lostAt } from '../src/adoption'
import { app } from '../src/app'
import { advance, queue, reset } from '../src/feedback'
import { CHAINS, run, type Chain } from '../src/quickstart'

const chains = Object.keys(CHAINS) as Chain[]

describe('quickstart runner against the real SDK', () => {
  it.each(chains)('corrected quickstart passes on %s and returns an address', async (chain) => {
    const r = await run(chain, 'corrected')
    expect(r.steps.map((s) => s.status)).toEqual(Array(6).fill('passed'))
    expect(r.steps[4].output.length).toBeGreaterThan(20)
  }, 30000)

  it.each([['placeholder', 2, 'Invalid seed'], ['chainname', 3, 'No wallet registered'], ['noawait', 4, 'not a function'], ['twice', 2, 'already registered']] as const)(
    'draft %s fails at step %i on every chain', async (draft, step, message) => {
      for (const chain of chains) {
        const r = await run(chain, draft)
        expect(r.failedAt).toBe(step)
        expect(r.steps[step].output).toContain(message)
      }
    }, 60000)
})

describe('adoption and feedback', () => {
  it('totals the platforms and finds the largest drop', () => {
    const all = funnel('All platforms')
    expect(all.started).toBe(all.platforms.reduce((n, p) => n + p.started, 0))
    expect(all.steps[all.worst].lost).toBe(Math.max(...all.steps.map((s) => s.lost)))
  })
  it('ranks by reporters times developers lost, and drafts a reply only once shipped', () => {
    reset()
    const q = queue()
    expect(q[0].priority).toBe(q[0].reporters * lostAt(q[0].platform, q[0].step))
    expect(q.map((i) => i.priority)).toEqual([...q.map((i) => i.priority)].sort((a, b) => b - a))
    advance(q[0].id)
    expect(queue().find((i) => i.id === q[0].id)!.reply).toBe('')
    advance(q[0].id)
    expect(queue().find((i) => i.id === q[0].id)!.reply).toContain(q[0].id)
  })
})

describe('api', () => {
  let base = ''
  let server: ReturnType<typeof app.listen>
  beforeAll(async () => {
    server = app.listen(0)
    await new Promise((r) => server.once('listening', r))
    base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`
  })
  afterAll(() => void server.close())

  it('serves health and rejects unknown names', async () => {
    expect((await fetch(`${base}/health`)).status).toBe(200)
    expect((await fetch(`${base}/api/run/__proto__/corrected`, { method: 'POST' })).status).toBe(404)
    expect((await fetch(`${base}/api/adoption?platform=constructor`)).status).toBe(404)
  })
})
