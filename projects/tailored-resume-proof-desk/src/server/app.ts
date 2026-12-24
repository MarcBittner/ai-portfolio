import { Hono, type Context } from 'hono'
import { bodyLimit } from 'hono/body-limit'
import { compress } from 'hono/compress'
import { HTTPException } from 'hono/http-exception'
import { secureHeaders } from 'hono/secure-headers'
import { sql } from 'drizzle-orm'
import { z } from 'zod'
import type { Desk } from '../core/desk.ts'
import { readPosting } from '../core/score.ts'
import type { Db } from './db.ts'
import { type Chat, MAX_LINE, reword } from './model.ts'
import * as store from './store.ts'

const text = (max: number, what: string) =>
  z.string().transform((s) => s.replace(/\s+/g, ' ').trim()).pipe(z.string().min(1, `${what} is empty.`).max(max, `${what} is longer than ${max} characters.`))
const count = z.number().int().positive().max(2_147_483_647)

const LineChange = z.object({ text: text(MAX_LINE, 'The line'), leftOut: z.boolean(), origin: z.enum(['app', 'you']), version: count })
const Correction = z.object({ text: text(MAX_LINE, 'The line'), rev: count })
const Send = z.object({ versions: z.record(z.string(), count) })
const Job = z.object({
  title: text(80, 'The job title'),
  employer: text(80, 'The employer'),
  // PostgreSQL text cannot hold a NUL.
  posting: z.string().transform((s) => s.replaceAll('\0', '').trim()).pipe(z.string().min(1, 'The posting is empty.').max(8000, 'The posting is longer than 8000 characters.')),
})

const PER_VISITOR_HOUR = 30
const PER_DAY = 400

export function createApp(db: Db, chat: Chat | null) {
  const app = new Hono()
  const calls: { who: string; at: number }[] = []

  function mayAsk(who: string): boolean {
    const now = Date.now()
    while (calls[0] && calls[0].at < now - 86_400_000) calls.shift()
    if (calls.length >= PER_DAY || calls.filter((c) => c.who === who && c.at > now - 3_600_000).length >= PER_VISITOR_HOUR) return false
    calls.push({ who, at: now })
    return true
  }

  const visitor = (c: Context) => {
    const id = z.uuid().safeParse(c.req.header('x-workspace'))
    if (!id.success) throw new HTTPException(422, { message: 'The X-Workspace header must be a UUID.' })
    return id.data.toLowerCase()
  }
  const number = (c: Context, name: string) => {
    const id = count.safeParse(Number(c.req.param(name)))
    if (!id.success) throw new HTTPException(404, { message: 'There is no such record.' })
    return id.data
  }
  async function body<T>(c: Context, shape: z.ZodType<T>): Promise<T> {
    const raw = await c.req.json().catch((e: unknown) => {
      if (e instanceof SyntaxError) throw new HTTPException(422, { message: 'The request is not valid JSON.' })
      throw e
    })
    const read = shape.safeParse(raw)
    if (!read.success) throw new HTTPException(422, { message: read.error.issues[0]!.message })
    return read.data
  }
  const desk = (state: Pick<Desk, 'resume' | 'copies'>, fresh = false): Desk => ({ fresh, model: chat !== null, ...state })

  app.use(compress())
  app.use(secureHeaders())
  app.use('/api/*', bodyLimit({ maxSize: 32 * 1024, onError: (c) => c.json({ error: 'That is more than 32 KB of text.' }, 413) }))
  app.use('/api/*', async (c, next) => {
    await next()
    c.header('cache-control', 'no-store')
  })

  app.onError((e, c) => {
    if (e instanceof store.Refusal || e instanceof HTTPException) return c.json({ error: e.message }, e.status)
    console.error(e)
    return c.json({ error: 'The server could not do that. Nothing was changed.' }, 500)
  })

  app.get('/health', async (c) => {
    await db.execute(sql`select 1`)
    return c.json({ status: 'ok' })
  })

  app.get('/api/desk', async (c) => {
    const { fresh, ...state } = await store.open(db, visitor(c))
    return c.json(desk(state, fresh))
  })
  app.post('/api/reset', async (c) => c.json(desk(await store.reset(db, visitor(c)))))
  app.post('/api/copies', async (c) => c.json(desk(await store.addCopy(db, visitor(c), await body(c, Job))), 201))
  app.put('/api/copies/:copy/lines/:line', async (c) =>
    c.json(desk(await store.saveLine(db, visitor(c), number(c, 'copy'), number(c, 'line'), await body(c, LineChange)))))
  app.post('/api/copies/:copy/send', async (c) =>
    c.json(desk(await store.send(db, visitor(c), number(c, 'copy'), (await body(c, Send)).versions))))
  app.put('/api/resume/:line', async (c) =>
    c.json(desk(await store.correct(db, visitor(c), number(c, 'line'), await body(c, Correction)))))

  app.post('/api/copies/:copy/lines/:line/wording', async (c) => {
    const who = visitor(c)
    const { copy, line, resume } = await store.lineForWording(db, who, number(c, 'copy'), number(c, 'line'))
    const source = resume.find((r) => r.id === line.resumeLineId)!
    const allowed = chat !== null && mayAsk(who)
    const answer = await reword(source, resume, copy.posting, readPosting(copy.posting), allowed ? chat : null)
    if (chat && !allowed) answer.note = 'The limit on model calls is reached for now, so this is your own resume line in the spelling of the posting.'
    return c.json(answer)
  })
  app.all('/api/*', (c) => c.json({ error: 'There is no such address.' }, 404))

  return app
}
