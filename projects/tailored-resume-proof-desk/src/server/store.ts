import { asc, eq, inArray, lt, sql } from 'drizzle-orm'
import { planCorrection } from '../core/carry.ts'
import { checkLine } from '../core/check.ts'
import type { Desk, DeskCopy } from '../core/desk.ts'
import { asCopyLines } from '../core/desk.ts'
import { readPosting } from '../core/score.ts'
import { postingSpelling } from '../core/wording.ts'
import type { Origin } from '../core/types.ts'
import type { Db } from './db.ts'
import { COPIES, RESUME } from './sample.ts'
import { application, resumeLine, resumeRevision, tailoredLine, workspace } from './schema.ts'

type Tx = Parameters<Parameters<Db['transaction']>[0]>[0]
type State = Pick<Desk, 'resume' | 'copies'>

export const MAX_COPIES = 10
const IDLE = sql`now() - interval '6 hours'`

export class Refusal extends Error {
  status: 404 | 409 | 410 | 422
  constructor(status: 404 | 409 | 410 | 422, message: string) {
    super(message)
    this.status = status
  }
}

async function read(tx: Tx | Db, id: string): Promise<State> {
  const lines = await tx.select().from(resumeLine).where(eq(resumeLine.workspaceId, id)).orderBy(asc(resumeLine.position))
  const revisions = await tx
    .select({ lineId: resumeRevision.lineId, rev: resumeRevision.rev, text: resumeRevision.text })
    .from(resumeRevision)
    .innerJoin(resumeLine, eq(resumeLine.id, resumeRevision.lineId))
    .where(eq(resumeLine.workspaceId, id))
    .orderBy(asc(resumeRevision.rev))
  const rows = await tx
    .select({ copy: application, line: tailoredLine })
    .from(application)
    .innerJoin(tailoredLine, eq(tailoredLine.applicationId, application.id))
    .innerJoin(resumeLine, eq(resumeLine.id, tailoredLine.resumeLineId))
    .where(eq(application.workspaceId, id))
    .orderBy(asc(application.id), asc(resumeLine.position))

  const resume = lines.map((l) => {
    const texts = revisions.filter((r) => r.lineId === l.id).map((r) => r.text)
    return { id: l.id, kind: l.kind, job: l.job, rev: l.rev, text: texts.at(-1)!, earlier: texts.slice(0, -1) }
  })
  const copies = new Map<number, DeskCopy>()
  for (const { copy, line } of rows) {
    if (!copies.has(copy.id)) {
      copies.set(copy.id, { id: copy.id, title: copy.title, employer: copy.employer, posting: copy.posting, sentAt: copy.sentAt?.toISOString() ?? null, lines: [] })
    }
    const { applicationId: _, ...rest } = line
    copies.get(copy.id)!.lines.push(rest)
  }
  return { resume, copies: [...copies.values()] }
}

async function seed(tx: Tx, id: string) {
  const added = await tx
    .insert(resumeLine)
    .values(RESUME.map((l, position) => ({ workspaceId: id, position, kind: l.kind, job: l.job })))
    .returning({ id: resumeLine.id, position: resumeLine.position })
  const idOf = new Map(added.map((a) => [RESUME[a.position]!.key, a.id]))
  await tx.insert(resumeRevision).values(RESUME.map((l) => ({ lineId: idOf.get(l.key)!, rev: 1, text: l.text })))
  for (const c of COPIES) {
    const [copy] = await tx.insert(application).values({ workspaceId: id, title: c.title, employer: c.employer, posting: c.posting }).returning()
    await tx.insert(tailoredLine).values(
      RESUME.map((l) => {
        const [origin, text] = c.lines[l.key] ?? (['resume', l.text] as const)
        return { applicationId: copy!.id, resumeLineId: idOf.get(l.key)!, resumeRev: 1, text, origin }
      }),
    )
    if (c.sentDaysAgo) await tx.update(application).set({ sentAt: sql`now() - make_interval(days => ${c.sentDaysAgo})` }).where(eq(application.id, copy!.id))
  }
}

/** Opens a visitor's workspace, filling a new one with the sample. Two tabs may ask at once. */
export async function open(db: Db, id: string): Promise<State & { fresh: boolean }> {
  return db.transaction(async (tx) => {
    const made = await tx.insert(workspace).values({ id }).onConflictDoNothing().returning()
    if (made.length) {
      await seed(tx, id)
      await tx.delete(workspace).where(lt(workspace.seenAt, IDLE))
    } else {
      await tx.update(workspace).set({ seenAt: sql`now()` }).where(eq(workspace.id, id))
    }
    return { ...(await read(tx, id)), fresh: made.length > 0 }
  })
}

/**
 * Every write takes the workspace row first, so a correction and a send can never cross:
 * whichever comes second sees what the first one did.
 */
async function change(db: Db, id: string, work: (tx: Tx, now: State) => Promise<void>): Promise<State> {
  return db.transaction(async (tx) => {
    const [mine] = await tx.update(workspace).set({ seenAt: sql`now()` }).where(eq(workspace.id, id)).returning()
    if (!mine) throw new Refusal(410, 'This sample was cleared while you were away.')
    await work(tx, await read(tx, id))
    return read(tx, id)
  })
}

function find(now: State, copyId: number): DeskCopy {
  const copy = now.copies.find((c) => c.id === copyId)
  if (!copy) throw new Refusal(404, 'There is no such application.')
  return copy
}
function draft(now: State, copyId: number): DeskCopy {
  const copy = find(now, copyId)
  if (copy.sentAt) throw new Refusal(409, 'This application was sent, so its resume can no longer change.')
  return copy
}

