import { describe, expect, it } from 'vitest'
import { COST, gate, MAX_BORROWED, plan, quiet, ready, sendToAll, sessions, settle, trained, undo, whyHeld, type Dept, type Person, type Program } from './rules'

const S = { ratio: 1, share: 40, seats: 12, sessionHours: 1.5 }
let n = 0
const amb = (dept: string, x: Partial<Person> = {}): Person => ({
  id: 'p' + ++n, name: 'P' + n, dept, role: 'Analyst', approved: true, prompting: true, coaching: true, trainer: true, agreed: 4, hours: [3, 3], ...x
})
const dep = (name: string, people: number, x: Partial<Dept> = {}): Dept => ({ name, people, signOff: 'yes', question: null, must: false, ...x })
const prog = (depts: Dept[], people: Person[], hours = 10): Program => ({
  id: 't', title: 'T', send: '2027-02-25', hours, spent: 0, noCatchUp: false, settings: S, depts, people
})
const many = (k: number, dept: string, x: Partial<Person> = {}) => Array.from({ length: k }, () => amb(dept, x))

describe('one department', () => {
  it('counts sessions inside the agreed hours', () => {
    // 2 weeks of 2, 3 and 4 hours are 4, 6 and 8 hours; at 1.5 hours a session that is 2, 4 and 5 sessions.
    expect([2, 3, 4].map(agreed => sessions(amb('A', { agreed }), S))).toEqual([2, 4, 5])
    // Two weeks above 4 hours: one week stays free, 4 hours are left, so 2 sessions.
    expect(sessions(amb('A', { hours: [5, 6] }), S)).toBe(2)
  })
  it('does not count the unapproved, the untrained, the quiet and the lost as ready', () => {
    expect([{ approved: false }, { trainer: false }, { hours: [0, 0] as [number, number] }, { lost: 'x' }].map(x => ready(amb('A', x)))).toEqual([false, false, false, false])
  })
  it('holds a department that meets 1% on paper but not in hours', () => {
    // 200 people: 2 ambassadors, and 80 people in sessions of 12 make 7 sessions. Two people with 2 hours give 4.
    const p = prog([dep('A', 200)], many(2, 'A', { agreed: 2 }))
    expect(gate(p, p.depts[0])).toMatchObject({ onPaper: 2, ready: 2, needed: 2, sessions: 4, sessionsNeeded: 7, clear: false, blocks: ['Hours for 4 of 7 sessions'] })
  })
  it('holds a signed message whose words changed', () => {
    const p = prog([dep('A', 100, { signOff: 'changed' })], [amb('A')])
    expect(plan(p).steps).toEqual([{ kind: 'signOff', dept: 'A', hours: 0.5 }])
  })
  it('does not clear a department whose size is unknown', () => {
    const p = prog([dep('A', 0)], [amb('A')])
    expect(plan(p)).toMatchObject({ now: [], added: [], held: ['A'] })
  })
  it('lets a question wait three working days, not four', () => {
    const q = (days: number) => gate(prog([dep('A', 100, { question: { text: '?', days } })], [amb('A')]), dep('A', 100, { question: { text: '?', days } })).clear
    expect([q(3), q(4)]).toEqual([true, false])
  })
})

