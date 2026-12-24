// Who may get the launch message this week, and the cheapest work that brings in more people.
export type SignOff = 'yes' | 'waiting' | 'changed' | 'refused'
export interface Person {
  id: string; name: string; dept: string; role: string
  approved: boolean; prompting: boolean; coaching: boolean; trainer: boolean
  agreed: number // hours a week the manager agreed to
  hours: [number, number] // last week, the week before
  lost?: string; from?: string; stays?: boolean; back?: boolean
}
export interface Dept { name: string; people: number; signOff: SignOff; question: { text: string; days: number; dead?: boolean } | null; must: boolean }
export interface Settings { ratio: number; share: number; seats: number; sessionHours: number }
export interface Program {
  id: string; title: string; send: string
  hours: number; spent: number; noCatchUp: boolean
  settings: Settings; depts: Dept[]; people: Person[]
}

export const WEEKS = 2 // sessions count when they fall in the two weeks after the message
export const TOO_MUCH = 4
export const OLD_QUESTION = 3
export const MAX_BORROWED = 2
export const COST = { approval: 0.5, call: 0.5, borrow: 0.5, signOff: 0.5, question: 1, catchUp: 2 }

export const trained = (p: Person) => p.prompting && p.coaching && p.trainer
export const quiet = (p: Person) => !p.back && p.hours[0] === 0 && p.hours[1] === 0
export const tired = (p: Person) => p.hours[0] > TOO_MUCH && p.hours[1] > TOO_MUCH
export const ready = (p: Person) => !p.lost && p.approved && trained(p) && !quiet(p)
/** Sessions one ambassador can give inside the hours their manager agreed to. After two weeks over 4 hours, one week is left free. */
export const sessions = (p: Person, s: Settings) => Math.floor((p.agreed * (tired(p) ? WEEKS - 1 : WEEKS)) / s.sessionHours + 1e-9)

export interface Gate {
  onPaper: number; ready: number; needed: number; sessions: number; sessionsNeeded: number
  blocks: string[]; clear: boolean
}
export const needs = (d: Dept, s: Settings) => ({
  needed: Math.ceil((d.people * s.ratio) / 100 - 1e-9),
  sessionsNeeded: Math.ceil((d.people * s.share) / 100 / s.seats - 1e-9)
})

export function gate(prog: Program, d: Dept, people = prog.people): Gate {
  const mine = people.filter(p => p.dept === d.name && !p.lost)
  const able = mine.filter(ready)
  const { needed, sessionsNeeded } = needs(d, prog.settings)
  const have = able.reduce((n, p) => n + sessions(p, prog.settings), 0)
  const blocks: string[] = []
  if (d.people <= 0) blocks.push('Enter how many people work here')
  if (d.signOff === 'waiting') blocks.push('The message is not signed off')
  if (d.signOff === 'changed') blocks.push('The message was changed after the sign-off')
  if (d.signOff === 'refused') blocks.push('The sign-off was refused')
  if (d.question && d.question.days > OLD_QUESTION) blocks.push(`A question is open for ${d.question.days} working days`)
  if (able.length < needed) blocks.push(`${able.length} of ${needed} ambassadors are ready`)
  if (have < sessionsNeeded) blocks.push(`Hours for ${have} of ${sessionsNeeded} sessions`)
  return { onPaper: mine.length, ready: able.length, needed, sessions: have, sessionsNeeded, blocks, clear: blocks.length === 0 }
}

export type Step =
  | { kind: 'signOff' | 'question'; dept: string; hours: number }
  | { kind: 'approval' | 'call'; dept: string; person: string; hours: number }
  | { kind: 'borrow'; dept: string; person: string; from: string; hours: number }
  | { kind: 'catchUp'; depts: string[]; persons: string[]; hours: number }
export const stepKey = (s: Step) => s.kind + ':' + ('person' in s ? s.person : s.kind === 'catchUp' ? 'all' : s.dept) + ('from' in s ? '>' + s.dept : '')

export interface Plan {
  now: string[]; added: string[]; held: string[]; steps: Step[]; hours: number; people: number
  missed: { must: string[]; hours: number | null } | null
  proven: boolean
}

interface Local { cost: number; list: Chain | null }
interface Chain { p: Person; next: Chain | null }
/** People a department can spare that give the same number of sessions. The search counts them; it does not try each by name. */
interface Lender { dept: string; n: number; people: Person[]; left: number }
interface Option { cost: number; catchUp: boolean; fix: Person[]; lent: Lender[] }

