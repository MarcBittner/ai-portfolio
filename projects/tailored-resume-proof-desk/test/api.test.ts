import { randomUUID } from 'node:crypto'
import { createServer } from 'node:http'
import type { AddressInfo } from 'node:net'
import { sql } from 'drizzle-orm'
import { afterAll, beforeAll, describe, expect, it } from 'vitest'
import { type Desk, readCopy } from '../src/core/desk.ts'
import { createApp } from '../src/server/app.ts'
import { connect } from '../src/server/db.ts'
import { type Chat, gateway } from '../src/server/model.ts'

const url = process.env.DATABASE_URL
if (!url) throw new Error('These tests need a real PostgreSQL: set DATABASE_URL.')
let db: Awaited<ReturnType<typeof connect>>
beforeAll(async () => void (db = await connect(url)))
afterAll(() => db.close())

function visitor(chat: Chat | null = null, id: string = randomUUID()) {
  const app = createApp(db.db, chat)
  const call = async (method: string, path: string, body?: unknown) => {
    const res = await app.request(path, { method, headers: { 'x-workspace': id, 'content-type': 'application/json' }, ...(body !== undefined && { body: JSON.stringify(body) }) })
    return { status: res.status, body: (await res.json()) as Desk & { error: string } }
  }
  const open = async () => (await call('GET', '/api/desk')).body
  return { id, call, open }
}
type Visitor = ReturnType<typeof visitor>

const copyOf = (d: Desk, employer: string) => readCopy(d.copies.find((c) => c.employer === employer)!, d.resume)
const lineOf = (d: Desk, employer: string, says: string) => copyOf(d, employer).lines.find((l) => l.source.text.includes(says))!
const versions = (d: Desk, employer: string) => ({ versions: Object.fromEntries(copyOf(d, employer).lines.map((l) => [l.id, l.version])) })

async function save(v: Visitor, d: Desk, employer: string, says: string, text: string, more = {}) {
  const l = lineOf(d, employer, says)
  return v.call('PUT', `/api/copies/${copyOf(d, employer).id}/lines/${l.id}`, { text, leftOut: false, origin: 'you', version: l.version, ...more })
}
const correct = (v: Visitor, d: Desk, says: string, text: string) => {
  const l = d.resume.find((r) => r.text.includes(says))!
  return v.call('PUT', `/api/resume/${l.id}`, { text, rev: l.rev })
}
const send = (v: Visitor, d: Desk, employer: string) => v.call('POST', `/api/copies/${copyOf(d, employer).id}/send`, versions(d, employer))
const FOURTEEN = 'Cut late deliveries by 14% by rebuilding the depot staffing report in SQL and Tableau'

describe('sending', () => {
  it('refuses a resume that says too much, and takes it once the lines are fixed', async () => {
    const v = visitor()
    let d = await v.open()
    expect(copyOf(d, 'Online grocer').held).toHaveLength(2)
    const refused = await send(v, d, 'Online grocer')
    expect([refused.status, refused.body.error]).toEqual([422, 'Not sent. 2 lines say more than your resume does.'])

    d = (await save(v, d, 'Online grocer', 'Helped move', 'Helped move 12 weekly reports to dbt on PostgreSQL')).body
    d = (await save(v, d, 'Online grocer', 'stock forecast', 'Built a Python stock forecast', { leftOut: true })).body
    const sent = await send(v, d, 'Online grocer')
    expect(sent.status).toBe(200)
    expect(copyOf(sent.body, 'Online grocer').sentAt).not.toBeNull()
    expect((await save(v, sent.body, 'Online grocer', 'Helped move', 'Led it')).status).toBe(409)
  })

  it('keeps a job heading as long as a line under it goes out', async () => {
    const v = visitor()
    let d = await v.open()
    const out = (says: string, leftOut: boolean) => save(v, d, 'Freight broker', says, lineOf(d, 'Freight broker', says).text, { leftOut })
    const refused = await out('Reporting Analyst', true)
    expect([refused.status, refused.body.error]).toEqual([422, 'Leave out the lines under this job first. Without its heading they would read as part of another job.'])
    for (const says of ['stock forecast', 'data requests', 'Reporting Analyst']) {
      const r = await out(says, true)
      expect(r.status, says).toBe(200)
      d = r.body
    }
    expect((await out('stock forecast', false)).status).toBe(422)
  })

  it('keeps a sent resume as it was even against direct SQL', async () => {
    const d = await visitor().open()
    const line = lineOf(d, 'City transit agency', 'late deliveries')
    await expect(db.db.execute(sql`update tailored_line set text = 'x' where id = ${line.id}`)).rejects.toMatchObject({ cause: { message: expect.stringContaining('was sent and cannot change') } })
    await expect(db.db.execute(sql`update application set sent_at = null where id = ${copyOf(d, 'City transit agency').id}`)).rejects.toThrow()
    const elsewhere = copyOf(d, 'Freight broker').id
    await expect(db.db.execute(sql`update tailored_line set application_id = ${elsewhere} where id = ${line.id}`)).rejects.toMatchObject({ cause: { message: expect.stringContaining('was sent and cannot change') } })
  })
})

