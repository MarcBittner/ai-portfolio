import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import axe from 'axe-core'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import type { Board, Report, Try, Verdict } from './api'
import { App } from './App'
import { chance, overrule, reply, tag } from './words'

const report: Report = {
  id: 'BUG-101', title: 'Wrong refund time', team: 'Night team', severity: 'Minor', build: '4.2.0', key: 'qa-full',
  question: 'How many days?', expected: '14 days', actual: '30 days', seen: 2, of: 10, clean_before: 3, closed: true,
  fault: 'wrong-refund-window', text: 'Not every time.', needed: 18,
}
const open: Verdict = {
  state: 'open', why: 'Too few.', seen: 2, of: 10, clean: 3, other_key: 0, needed: 18, hidden: 0.453, more: 15, try_build: '4.2.0',
  try_key: 'qa-full', faults: [], severity: '', severity_why: '', duplicate_of: null,
}
const proven: Verdict = { ...open, state: 'confirmed', why: 'Failed.', more: 0, try_build: '', try_key: '', faults: ['wrong-refund-window'], severity: 'Major', severity_why: 'Harm.' }
const bad: Try = { build: '4.2.0', key: 'qa-full', status: 200, answer: 'within 30 days', answered_by: 'rules', faults: ['wrong-refund-window'] }

let down = false
let missing = 15
let held: Promise<void> | undefined
let posted: { url: string; body: any }[] = []
beforeEach(() => {
  sessionStorage.clear()
  history.replaceState(null, '', '/')
  down = false
  missing = 15
  held = undefined
  posted = []
  vi.stubGlobal('fetch', async (url: string, init?: RequestInit) => {
    const body = init ? JSON.parse(String(init.body)) : null
    posted.push({ url, body })
    if (down) throw new TypeError('network')
    const failed = body?.runs?.['BUG-101']?.some((r: Try) => r.faults.length)
    const board: Board = { verdicts: { 'BUG-101': failed ? proven : { ...open, more: missing } }, release: failed ? 'no' : 'unknown', why: 'Because.' }
    return (url === '/api/try' && (await held), Response.json(url === '/api/start' ? { reports: [report], model: false } : url === '/api/try' ? [bad] : board))
  })
})
afterEach(cleanup)
const press = async (name: string | RegExp) => userEvent.click(await screen.findByRole('button', { name }))

it('shows the early close, runs what is missing, and lets a person overrule a check', async () => {
  const { container } = render(<App />)
  await press('Run 15 tries on 4.2.0')
  expect(posted.find((p) => p.url === '/api/try')!.body).toEqual({ report: 'BUG-101', build: '4.2.0', key: 'qa-full', count: 15 })
  expect(await screen.findByText(/must not go out/)).toBeTruthy()
  const { violations } = await axe.run(container, { runOnly: ['wcag2a', 'wcag2aa'], rules: { 'color-contrast': { enabled: false } } })
  expect(violations.map((v) => v.id)).toEqual([])
  await press('Try 1: call it clean')
  expect(await screen.findByText(/is not decided/)).toBeTruthy()
  expect(screen.getByText('changed by you')).toBeTruthy()
})

it('keeps the tries when the server is gone, and goes on when it is back', async () => {
  render(<App />)
  await press('Run 1 try')
  expect(await screen.findByText(/must not go out/)).toBeTruthy()
  down = true
  await press('Run 1 try')
  expect((await screen.findByRole('alert')).textContent).toMatch(/Your tries are still here/)
  expect(screen.getByText('within 30 days')).toBeTruthy()
  down = false
  await press('Run 1 try')
  await vi.waitFor(() => expect(screen.getAllByText('within 30 days')).toHaveLength(2))
  expect(screen.queryByRole('alert')).toBeNull()
})

it('keeps the work over a reload until Reset', async () => {
  const first = render(<App />)
  await press('Run 1 try')
  await screen.findByText(/must not go out/)
  first.unmount()
  render(<App />)
  expect(await screen.findByText(/must not go out/)).toBeTruthy()
  await press('Reset sample data')
  expect(await screen.findByText(/is not decided/)).toBeTruthy()
})

it('words a chance without rounding it to nothing or to certainty', () => {
  expect([1, 0.996, 0.453, 0.048, 0.004].map(chance)).toEqual(['100 in 100', '99 in 100', '45 in 100', '5 in 100', 'fewer than 1 in 100'])
})

it('calls a close early only on the build it was closed on', () => {
  expect(tag(report, open, '4.2.0').text).toBe('Closed too early')
  expect(tag(report, open, '4.2.1').text).toBe('Not settled')
  expect(tag(report, { ...proven, duplicate_of: 'BUG-1' }, '4.2.0').text).toBe('Same as BUG-1')
})

it('writes an answer with the steps to repeat and the new severity', () => {
  const text = reply(report, proven, '4.2.0')
  expect(text).toContain('Severity changed from Minor to Major')
  expect(text).toContain('build 4.2.0, key qa-full, ask "How many days?"')
  expect(reply(report, open, '4.2.0')).toContain('Please run 15 more tries')
})

it('puts the number that is missing on the button', async () => {
  missing = 2
  render(<App />)
  expect(await screen.findByRole('button', { name: 'Run 2 tries on 4.2.0' })).toBeTruthy()
})

it('does not let tries that were on their way land in a desk that was reset', async () => {
  let go = () => {}
  held = new Promise((r) => (go = r))
  render(<App />)
  await press('Run 1 try')
  await press('Reset sample data')
  go()
  await new Promise((r) => setTimeout(r, 50))
  expect(screen.queryByText('within 30 days')).toBeNull()
  expect(screen.getByText(/is not decided/)).toBeTruthy()
})

it('keeps the place in the address, so that Back returns to the reports', async () => {
  render(<App />)
  await press('Check your own report')
  expect(await screen.findByRole('heading', { name: 'Check your own report' })).toBeTruthy()
  expect(location.hash).toBe('#own')
  history.back()
  expect(await screen.findByRole('heading', { name: 'Wrong refund time' })).toBeTruthy()
})

it('gives back what the check found when a person takes the change back', () => {
  const other: Try = { ...bad, faults: ['other-player-data'] }
  const changed = { ...other, ...overrule(other, 'wrong-refund-window') }
  expect(changed.faults).toEqual([])
  expect(overrule(changed, 'wrong-refund-window')).toEqual({ faults: ['other-player-data'], overruled: false })
})