// One number orders plans: half hours first, then phone calls that may lead nowhere, then people who need the catch-up.
const personCost = (p: Person) => ((p.approved ? 0 : COST.approval) + (quiet(p) ? COST.call : 0)) * 2 * 1e6 + (quiet(p) ? 1e3 : 0) + (trained(p) ? 0 : 1)
const halfHours = (cost: number) => Math.floor(cost / 1e6 + 1e-9)

/** best[i][j]: the cheapest unready people to fix when i more ambassadors and j more sessions are missing. */
function cheapest(people: Person[], s: Settings, i0: number, j0: number): Local[][] {
  let best: Local[][] = Array.from({ length: i0 + 1 }, (_, i) => Array.from({ length: j0 + 1 }, (_, j) => ({ cost: i || j ? Infinity : 0, list: null })))
  for (const p of people) {
    const n = sessions(p, s), c = personCost(p)
    best = best.map((row, i) => row.map((cell, j) => {
      const prev = best[Math.max(0, i - 1)][Math.max(0, j - n)]
      return prev.cost + c < cell.cost ? { cost: prev.cost + c, list: { p, next: prev.list } } : cell
    }))
  }
  return best
}

function options(prog: Program, d: Dept, lenders: Lender[]): Option[] {
  if (d.signOff === 'refused' || d.question?.dead || d.people <= 0) return []
  const s = prog.settings, g = gate(prog, d)
  const base = ((d.signOff === 'yes' ? 0 : COST.signOff) + (d.question && d.question.days > OLD_QUESTION ? COST.question : 0)) * 2 * 1e6
  const able = prog.people.filter(p => p.dept === d.name && !p.lost && !ready(p))
  const i0 = Math.max(0, g.needed - g.ready), j0 = Math.max(0, g.sessionsNeeded - g.sessions)
  const tables = [cheapest(able.filter(trained), s, i0, j0)]
  if (!prog.noCatchUp) tables.push(cheapest(able, s, i0, j0))
  const sets: Lender[][] = [[]]
  const from = i0 || j0 ? lenders.filter(p => p.dept !== d.name) : []
  from.forEach((a, x) => { sets.push([a]); from.slice(x).forEach(b => { if (a !== b || a.left > 1) sets.push([a, b]) }) })
  const out: Option[] = []
  for (const lent of sets.filter(l => l.length <= MAX_BORROWED)) {
    const i = Math.max(0, i0 - lent.length), j = Math.max(0, j0 - lent.reduce((n, l) => n + l.n, 0))
    let before = Infinity
    for (const t of tables) {
      const cell = t[i][j]
      if (cell.cost === Infinity || cell.cost >= before) continue
      before = cell.cost
      const fix: Person[] = []
      for (let c = cell.list; c; c = c.next) fix.push(c.p)
      out.push({ cost: base + cell.cost + lent.length * (COST.borrow * 2 * 1e6 + 10), catchUp: fix.some(p => !trained(p)), fix, lent })
    }
  }
  return out.sort((a, b) => a.cost - b.cost)
}

function spare(prog: Program, clear: Dept[]): Lender[] {
  const out: Lender[] = []
  for (const d of clear) {
    for (const p of prog.people) {
      if (p.dept !== d.name || !ready(p) || p.stays || p.from || !gate(prog, d, prog.people.filter(x => x !== p)).clear) continue
      const n = sessions(p, prog.settings), same = out.find(l => l.dept === d.name && l.n === n)
      if (same) { same.people.push(p); same.left++ } else out.push({ dept: d.name, n, people: [p], left: 1 })
    }
  }
  return out
}

const MAX_TRIES = 200_000
interface Bound { people: number; cost: number }

/** bound[i][b]: the best that departments i and later could reach with b half hours if lenders never ran out. */
function bounds(open: Dept[], cheapestCost: number[], half: number): Bound[][] {
  const table: Bound[][] = [Array.from({ length: half + 1 }, () => ({ people: 0, cost: 0 }))]
  for (let i = open.length - 1; i >= 0; i--) {
    const c = cheapestCost[i], h = halfHours(c), after = table[0]
    table.unshift(after.map((skip, b) => {
      if (h > b) return skip
      const t = { people: open[i].people + after[b - h].people, cost: c + after[b - h].cost }
      return t.people > skip.people || (t.people === skip.people && t.cost < skip.cost) ? t : skip
    }))
  }
  return table
}