describe('correcting the resume', () => {
  it('updates its own wording, asks about yours and leaves the sent one', async () => {
    const v = visitor()
    const before = await v.open()
    const { body: d } = await correct(v, before, 'late deliveries', FOURTEEN)

    expect(lineOf(d, 'Freight broker', 'late deliveries').text).toBe('Rebuilt the depot staffing report in SQL and Tableau, cutting late deliveries by 14%')
    const mine = lineOf(d, 'Hospital group', 'late deliveries')
    expect(mine.text).toContain('fell 40%')
    expect(mine.findings.map((f) => f.message)).toEqual(['Your resume says 14%, not 40%.'])
    expect(mine.offer).toBe('My staffing report showed where shifts ran short, and late deliveries fell 14%')
    const sent = lineOf(d, 'City transit agency', 'late deliveries')
    expect([sent.text.includes('40%'), sent.findings.length, sent.resumeRev, sent.source.rev]).toEqual([true, 1, 1, 2])

    expect((await send(v, d, 'Hospital group')).status).toBe(422)
    const taken = (await save(v, d, 'Hospital group', 'late deliveries', mine.offer!)).body
    expect((await send(v, taken, 'Hospital group')).status).toBe(200)
  })

  it('offers the newest fact after two corrections in a row', async () => {
    const v = visitor()
    let d = (await correct(v, await v.open(), 'late deliveries', FOURTEEN)).body
    d = (await correct(v, d, 'late deliveries', FOURTEEN.replace('14%', '16%'))).body
    expect(lineOf(d, 'Hospital group', 'late deliveries').offer).toContain('fell 16%')
    expect(lineOf(d, 'Freight broker', 'late deliveries').text).toContain('16%')
  })

  it('releases a held line when the resume gains the proof', async () => {
    const v = visitor()
    const { body: d } = await correct(v, await v.open(), 'Helped move', 'Led the move of 12 weekly reports from Excel to dbt models on Postgres, run by Airflow')
    expect(lineOf(d, 'Online grocer', 'Led the move').findings).toEqual([])
  })
})

describe('two at once', () => {
  it('lets one of two tabs save and shows the other what it missed', async () => {
    const v = visitor()
    const d = await v.open()
    const results = await Promise.all(['First tab text', 'Second tab text'].map((t) => save(v, d, 'Hospital group', 'Monday', t)))
    expect(results.map((r) => r.status).sort()).toEqual([200, 409])
    expect(results.find((r) => r.status === 409)!.body.error).toMatch(/It now reads: "(First|Second) tab text"/)
  })

  it('never sends a resume that a correction has just made untrue', async () => {
    const seen = new Set<number>()
    for (let i = 0; i < 12; i++) {
      const v = visitor()
      const d = await v.open()
      const [fix, sent] = i % 2
        ? await Promise.all([correct(v, d, 'late deliveries', FOURTEEN), send(v, d, 'Hospital group')])
        : await Promise.all([send(v, d, 'Hospital group'), correct(v, d, 'late deliveries', FOURTEEN)]).then(([s, f]) => [f, s] as const)
      expect(fix.status).toBe(200)
      seen.add(sent.status)
      const after = copyOf(await v.open(), 'Hospital group')
      // Sent first: it stays 40% and is reported. Corrected first: it is not sent.
      expect(after.sentAt !== null).toBe(sent.status === 200)
      expect(after.held).toHaveLength(1)
    }
    for (const s of seen) expect([200, 422]).toContain(s)
  })

  it('gives each visitor their own copy and fills it once', async () => {
    const [a, b] = [visitor(), visitor()]
    const [one, two] = await Promise.all([a.call('GET', '/api/desk'), a.call('GET', '/api/desk')])
    expect([one.body.copies.length, two.body.copies.length]).toEqual([4, 4])
    expect([one.body.fresh, two.body.fresh].sort()).toEqual([false, true])
    const theirs = await b.open()
    expect((await b.call('PUT', `/api/resume/${one.body.resume[2]!.id}`, { text: 'x', rev: 1 })).status).toBe(404)
    expect((await correct(b, theirs, 'late deliveries', FOURTEEN)).status).toBe(200)
    expect((await a.open()).resume[2]!.text).toContain('40%')
  })
})