describe('the week', () => {
  it('shares one catch-up between departments', () => {
    // Each needs the 2 hour catch-up. Together that is 2 hours, not 4.
    const p = prog([dep('A', 100), dep('B', 100)], [amb('A', { trainer: false }), amb('B', { prompting: false })], 2)
    const w = plan(p)
    expect(w.added.sort()).toEqual(['A', 'B'])
    expect(w.hours).toBe(2)
    expect(w.steps).toHaveLength(1)
  })
  it('takes the set with the most people, not the biggest department', () => {
    // A: 300 people, 3 approvals, 1.5 h. B and C: 200 people, 2 approvals, 1 h each. With 2 h B and C reach 400.
    const p = prog([dep('A', 300), dep('B', 200), dep('C', 200)], [...many(3, 'A', { approved: false }), ...many(2, 'B', { approved: false }), ...many(2, 'C', { approved: false })], 2)
    expect(plan(p).added.sort()).toEqual(['B', 'C'])
    expect(plan({ ...p, hours: 1.5 }).added).toEqual(['A'])
  })
  it('a department that must go pushes others out', () => {
    const p = prog([dep('A', 300, { must: true }), dep('B', 200), dep('C', 200)], [...many(3, 'A', { approved: false }), ...many(2, 'B', { approved: false }), ...many(2, 'C', { approved: false })], 2)
    expect(plan(p)).toMatchObject({ added: ['A'], hours: 1.5, missed: null })
    const w = plan({ ...p, hours: 1 })
    expect(w.missed).toEqual({ must: ['A'], hours: 1.5 })
    expect(w.added).toHaveLength(1)
  })
  it('borrows only what the lender can spare', () => {
    // B needs 1 ambassador and 4 sessions and has nobody. A (100 people) has 2 and can lend one, not both.
    const p = prog([dep('A', 100), dep('B', 100), dep('C', 100)], many(2, 'A'), 10)
    const w = plan(p)
    expect(w.steps).toHaveLength(1)
    expect(w.steps[0]).toMatchObject({ kind: 'borrow', from: 'A' })
    expect(w.held).toHaveLength(1)
  })
  it('finds another way when a call leads nowhere', () => {
    const p = prog([dep('A', 100), dep('B', 100)], [amb('A'), amb('A', { hours: [0, 0] }), amb('B', { hours: [0, 0] }), amb('B', { approved: false, trainer: false })], 4)
    const first = plan(p)
    expect(first.steps.map(s => s.kind)).toEqual(['call'])
    const after = settle(p, first.steps[0], false)
    expect(after.spent).toBe(0.5)
    expect(plan(after).steps.map(s => s.kind)).toEqual(['approval', 'catchUp'])
    // The manager says no as well: nobody is left, so B waits.
    const last = plan(settle(after, plan(after).steps[0], false))
    expect(last.held).toEqual(['B'])
    expect(whyHeld(settle(after, plan(after).steps[0], false), 'B')).toContain('0 of 1 ambassadors')
  })
  it('a cancelled catch-up closes that way in', () => {
    const p = prog([dep('A', 100)], [amb('A', { trainer: false })])
    expect(plan(settle(p, plan(p).steps[0], false)).held).toEqual(['A'])
  })
  it('works through a plan until every added department is clear', () => {
    let p = prog([dep('A', 300, { signOff: 'waiting' }), dep('B', 200, { question: { text: '?', days: 5 } })], [...many(3, 'A', { trainer: false }), ...many(2, 'B', { hours: [0, 0] })], 9)
    const goal = plan(p)
    for (let i = 0; i < 20 && plan(p).steps.length; i++) p = settle(p, plan(p).steps[0], true)
    expect(p.spent).toBe(goal.hours)
    expect(plan(p).now.sort()).toEqual(['A', 'B'])
  })
  it('counts who would look for a seat when everybody gets the message', () => {
    // 40 of 100 want a seat. A has 5 sessions of 12, so all fit. B has none.
    const p = prog([dep('A', 100), dep('B', 100, { signOff: 'waiting' })], [amb('A')])
    expect(sendToAll(p)).toEqual({ noSeat: 40, unsigned: 1, unanswered: 0 })
  })
})

describe('what the screen says about it', () => {
  it('says whether a waiting department costs too much or only brings in too few', () => {
    const p = prog([dep('A', 300), dep('B', 100)], [...many(3, 'A', { approved: false }), amb('B', { approved: false })], 1.5)
    expect(plan(p).added).toEqual(['A'])
    expect(whyHeld(p, 'B')).toBe('Its cheapest way in takes 0.5 hours. You have 1.5, and they bring in more people elsewhere.')
    expect(whyHeld({ ...p, hours: 1 }, 'A')).toBe('Its cheapest way in takes 1.5 hours. You have 1.')
  })
  it('takes back a step and keeps the fields you changed after it', () => {
    const p = prog([dep('A', 200)], [amb('A'), amb('A', { approved: false })], 4)
    const later = settle(p, plan(p).steps[0], true)
    const back = undo(p, { ...later, hours: 6, send: '2027-03-04', settings: { ...S, seats: 20 }, depts: [{ ...later.depts[0], people: 150, must: true }] })
    expect(back).toMatchObject({ hours: 6, spent: 0, send: '2027-03-04', settings: { seats: 20 }, depts: [{ people: 150, must: true }] })
    expect(back.people).toEqual(p.people)
  })
})