function search(prog: Program, budget: number, only?: string[]) {
  const gates = new Map(prog.depts.map(d => [d.name, gate(prog, d)]))
  const clear = prog.depts.filter(d => gates.get(d.name)!.clear)
  const lenders = spare(prog, clear)
  const open = prog.depts.filter(d => !gates.get(d.name)!.clear && (!only || only.includes(d.name))).sort((a, b) => b.people - a.people)
  const choices = open.map(d => options(prog, d, lenders))
  const slack = new Map(clear.map(d => { const g = gates.get(d.name)!; return [d.name, { n: g.ready - g.needed, s: g.sessions - g.sessionsNeeded }] }))
  const catchUpCost = COST.catchUp * 2 * 1e6, catchUpHalf = COST.catchUp * 2
  const least = (list: Option[]) => list.reduce((n, o) => Math.min(n, o.cost), Infinity)
  const half = Math.min(Math.floor(budget * 2 + 1e-9), choices.reduce((n, c) => n + (c.length ? Math.max(...c.map(o => halfHours(o.cost))) : 0), catchUpHalf))
  const without = bounds(open, choices.map(c => least(c.filter(o => !o.catchUp))), half), withIt = bounds(open, choices.map(least), half)
  let tries = 0
  const better = (a: Bound, b: Bound) => a.people > b.people || (a.people === b.people && a.cost < b.cost)
  const hopeless = (i: number, people: number, cost: number, catchUp: boolean) => {
    if (!best) return false
    const left = half - halfHours(cost), ways: Bound[] = catchUp ? [withIt[i][left]] : [without[i][left]]
    if (!catchUp && left >= catchUpHalf) ways.push({ ...withIt[i][left - catchUpHalf], cost: withIt[i][left - catchUpHalf].cost + catchUpCost })
    return !ways.some(w => better({ people: people + w.people, cost: cost + w.cost }, best!))
  }
  let best: { people: number; cost: number; picks: (Option | null)[] } | null = null
  const picks: (Option | null)[] = []
  const go = (i: number, people: number, cost: number, catchUp: boolean) => {
    if (++tries > (best ? MAX_TRIES : 20 * MAX_TRIES) || hopeless(i, people, cost, catchUp)) return
    if (i === open.length) { best = { people, cost, picks: [...picks] }; return }
    for (const o of choices[i]) {
      const total = cost + o.cost + (o.catchUp && !catchUp ? catchUpCost : 0)
      if (halfHours(total) > half) continue
      for (const l of o.lent) { const from = slack.get(l.dept)!; l.left--; from.n--; from.s -= l.n }
      if (o.lent.every(l => l.left >= 0 && slack.get(l.dept)!.n >= 0 && slack.get(l.dept)!.s >= 0)) {
        picks.push(o)
        go(i + 1, people + open[i].people, total, catchUp || o.catchUp)
        picks.pop()
      }
      for (const l of o.lent) { const from = slack.get(l.dept)!; l.left++; from.n++; from.s += l.n }
    }
    if (!open[i].must) { picks.push(null); go(i + 1, people, cost, catchUp); picks.pop() }
  }
  go(0, 0, 0, false)
  return { best: best as { people: number; cost: number; picks: (Option | null)[] } | null, open, clear, proven: tries <= MAX_TRIES }
}

export function plan(prog: Program): Plan {
  const budget = Math.max(0, prog.hours - prog.spent)
  let found = search(prog, budget)
  let missed: Plan['missed'] = null
  if (!found.best) {
    const must = prog.depts.filter(d => d.must && !gate(prog, d).clear).map(d => d.name)
    const alone = search(prog, 1e6, must)
    missed = { must, hours: alone.best ? halfHours(alone.best.cost) / 2 : null }
    found = search({ ...prog, depts: prog.depts.map(d => ({ ...d, must: false })) }, budget)
  }
  const { best, open, clear, proven } = found
  const next = new Map<Lender, number>()
  const steps: Step[] = [], catchUp: Person[] = [], added: string[] = []
  best!.picks.forEach((o, i) => {
    if (!o) return
    const d = open[i]
    added.push(d.name)
    if (d.signOff !== 'yes') steps.push({ kind: 'signOff', dept: d.name, hours: COST.signOff })
    if (d.question && d.question.days > OLD_QUESTION) steps.push({ kind: 'question', dept: d.name, hours: COST.question })
    for (const p of o.fix) {
      if (quiet(p)) steps.push({ kind: 'call', dept: d.name, person: p.id, hours: COST.call })
      if (!p.approved) steps.push({ kind: 'approval', dept: d.name, person: p.id, hours: COST.approval })
      if (!trained(p)) catchUp.push(p)
    }
    for (const l of o.lent) {
      const k = next.get(l) ?? 0
      next.set(l, k + 1)
      steps.push({ kind: 'borrow', dept: d.name, person: l.people[k].id, from: l.dept, hours: COST.borrow })
    }
  })
  if (catchUp.length) steps.push({ kind: 'catchUp', depts: [...new Set(catchUp.map(p => p.dept))], persons: catchUp.map(p => p.id), hours: COST.catchUp })
  // What others decide comes first: it can fail, and then there is still time for another way.
  const rank = { call: 0, signOff: 1, question: 2, approval: 3, borrow: 4, catchUp: 5 }
  steps.sort((a, b) => rank[a.kind] - rank[b.kind])
  const now = clear.map(d => d.name), goes = new Set([...now, ...added])
  return {
    now, added, held: prog.depts.filter(d => !goes.has(d.name)).map(d => d.name), steps,
    hours: steps.reduce((n, s) => n + s.hours, 0), missed, proven,
    people: prog.depts.filter(d => goes.has(d.name)).reduce((n, d) => n + d.people, 0)
  }
}

