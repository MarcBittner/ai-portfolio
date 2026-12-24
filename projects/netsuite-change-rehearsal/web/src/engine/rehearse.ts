import { type Correct, corrections } from './correct'
import { parseOrders, type Row } from './csv'
import { merge3 } from './diff'
import { type Cond, evaluate, parseCondition } from './formula'
import { replay, TYPED } from './replay'
import { message } from './script'
import { buildSetup, fileKey, type Role } from './setup'
import type { AffectedOrder, Change, Correction, Finding, Flow, Input, Report, Verdict } from './types'

export const MAX_CHANGES = 7

/** Pairs of permissions one role should not hold together from CREATE upwards. */
export const DUTIES: [string, string, string][] = [
  ['LIST_VENDOR', 'TRAN_VENDPYMT', 'set up a vendor and pay it'],
  ['TRAN_VENDBILL', 'TRAN_VENDPYMT', 'enter a bill and pay it'],
  ['LIST_VENDOR', 'TRAN_VENDBILL', 'set up a vendor and enter its bills'],
]
const WRITES = ['CREATE', 'EDIT', 'FULL']

interface Test { change: Change; who: Cond | null; then: Cond | null }
interface Run { findings: Finding[]; flow: Flow }

const plural = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`

export const mapOf = (files: { name: string; text: string }[]) => new Map(files.map((f) => [fileKey(f), f.text]))

const conflicts = (role: Role) =>
  DUTIES.filter(([a, b]) => WRITES.includes(role.permissions.get(a) ?? '') && WRITES.includes(role.permissions.get(b) ?? ''))

export function rehearse(input: Input): Report {
  const nothing: Flow = { arrived: 0, entered: 0, approved: 0, sent: 0, asked: 0, stopped: 0, stoppedValue: 0, uncertain: true }
  const failed = (problems: string[]): Report => ({
    release: [], releaseWorth: 0, today: nothing, all: nothing, advice: nothing, problems, tried: 0,
    verdicts: input.changes.map((c) => ({ id: c.id, kind: 'hold', findings: [], needs: [], clash: [] })),
  })

  let orders: Row[]
  let columns: string[]
  try {
    ;({ rows: orders, columns } = parseOrders(input.orders))
  } catch (e) {
    return failed([message(e)])
  }
  if (input.changes.length > MAX_CHANGES) return failed([`${input.changes.length} changes; the limit is ${MAX_CHANGES}, because each combination is tried.`])
  const production = mapOf(input.production)
  const hung = input.hung ?? []

  const baseSetup = buildSetup(production, hung)
  const channels = new Set([TYPED, ...baseSetup.connectors.map((c) => c.source)])
  const today = orders.map((o) => replay(o, columns, baseSetup))
  const problems = [...baseSetup.unreadable].map(([file, why]) => `Production file ${file}: ${why}`)
  const stray = orders.find((o) => !channels.has(o.source))
  if (stray) problems.push(`Order ${stray.tranid} comes from "${stray.source}", and no connector file describes it. Use TYPED for orders entered by hand.`)
  if (!baseSetup.feeds.length && !problems.length) problems.push('Production has no warehouse feed, so no order can reach the warehouse.')
  if (problems.length) return failed(problems)

  const inBase = new Map(baseSetup.roles.map((r) => [r.id, new Set(conflicts(r).map((c) => c[2]))]))

  const attempt = (changes: Change[]): Run => {
    const files = new Map(production)
    const findings: Finding[] = []
    const say = (kind: Finding['kind'], file: string, text: string, list: AffectedOrder[] = []) =>
      findings.push({ kind, file, text, orders: list })

    const shippedBy = new Map<string, Change>()
    for (const c of changes) {
      if (!c.files.length) say('unreadable', '', `${c.id} has no files yet, so there is nothing to rehearse.`)
      for (const [key, text] of mapOf(c.files)) {
        const earlier = shippedBy.get(key)
        if (earlier && merge3(production.get(key) ?? '', files.get(key)!, text) !== text)
          say('overwritten', key, `${c.id} ships ${key} after ${earlier.id} and leaves out its edits. The last file wins.`)
        files.set(key, text)
        shippedBy.set(key, c)
      }
    }

    const setup = buildSetup(files, hung)
    const tests: Test[] = changes.map((change) => {
      const read = (label: string, text: string) => {
        if (!text.trim()) return null
        try {
          return parseCondition(text)
        } catch (e) {
          say('unreadable', change.id, `"${label}" of ${change.id}: ${message(e)}`)
          return null
        }
      }
      return { change, who: read('Orders that should change', change.who), then: read('True afterwards', change.then) }
    })
    const outcomes = orders.map((o) => replay(o, columns, setup))
    for (const [file, why] of setup.unreadable) say('unreadable', file, `${file}: ${why}`)

    const stopped = new Map<string, Finding>()
    const loosened: AffectedOrder[] = []
    const missed = new Map<Test, AffectedOrder[]>()
    const waits = new Map<string, number>()
    const flow: Flow = { ...nothing, arrived: orders.length, uncertain: setup.unreadable.size > 0 }
    outcomes.forEach((now, i) => {
      const order = orders[i]
      const facts = { ...now.rec, status: now.rec.status ?? '', entered: now.entered ? 'T' : 'F', sent: now.sent ? 'T' : 'F' }
      const ask = (t: Test, c: Cond | null) => {
        if (!c) return true
        try {
          // Orders are picked by what the channel sent, not by what the change made of it.
          return evaluate(c, c === t.who ? { ...facts, ...order } : facts) === true
        } catch (e) {
          const text = `Acceptance test of ${t.change.id}: ${message(e)}`
          if (!findings.some((f) => f.text === text)) say('unreadable', t.change.id, text)
          return false
        }
      }
      const expecting = tests.filter((t) => t.then && ask(t, t.who))
      const met = expecting.filter((t) => ask(t, t.then))
      const row = (why = now.why): AffectedOrder => ({
        id: order.tranid, source: order.source, customer: order.entity, total: Number(order.total), shipdate: order.shipdate ?? '',
        stage: now.stage ?? 'warehouse', why, loud: now.loud,
      })
      if (now.entered) flow.entered++
      if (now.approved) flow.approved++
      if (now.sent) flow.sent++

      const wanted = now.entered && met.some((t) => t.change.mayWait)
      if (today[i].sent && !now.sent && wanted) flow.asked++
      if (today[i].sent && !now.sent && !wanted) {
        flow.stopped++
        flow.stoppedValue += Number(order.total)
        const key = `${now.stage} ${now.file}`
        if (!stopped.has(key)) stopped.set(key, { kind: 'stopped', file: now.file, text: '', orders: [] })
        stopped.get(key)!.orders.push(row())
      } else if (now.entered)
        for (const t of expecting) if (!met.includes(t)) missed.set(t, [...(missed.get(t) ?? []), row(`Afterwards ${t.change.then} is not true`)])
      if (today[i].approved && now.entered && !now.approved) waits.set(order.trandate, (waits.get(order.trandate) ?? 0) + 1)
      if (today[i].entered && !today[i].approved && now.approved && !met.length)
        loosened.push(row('Waited for approval until now, and would be approved by itself'))
    })

    for (const f of stopped.values()) {
      const n = f.orders.length
      f.text = `${plural(n, 'order')} would stop by mistake. ${f.orders[0].loud ? 'NetSuite rejects them with an error.' : 'No error appears; they just sit.'}`
      findings.push(f)
    }
    if (loosened.length) say('loosened', '', `${plural(loosened.length, 'order')} that Finance approves by hand today would go through unseen.`, loosened)
    for (const [t, list] of missed) say('missed', '', `${t.change.id} does not do its job on ${plural(list.length, 'order')}.`, list)
    const [day, most] = [...waits].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))[0] ?? ['', 0]
    if (most > input.capacity)
      say('capacity', '', `On ${day} Finance would get ${most} more orders to approve by hand, and you said ${input.capacity} a day is the most.`)
    for (const role of setup.roles)
      for (const [a, b, what] of conflicts(role))
        if (!inBase.get(role.id)?.has(what))
          say('duties', role.file, `The role "${role.name}" could ${what}: ${a} ${role.permissions.get(a)} with ${b} ${role.permissions.get(b)}.`)
    const rank = ['unreadable', 'stopped', 'loosened', 'missed', 'capacity', 'duties', 'overwritten']
    findings.sort((x, y) => rank.indexOf(x.kind) - rank.indexOf(y.kind))
    // With a file left out the replay is wrong, so its other findings would be noise.
    const blind = findings.filter((f) => f.kind === 'unreadable')
    return { findings: blind.length ? blind : findings, flow }
  }

  const memo = new Map<number, Run>()
  const runOf = (mask: number): Run => {
    if (!memo.has(mask)) memo.set(mask, attempt(input.changes.filter((_, i) => mask & (1 << i))))
    return memo.get(mask)!
  }
  const total = 1 << input.changes.length
  const worthOf = (mask: number) => input.changes.reduce((s, c, i) => s + (mask & (1 << i) ? c.worth : 0), 0)
  const sizeOf = (mask: number) => input.changes.filter((_, i) => mask & (1 << i)).length
  let best = 0
  for (let mask = 1; mask < total; mask++) {
    if (runOf(mask).findings.length) continue
    if (worthOf(mask) > worthOf(best) || (worthOf(mask) === worthOf(best) && sizeOf(mask) > sizeOf(best))) best = mask
  }

  const verified = (correct: Correct, i: number, mask: number): Correction | undefined => {
    const fixed = input.changes.map((c) => (c.id === correct.target ? { ...c, files: correct.files } : c))
    const passes = !attempt(fixed.filter((_, n) => mask & (1 << n) || n === i)).findings.length
    return passes ? correct : undefined
  }
  const verdicts = input.changes.map((c, i): Verdict => {
    const bit = 1 << i
    const alone = runOf(bit).findings
    if (best & bit) {
      const needs = alone.length ? input.changes.filter((_, n) => n !== i && best & (1 << n) && runOf(best & ~(1 << n)).findings.length).map((o) => o.id) : []
      return { id: c.id, kind: 'release', findings: [], needs, clash: [] }
    }
    const mask = alone.length ? 0 : best
    const findings = alone.length ? alone : runOf(best | bit).findings
    const blamed = input.changes.filter((_, n) => mask & (1 << n) && !runOf((mask & ~(1 << n)) | bit).findings.length)
    // No single culprit means several released changes clash with it together.
    const clash = (blamed.length ? blamed : input.changes.filter((_, n) => mask & (1 << n))).map((o) => o.id)
    const inPlay = input.changes.filter((_, n) => (mask | bit) & (1 << n))
    const proposal = corrections(c, inPlay, production, findings)
    return { id: c.id, kind: alone.length ? 'hold' : 'wait', findings, needs: [], clash, correction: proposal && verified(proposal, i, mask) }
  })

  return {
    release: input.changes.filter((_, i) => best & (1 << i)).map((c) => c.id),
    releaseWorth: worthOf(best),
    today: runOf(0).flow, all: runOf(total - 1).flow, advice: runOf(best).flow,
    verdicts, problems: [], tried: total,
  }
}