describe('against trying everything', () => {
  let seed = 7
  const rnd = (k: number) => { seed = (seed * 1103515245 + 12345) % 2147483648; return Math.floor((seed / 2147483648) * k) }
  /** Tries every set of repairs, person by person, with none of the shortcuts of the planner. */
  function brute(p: Program) {
    let best = { people: -1, hours: 0 }
    const able = p.people.filter(ready), fixable = p.people.filter(x => !ready(x))
    const places = p.depts.map(d => d.name)
    const clearNow = new Set(p.depts.filter(d => gate(p, d).clear).map(d => d.name))
    const lendable = able.filter(x => clearNow.has(x.dept))
    const walk = (i: number, moved: Person[], lent: number) => {
      if (i < lendable.length) {
        for (const to of places) if (to === lendable[i].dept || !clearNow.has(to)) walk(i + 1, [...moved, { ...lendable[i], dept: to }], lent + (to === lendable[i].dept ? 0 : 1))
        return
      }
      for (let bits = 0; bits < 1 << fixable.length; bits++) {
        const fixed = fixable.filter((_, k) => (bits >> k) & 1)
        const hours = lent * COST.borrow + fixed.reduce((h, x) => h + (x.approved ? 0 : COST.approval) + (quiet(x) ? COST.call : 0), 0) + (fixed.some(x => !trained(x)) ? COST.catchUp : 0)
        const all = [...moved, ...able.filter(x => !clearNow.has(x.dept)), ...fixed.map(x => ({ ...x, approved: true, prompting: true, coaching: true, trainer: true, back: true }))]
        // A department lends only what it can spare today, not what a repair might bring back.
        const today = [...moved, ...able.filter(x => !clearNow.has(x.dept))]
        if (p.depts.some(d => clearNow.has(d.name) && !gate(p, d, today).clear)) continue
        const from = (d: string) => moved.filter((x, k) => x.dept === d && lendable[k].dept !== d).length
        const ok = p.depts.map(d => gate(p, d, all).clear && from(d.name) <= MAX_BORROWED)
        if (p.depts.some((d, k) => clearNow.has(d.name) && !ok[k]) || hours > p.hours) continue
        const people = p.depts.reduce((s, d, k) => s + (ok[k] ? d.people : 0), 0)
        if (people > best.people || (people === best.people && hours < best.hours)) best = { people, hours }
      }
    }
    walk(0, [], 0)
    return best
  }
  it('finds the same best week in 150 random programs', () => {
    for (let t = 0; t < 150; t++) {
      const depts = ['A', 'B', 'C'].map(x => dep(x, 100 * (1 + rnd(2))))
      const people = depts.flatMap(d => many(1 + rnd(3), d.name).map(p => ({
        ...p, agreed: 2 + rnd(3), approved: rnd(4) > 0, trainer: rnd(4) > 0, hours: (rnd(4) ? [3, 3] : [0, 0]) as [number, number]
      })))
      const p = prog(depts, people, rnd(8) / 2)
      const w = plan(p), b = brute(p)
      expect({ t, people: w.people, hours: w.hours }).toEqual({ t, ...b })
    }
  })
  it('proves the best week for 30 departments and 1000 ambassadors', () => {
    const depts = Array.from({ length: 30 }, (_, i) => dep('D' + i, 100 * (1 + rnd(66)), { signOff: rnd(5) ? 'yes' : 'waiting' }))
    const people = Array.from({ length: 1000 }, () => amb('D' + rnd(30), { approved: rnd(5) > 0, trainer: rnd(5) > 0, agreed: 2 + rnd(3), hours: rnd(6) ? [3, 3] : [0, 0] }))
    for (const hours of [4, 10, 20]) expect(plan(prog(depts, people, hours)).proven).toBe(true)
  })
})