/** Why a department stays out: what its own cheapest way in would take, or what is missing for good this week. */
export function whyHeld(prog: Program, name: string): string {
  const d = prog.depts.find(x => x.name === name)!
  if (d.people <= 0) return 'Enter how many people work here.'
  if (d.signOff === 'refused') return 'The sign-off was refused. The wording has to change first.'
  if (d.question?.dead) return 'The open question has no answer yet. People would ask it again on day one.'
  const alone = search({ ...prog, depts: prog.depts.map(x => ({ ...x, must: x.name === name })) }, 1e6, [name])
  if (!alone.best) {
    const g = gate(prog, d), able = prog.people.filter(p => p.dept === name && !p.lost).length
    return able < g.needed
      ? `The directory has ${able} of ${g.needed} ambassadors. Ask for ${g.needed - able} more names for the next message.`
      : 'Even with everyone ready the agreed hours do not cover the sessions. Ask managers for more hours or for more names.'
  }
  const takes = halfHours(alone.best.cost) / 2, left = Math.max(0, prog.hours - prog.spent)
  return `Its cheapest way in takes ${takes} hours. You have ${left}${takes > left ? '' : ', and they bring in more people elsewhere'}.`
}

export function settle(prog: Program, step: Step, worked: boolean): Program {
  const people = (ids: string[], f: (p: Person) => Person) => prog.people.map(p => (ids.includes(p.id) ? f(p) : p))
  const dept = (name: string, f: (d: Dept) => Dept) => prog.depts.map(d => (d.name === name ? f(d) : d))
  const next = { ...prog, spent: prog.spent + step.hours }
  switch (step.kind) {
    case 'signOff': return { ...next, depts: dept(step.dept, d => ({ ...d, signOff: worked ? 'yes' : 'refused' })) }
    case 'question': return { ...next, depts: dept(step.dept, d => ({ ...d, question: worked ? null : { ...d.question!, dead: true } })) }
    case 'approval': return { ...next, people: people([step.person], p => (worked ? { ...p, approved: true } : { ...p, lost: 'the manager said no' })) }
    case 'call': return { ...next, people: people([step.person], p => (worked ? { ...p, back: true } : { ...p, lost: 'did not come back' })) }
    case 'borrow': return { ...next, people: people([step.person], p => (worked ? { ...p, from: p.dept, dept: step.dept } : { ...p, stays: true })) }
    case 'catchUp': return worked
      ? { ...next, people: people(step.persons, p => ({ ...p, prompting: true, coaching: true, trainer: true })) }
      : { ...next, noCatchUp: true }
  }
}

/** Takes back what a step or a new directory did. Hours, date, rules, sizes and wishes stay as they are now. */
export function undo(before: Program, now: Program): Program {
  return {
    ...before, hours: now.hours, send: now.send, settings: now.settings,
    depts: before.depts.map(d => { const same = now.depts.find(x => x.name === d.name); return same ? { ...d, people: same.people, must: same.must } : d })
  }
}

/** What happens when the message goes to everybody on the day anyway. */
export function sendToAll(prog: Program) {
  let noSeat = 0, unsigned = 0, unanswered = 0
  for (const d of prog.depts) {
    const g = gate(prog, d)
    noSeat += Math.max(0, Math.ceil((d.people * prog.settings.share) / 100 - 1e-9) - g.sessions * prog.settings.seats)
    if (d.signOff !== 'yes') unsigned++
    if (d.question && d.question.days > OLD_QUESTION) unanswered++
  }
  return { noSeat, unsigned, unanswered }
}
