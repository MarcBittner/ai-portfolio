import { describe, expect, it } from 'vitest'
import { load, missing, read, write } from './directory'
import { answerBy, windowEnd } from './api'
import { gate, plan, settle } from './rules'
import { sample } from './sample'

const HEAD = 'Name,Department,Manager approval,Prompting,Peer coaching,Train the trainer,Agreed hours,Hours last week,Hours week before\n'

describe('directory', () => {
  it('comes back the same after a copy to a sheet and back', () => {
    for (const p of sample()) {
      const back = load(p, read(write(p.people)).people)
      expect(back.depts).toEqual(p.depts)
      expect(back.people.map(({ id: _, ...x }) => x)).toEqual(p.people.map(({ id: _, ...x }) => x))
      expect(plan(back).added).toEqual(plan(p).added)
    }
  })
  it('reads commas, quotes and a decimal comma in a semicolon file', () => {
    expect(read(HEAD + '"Cole, Mateo",Sales,yes,yes,yes,no,4,"2,5",3').people[0]).toMatchObject({ name: 'Cole, Mateo', trainer: false, hours: [2.5, 3] })
    expect(read(HEAD.replaceAll(',', ';') + 'A;Sales;Yes;x;done;TRUE;3;2,5;0').people[0]).toMatchObject({ approved: true, trainer: true, hours: [2.5, 0] })
  })
  it('names the line of each fault', () => {
    expect(read(HEAD + 'A,Sales,maybe,yes,yes,yes,4,1,1\n,Sales,yes,yes,yes,yes,x,1,1\nA,Sales,yes,yes,yes,yes,4,1,1').errors).toEqual([
      'Line 2: Manager approval is "maybe". Use yes or no.', 'Line 3: the name is empty.',
      'Line 3: Agreed hours is "x". Use a number from 0 to 20.', 'Line 4: A is already on line 2.'])
    expect(read('').errors[0]).toContain('column names')
    expect(read(HEAD).errors[0]).toContain('no ambassador')
    expect(read('Name,Department\nA,B').errors[0]).toContain('Manager approval')
  })
  it('keeps a department that has no ambassador yet', () => {
    const r = read(HEAD + 'A,Sales,yes,yes,yes,yes,4,1,1\n,Design,,,,,,,')
    expect(r).toMatchObject({ errors: [], empty: ['Design'] })
    expect(r.people).toHaveLength(1)
    const p = load(sample()[0], r.people, r.empty)
    expect(p.depts.map(d => d.name)).toEqual(['Sales', 'Design'])
    const again = read(write(p.people, p.depts))
    expect(load(p, again.people, again.empty).depts).toEqual(p.depts)
  })
  it('names the departments that a new directory leaves out', () => {
    expect(missing(sample()[1], read(HEAD + 'A,claims,yes,yes,yes,yes,4,1,1\n,Actuarial,,,,,,,'))).toEqual(['Underwriting', 'Broker Service', 'Compliance'])
  })
  it('does not take a sign-off for granted', () => {
    expect(load(sample()[0], read(HEAD + 'B,Design,yes,yes,yes,yes,4,1,1').people).depts[0].signOff).toBe('waiting')
  })
  it('asks for the size of a department it does not know', () => {
    const p = load(sample()[0], read(HEAD + 'A,sales,yes,yes,yes,yes,4,1,1\nB,Design,yes,yes,yes,yes,4,1,1').people)
    expect(p.depts.map(d => [d.name, d.people])).toEqual([['Sales', 1100], ['Design', 0]])
    expect(gate(p, p.depts[1]).clear).toBe(false)
  })
})

describe('dates', () => {
  it('asks for answers on the last working day before the message', () => {
    expect(['2027-02-25', '2027-03-01', '2027-02-28'].map(answerBy)).toEqual(['Wednesday 24 February', 'Friday 26 February', 'Friday 26 February'])
  })
  it('counts sessions in the two weeks after the message', () => expect(windowEnd('2027-02-25')).toBe('Thursday 11 March'))
})

describe('sample week, worked out by hand', () => {
  const p = sample()[0]
  it('opens with two of eight departments clear', () => {
    expect(plan(p)).toMatchObject({ now: ['Operations', 'Marketing'], hours: 4 })
    // Finance has its 6 ambassadors. They agreed to 3, 2, 2, 3, 3 and 2 hours: 4 + 2 + 2 + 4 + 4 + 2 = 18 sessions, 20 are needed.
    expect(gate(p, p.depts[3]).blocks).toEqual(['Hours for 18 of 20 sessions'])
  })
  it('changes the plan when the first call leads nowhere', () => {
    const w = plan(p), next = settle(p, w.steps[0], false)
    expect(w.steps[0].kind).toBe('call')
    expect(plan(next).added).not.toEqual(w.added)
  })
})