describe('wrong input', () => {
  it.each([
    ['PUT', '/api/resume/1', { text: '   ', rev: 1 }, 422],
    ['PUT', '/api/resume/1', { text: 'x'.repeat(401), rev: 1 }, 422],
    ['PUT', '/api/resume/99999999999', { text: 'x', rev: 1 }, 404],
    ['PUT', '/api/resume/abc', { text: 'x', rev: 1 }, 404],
    ['POST', '/api/copies', { title: 'A', employer: 'B' }, 422],
    ['POST', '/api/copies', { title: 'A', employer: 'B', posting: 'x'.repeat(40_000) }, 413],
    ['POST', '/api/copies/1/send', [], 422],
    ['GET', '/api/nothing', undefined, 404],
  ])('%s %s answers in words', async (method, path, body, status) => {
    const v = visitor()
    await v.open()
    const r = await v.call(method, path, body)
    expect(r.status).toBe(status)
    expect(r.body.error).toBeTruthy()
  })
  it('asks for a workspace, and says when one is gone', async () => {
    expect((await visitor(null, 'nope').call('GET', '/api/desk')).status).toBe(422)
    expect((await visitor().call('PUT', '/api/resume/1', { text: 'x', rev: 1 })).status).toBe(410)
  })
  it('stops at ten applications', async () => {
    const v = visitor()
    await v.open()
    const job = { title: 'Analyst', employer: 'Someone', posting: 'Requirements\n- PostgreSQL\n- Looker' }
    const statuses = []
    for (let i = 0; i < 7; i++) statuses.push((await v.call('POST', '/api/copies', job)).status)
    expect(statuses).toEqual([201, 201, 201, 201, 201, 201, 422])
    const added = readCopy((await v.open()).copies.at(-1)!, (await v.open()).resume)
    expect(added.held).toEqual([])
    expect(added.lines.find((l) => l.source.kind === 'skills')!.text).toContain('PostgreSQL')
  })
})

describe('wording from a model', () => {
  const ask = async (chat: Chat | null) => {
    const v = visitor(chat)
    const d = await v.open()
    const r = await v.call('POST', `/api/copies/${copyOf(d, 'Online grocer').id}/lines/${lineOf(d, 'Online grocer', 'Helped move').id}/wording`)
    return r.body as unknown as { text: string; by: string; note: string; refused: { why: string[] }[] }
  }
  const says = (...answers: string[]): Chat => async () => ({ text: answers.shift()!, label: 'test model' })
  const safe = 'Helped move 12 weekly reports from Excel to dbt models on PostgreSQL'

  it('passes a true line on', async () => {
    expect(await ask(says('{"text": "Helped move 12 weekly Excel reports to dbt on PostgreSQL"}'))).toMatchObject({ by: 'model', note: 'test model', refused: [] })
  })
  it('refuses an invented one, says why, and takes a better second try', async () => {
    const r = await ask(says('{"text": "Led the Airflow move of 50 reports"}', '{"text": "Helped move 12 weekly reports to dbt"}'))
    expect(r).toMatchObject({ by: 'model', text: 'Helped move 12 weekly reports to dbt' })
    expect(r.refused[0]!.why).toHaveLength(3)
  })
  it('falls back to the resume line after two bad answers or a dead model', async () => {
    expect(await ask(says('no', '{"text": "Led it all"}'))).toMatchObject({ by: 'rules', text: safe, refused: [{}, {}] })
    expect(await ask(async () => { throw new Error('down') })).toMatchObject({ by: 'rules', text: safe })
    expect(await ask(null)).toMatchObject({ by: 'rules', text: safe, note: expect.stringContaining('No model is connected') })
  })
  it('gives up on a model that never answers', async () => {
    const silent = createServer(() => {}).listen(0)
    process.env.LLM_TIMEOUT_MS = '200'
    try {
      expect(await ask(gateway(`http://127.0.0.1:${(silent.address() as AddressInfo).port}`))).toMatchObject({ by: 'rules', text: safe })
    } finally {
      delete process.env.LLM_TIMEOUT_MS
      silent.closeAllConnections()
      silent.close()
    }
  })
})
