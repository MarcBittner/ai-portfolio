import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import axe from 'axe-core'
import { afterEach, expect, test, vi } from 'vitest'
import { App } from './App'
import { defaultDates } from './format'

const finding = { id: 'deposit-1', kind: 'Military deposit', blocking: true, title: 'Military time is not counted', detail: 'd', document: 'Deposit paid receipt', resolved: false, monthlyEffect: 420 }
const employee = {
  id: '100417', title: 'Claims examiner', plan: 'Fers', birthDate: '1970-06-15', sickLeaveHours: 0, legacyExtract: '01',
  service: [{ start: '1998-08-03', end: null, kind: 'Civilian', office: 'Claims', counted: true }],
  findings: [finding],
  milestones: { earliest: '2027-06-15', unreduced: '2028-07-01', at62: '2032-06-15' },
}
const estimate = { date: '2027-06-15', survivor: 'None', eligible: true, rule: 'Age 62 with 5 years', age: 62, serviceMonths: 300, high3: 1, ageReductionPercent: 0, monthly: 2500, supplementMonthly: 0, survivorMonthly: 0, steps: ['s'] }

function serve() {
  const calls: string[] = []
  vi.stubGlobal('fetch', async (path: string, init?: RequestInit) => {
    calls.push(`${init?.method} ${path}`)
    const body = path === '/api/employees' ? [employee]
      : path.endsWith('/estimates') ? [estimate, estimate, estimate]
      : init?.method === 'PUT' ? { ...employee, findings: [{ ...finding, resolved: true }] }
      : employee
    return new Response(JSON.stringify(body), { status: 200 })
  })
  return calls
}

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

test('filing stays closed until the record item is closed', async () => {
  const calls = serve()
  render(<App />)
  const file = await screen.findByRole('button', { name: 'Prepare filing with A' })
  expect(file).toHaveProperty('disabled', true)
  fireEvent.click(screen.getByRole('button', { name: 'I have the Deposit paid receipt' }))
  await screen.findByRole('button', { name: 'Undo' })
  expect(calls).toContain('PUT /api/employees/100417/corrections/deposit-1')
  expect((await screen.findByRole('button', { name: 'Prepare filing with A' }) as HTMLButtonElement).disabled).toBe(false)
})

test('the loaded screen has no accessibility violations that axe can find', async () => {
  serve()
  const { container } = render(<App />)
  await screen.findAllByText('$2,500 a month')
  const result = await axe.run(container, { rules: { 'color-contrast': { enabled: false } } })
  expect(result.violations.map((v) => v.id)).toEqual([])
})

test('three different dates are offered even when milestones coincide', () => {
  expect(defaultDates({ earliest: '2026-12-22', unreduced: '2026-12-22', at62: '2026-12-22' })).toEqual(['2026-12-22', '2027-12-22', '2028-12-22'])
})