export const reset = (db: Db, id: string) =>
  db.transaction(async (tx) => {
    await tx.delete(workspace).where(eq(workspace.id, id))
    await tx.insert(workspace).values({ id })
    await seed(tx, id)
    return read(tx, id)
  })

export const saveLine = (db: Db, id: string, copyId: number, lineId: number, to: { text: string; leftOut: boolean; origin: Origin; version: number }) =>
  change(db, id, async (tx, now) => {
    const line = draft(now, copyId).lines.find((l) => l.id === lineId)
    if (!line) throw new Refusal(404, 'There is no such line.')
    if (line.version !== to.version) throw new Refusal(409, `This line was changed in another tab. ${line.leftOut ? 'It is now left out.' : `It now reads: "${line.text}"`}`)
    const source = now.resume.find((r) => r.id === line.resumeLineId)!
    if (to.leftOut !== line.leftOut) {
      const [heading, ...under] = draft(now, copyId).lines.filter((l) => source.job && now.resume.find((r) => r.id === l.resumeLineId)!.job === source.job)
      if (to.leftOut && heading?.id === line.id && under.some((l) => !l.leftOut)) {
        throw new Refusal(422, 'Leave out the lines under this job first. Without its heading they would read as part of another job.')
      }
      if (!to.leftOut && heading?.leftOut && heading.id !== line.id) throw new Refusal(422, 'Put the heading of this job back first.')
    }
    await tx
      .update(tailoredLine)
      .set({
        text: to.text,
        leftOut: to.leftOut,
        origin: to.text === line.text ? line.origin : to.text === source.text ? 'resume' : to.origin,
        resumeRev: checkLine(to.text, source.id, now.resume).length ? line.resumeRev : source.rev,
        version: line.version + 1,
      })
      .where(eq(tailoredLine.id, lineId))
  })

export const send = (db: Db, id: string, copyId: number, seen: Record<string, number>) =>
  change(db, id, async (tx, now) => {
    const copy = draft(now, copyId)
    if (copy.lines.some((l) => seen[l.id] !== l.version)) throw new Refusal(409, 'This resume changed since you last saw it. Read it once more before you send it.')
    const going = copy.lines.filter((l) => !l.leftOut)
    if (!going.length) throw new Refusal(422, 'Every line is left out. There is nothing to send.')
    const held = going.filter((l) => checkLine(l.text, l.resumeLineId, now.resume).length)
    if (held.length) throw new Refusal(422, `Not sent. ${held.length === 1 ? '1 line says' : `${held.length} lines say`} more than your resume does.`)
    await tx.update(application).set({ sentAt: sql`now()` }).where(eq(application.id, copyId))
  })

export const correct = (db: Db, id: string, resumeLineId: number, to: { text: string; rev: number }) =>
  change(db, id, async (tx, now) => {
    const line = now.resume.find((l) => l.id === resumeLineId)
    if (!line) throw new Refusal(404, 'There is no such line in your resume.')
    if (line.rev !== to.rev) throw new Refusal(409, `This line was changed in another tab. It now reads: "${line.text}"`)
    if (line.text === to.text) return
    const rev = line.rev + 1
    await tx.insert(resumeRevision).values({ lineId: line.id, rev, text: to.text })
    await tx.update(resumeLine).set({ rev }).where(eq(resumeLine.id, line.id))

    const effects = planCorrection(now.resume, line.id, to.text, now.copies.map(asCopyLines))
    const resting = new Set(now.copies.flatMap((c) => c.lines).filter((l) => l.resumeLineId === line.id).map((l) => l.id))
    for (const e of effects) {
      if (e.outcome !== 'updated') continue
      await tx
        .update(tailoredLine)
        .set({ text: e.after!, version: sql`${tailoredLine.version} + 1`, ...(resting.has(e.lineId) && { resumeRev: rev }) })
        .where(eq(tailoredLine.id, e.lineId))
    }
    const proved = effects.filter((e) => (e.outcome === 'still true' || e.outcome === 'released') && resting.has(e.lineId)).map((e) => e.lineId)
    if (proved.length) await tx.update(tailoredLine).set({ resumeRev: rev }).where(inArray(tailoredLine.id, proved))
  })

export const addCopy = (db: Db, id: string, job: { title: string; employer: string; posting: string }) =>
  change(db, id, async (tx, now) => {
    if (now.copies.length >= MAX_COPIES) throw new Refusal(422, `This demo keeps at most ${MAX_COPIES} applications.`)
    const [copy] = await tx.insert(application).values({ workspaceId: id, ...job }).returning()
    const terms = readPosting(job.posting)
    await tx.insert(tailoredLine).values(
      now.resume.map((l) => {
        const text = postingSpelling(l.text, terms)
        return { applicationId: copy!.id, resumeLineId: l.id, resumeRev: l.rev, text, origin: (text === l.text ? 'resume' : 'app') as Origin }
      }),
    )
  })

export async function lineForWording(db: Db, id: string, copyId: number, lineId: number) {
  const now = await read(db, id)
  if (!now.resume.length) throw new Refusal(410, 'This sample was cleared while you were away.')
  const copy = draft(now, copyId)
  const line = copy.lines.find((l) => l.id === lineId)
  if (!line) throw new Refusal(404, 'There is no such line.')
  return { copy, line, resume: now.resume }
}

