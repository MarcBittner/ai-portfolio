// @vitest-environment jsdom
import { cleanup, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import axe from 'axe-core'
import { afterEach, beforeAll, beforeEach, expect, it, vi } from 'vitest'
import { Desk } from './App'
import { setUpGrid, zone } from './testdata'

vi.mock('./MapView', () => ({ MapView: ({ label }: { label: string }) => <div role="region" aria-label={label} /> }))

const study = { zone, river: [], main: [], local: [] }
const press = async (name: string | RegExp) => userEvent.click(screen.getByRole('button', { name }))
const counts = () => screen.getByRole('region', { name: /list so far/ }).textContent

beforeAll(setUpGrid)
beforeEach(() => sessionStorage.clear())
afterEach(cleanup)

it('walks from the first file to a complete list', async () => {
  render(<Desk study={study} />)
  expect(counts()).toContain('23 not on the list yet')
  await press('Correct and add 5 sites, hold 1')
  await press('Next file: Clinics')
  await press('Correct and add 6 sites')
  await press('Next file: Shelters')
  expect(screen.queryByRole('button', { name: /and add/ })).toBeNull()
  await press('Mark as returned to sender')
  await press('Load the corrected file')
  await press('Accept and add 4 sites')
  await press('Next file: Water sites')
  await press('Correct and add 6 sites, hold 1')
  expect(counts()).toContain('17 facilities to tell to leave')
  await press('It is NAD27 longitude and latitude')
  expect(counts()).toContain('18 facilities to tell to leave')
})

it('keeps the work over a reload, and Reset clears it', async () => {
  const first = render(<Desk study={study} />)
  await press(/^Correct and add/)
  first.unmount()
  render(<Desk study={study} />)
  expect(counts()).toContain('17 not on the list yet')
  await press('Reset sample data')
  expect(counts()).toContain('23 not on the list yet')
})

it('leaves the keyboard on the open file after a decision', async () => {
  render(<Desk study={study} />)
  await press(/^Correct and add/)
  await waitFor(() => expect(document.activeElement?.id).toBe('verdict-title'))
  await press('Next file: Clinics')
  await press(/^Correct and add/)
  await waitFor(() => expect(document.activeElement?.id).toBe('verdict-title'))
})

it('refuses a margin that is no number and keeps the last good one', async () => {
  render(<Desk study={study} />)
  const box = screen.getByRole('textbox', { name: /Also tell sites within/ })
  await userEvent.clear(box)
  await userEvent.type(box, '-5')
  expect(within(screen.getByRole('region', { name: 'Table of the evacuation list' })).getAllByRole('row').length).toBe(15)
  expect(screen.getByRole('alert').textContent).toMatch(/still uses 0 m/)
})

it('has no accessibility fault axe can find without a layout, on each kind of file', async () => {
  const { container } = render(<Desk study={study} />)
  for (const name of [/^Care homes/, /^Clinics/, /^Shelters/, /^Water sites/]) {
    await press(name)
    const { violations } = await axe.run(container, {
      runOnly: ['wcag2a', 'wcag2aa', 'wcag21aa'],
      rules: { 'color-contrast': { enabled: false } },
    })
    expect(violations.map((v) => `${v.id}: ${v.nodes[0].html}`)).toEqual([])
  }
})
