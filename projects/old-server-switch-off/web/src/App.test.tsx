import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { decode, redact, type Case, type Item, type Verdict } from './api'
import { App } from './App'
import { nextStep } from './words'

const files = { dhcp: 'x' }
const sampleCase: Case = {
  old: { name: 'DC01', ip: '10.20.0.10' }, new: { name: 'DC03', ip: '10.20.0.12' }, domain: 'corp.example',
  start: '2027-01-11', off: '2027-01-15', hand_days: 3, takes_address: false, marks: {}, files, later: {}, later_on: null,
}
const item = (state: Item['state'], ready = '2027-01-19'): Item => ({
  finding: { key: 'dhcp:server:6', source: 'dhcp', place: 'Server options', value: '10.20.0.10', how: 'address',
    breaks: 'Office PCs find no names.', level: 'stops', wait: 691200, wait_why: 'a lease lasts 8 days', by_hand: false,
    new: '10.20.0.12', change: 'Set-X', check: 'Get-X', undo: 'Set-Y', follows: '' },
  state, why: 'Because.', changed: state === 'open' ? null : '2027-01-11', ready, change_by: '2027-01-07', blocks: true, new_in_later: false,
})
const verdict = (over: Partial<Verdict> = {}): Verdict => ({
  answer: 'no', items: [item('open')], earliest: '2027-01-19', held_by: 'dhcp:server:6', gaps: [], warnings: [], errors: {}, aliases: {}, ...over,
})

let sent: Case[] = []
let down = false
beforeEach(() => {
  localStorage.clear()
  sent = []
  down = false
  vi.stubGlobal('fetch', async (path: string, init?: RequestInit) => {
    if (path === '/api/sample') {
      return Response.json({ case: sampleCase, after: { later: { dhcp: 'y' }, later_on: '2027-01-13' }, sources: { dhcp: 'DHCP export' }, blind: [] })
    }
    if (down) throw new TypeError('network')
    const c = JSON.parse(String(init!.body)) as Case
    sent.push(c)
    const marked = 'dhcp:server:6' in c.marks
    if (marked && c.off >= '2027-01-19') return Response.json(verdict({ answer: 'yes', items: [{ ...item('clear'), blocks: false }] }))
    return Response.json(verdict({ items: [item(marked ? 'waiting' : 'open')] }))
  })
})
afterEach(cleanup)

test('the guided path goes from no to yes', async () => {
  const user = userEvent.setup()
  render(<App />)
  await screen.findByText('No.')
  await user.click(screen.getByRole('button', { name: 'Mark all 1 as changed on Mon 11 Jan' }))
  await user.click(await screen.findByRole('button', { name: 'Load the files from Wed 13 Jan' }))
  await user.click(await screen.findByRole('button', { name: 'Move the switch-off to Tue 19 Jan' }))
  await screen.findByText('Yes.')
  screen.getByRole('button', { name: 'Download the change plan' })
  expect(sent.at(-1)).toMatchObject({ off: '2027-01-19', later_on: '2027-01-13', marks: { 'dhcp:server:6': '2027-01-11' } })
})

test('a dead server keeps the last answer and says so', async () => {
  const user = userEvent.setup()
  render(<App />)
  await screen.findByText('No.')
  down = true
  await user.click(screen.getByRole('radio', { name: 'takes over 10.20.0.10' }))
  expect((await screen.findByRole('alert')).textContent).toContain('did not answer')
  screen.getByText('No.')
})

test('a refused entry never stands above an old answer', async () => {
  render(<App />)
  await screen.findByText('No.')
  down = true
  fireEvent.change(screen.getByLabelText('Switch off on'), { target: { value: '2027-01-02' } })
  expect((await screen.findByRole('alert')).textContent).toContain('last one that was checked')
  screen.getByRole('heading', { name: 'Can DC01 be switched off on Friday 15 January?' })
})

test('refused files keep the boxes open and say why', async () => {
  const user = userEvent.setup()
  render(<App />)
  await user.click(await screen.findByRole('button', { name: 'Use your own files' }))
  down = true
  await user.click(screen.getByRole('button', { name: 'Check these files' }))
  await waitFor(() => expect(screen.getAllByText(/did not answer/)).toHaveLength(2))
  screen.getByRole('textbox', { name: 'DHCP export' })
})

test('a reload keeps the marks, and a reset takes them away', async () => {
  const user = userEvent.setup()
  const { unmount } = render(<App />)
  await user.click(await screen.findByRole('button', { name: /^Mark all/ }))
  await screen.findByRole('button', { name: /^Load the files/ })
  unmount()
  render(<App />)
  await screen.findByRole('button', { name: /^Load the files/ })
  await user.click(screen.getByRole('button', { name: 'Reset sample data' }))
  await screen.findByRole('button', { name: /^Mark all/ })
})

test('own files go out without their secrets', async () => {
  const user = userEvent.setup()
  render(<App />)
  await user.click(await screen.findByRole('button', { name: 'Use your own files' }))
  const box = screen.getByRole('textbox', { name: 'DHCP export' })
  await user.clear(box)
  await user.click(box)
  await user.paste('<Shared_Secret dt:dt="string">hunter2</Shared_Secret>')
  await user.click(screen.getByRole('button', { name: 'Check these files' }))
  await waitFor(() => expect(sent.at(-1)!.files.dhcp).toContain('>removed<'))
  expect(JSON.stringify(sent.at(-1)) + localStorage.getItem('switch-off-v1')).not.toContain('hunter2')
})

test('the buttons say how many changes and which day', () => {
  const many = (n: number, state: Item['state']) => Array.from({ length: n }, () => item(state))
  expect(nextStep(sampleCase, verdict({ items: many(24, 'open') }), null).label).toBe('Mark all 24 as changed on Mon 11 Jan')
  const later = { ...sampleCase, later_on: '2027-01-13' }
  expect(nextStep(later, verdict({ items: many(2, 'denied') }), null).label).toBe('Correct the 2 missed, on Thu 14 Jan')
})

test('missed changes are corrected on the day after the later files', () => {
  const next = nextStep({ ...sampleCase, later_on: '2027-01-13' }, verdict({ items: [item('denied')] }), '2027-01-13')
  expect(next).toMatchObject({ do: 'mark', on: '2027-01-14', keys: ['dhcp:server:6'] })
})

test('redact keeps what the check needs', () => {
  expect(redact('set private-key "-----BEGIN\nabc\n-----END"\nset ip 10.0.0.1')).toBe('set private-key removed\nset ip 10.0.0.1')
  expect(redact('  set secret ENC abc\n  set server "10.0.0.1"\n  set psksecret x')).toBe('  set secret removed\n  set server "10.0.0.1"\n  set psksecret removed')
  expect(redact('<a cpassword="zzz" path="\\\\dc01\\x"/>')).toBe('<a cpassword="removed" path="\\\\dc01\\x"/>')
})

test('files from Windows tools are read in either encoding', () => {
  const wide = (t: string) => new Uint8Array([...t].flatMap(c => [c.charCodeAt(0), 0]))
  expect(decode(new Uint8Array([0xff, 0xfe, ...wide('<GPO>')])).trim()).toBe('<GPO>')
  expect(decode(wide('PDC dc01'))).toBe('PDC dc01')
  expect(decode(new TextEncoder().encode('PDC dc01'))).toBe('PDC dc01')
})
