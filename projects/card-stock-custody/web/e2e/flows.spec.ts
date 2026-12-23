import { expect, test, type Page } from '@playwright/test'

test.beforeEach(async ({ page, request }) => {
  await request.post('/api/reset')
  await page.goto('/')
})

const scanView = (page: Page) => page.getByRole('button', { name: 'Scan cards' }).click()
const add = async (page: Page, code: string) => {
  await page.getByLabel('Card barcode').fill(code)
  await page.getByRole('button', { name: 'Add', exact: true }).click()
}

test('a barcode read by the camera is received into stock', async ({ page }) => {
  await scanView(page)
  await page.getByRole('button', { name: 'Use camera' }).click()
  await expect(page.getByText('PC-900100')).toBeVisible({ timeout: 20_000 })
  await page.getByRole('button', { name: 'Save receipt (1)' }).click()
  await expect(page.getByRole('status')).toHaveText('Received 1 card into stock.')
})

test('a card held elsewhere is flagged and cannot be sent', async ({ page }) => {
  await scanView(page)
  await page.getByRole('button', { name: 'Transfer', exact: true }).click()
  await page.getByLabel('Send to').selectOption({ label: 'MV Cape Meridian' })
  await add(page, 'PC-000003')
  await expect(page.getByText('held at Rotterdam port office, not here')).toBeVisible()
  await page.getByRole('button', { name: 'Send transfer (1)' }).click()
  await expect(page.getByRole('alert')).toContainText('Nothing was saved')
})

test('a short delivery shows the missing card on the dashboard', async ({ page }) => {
  await page.getByRole('button', { name: 'Check in' }).click()
  await page.getByRole('button', { name: 'Add sample cards' }).click()
  await page.getByRole('button', { name: 'Remove PC-000066' }).click()
  await page.getByRole('button', { name: 'Check in delivery (7)' }).click()
  await expect(page.getByRole('status')).toContainText('1 recorded as missing: PC-000066')
  await page.getByRole('button', { name: 'Dashboard' }).click()
  await expect(page.getByTestId('missing')).toHaveText('2')
})

test('destroying a card needs a witness and leaves a history', async ({ page }) => {
  await scanView(page)
  await page.getByRole('button', { name: 'Destroy', exact: true }).click()
  await add(page, 'PC-000070')
  await page.getByLabel('Reason').fill('damaged')
  await page.getByRole('button', { name: 'Destroy cards (1)' }).click()
  await expect(page.getByRole('alert')).toHaveText('A witness must be named.')
  await page.getByLabel('Witness').fill('Petra')
  await page.getByRole('button', { name: 'Destroy cards (1)' }).click()
  await expect(page.getByRole('status')).toContainText('Destroyed 1 card')
  await page.getByRole('button', { name: 'Back office' }).click()
  await page.getByLabel('Barcode').fill('PC-000070')
  await page.getByRole('button', { name: 'Search' }).click()
  await expect(page.getByTestId('history').locator('tbody tr')).toHaveCount(2)
})

test('the old screen cannot be used while sample data is resetting', async ({ page }) => {
  await page.route('**/api/reset', async (route) => {
    await new Promise((done) => setTimeout(done, 1000))
    await route.continue()
  })
  await page.getByRole('button', { name: 'Reset sample data' }).click()
  await expect(page.getByRole('button', { name: 'Check in' })).toBeHidden()
  await expect(page.getByRole('button', { name: 'Check in' })).toBeVisible()
})

test('no sideways scrolling on a phone', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 800 })
  const width = () => page.evaluate(() => document.documentElement.scrollWidth)
  await expect(page.getByTestId('on-hand')).toBeVisible()
  await expect(page.locator('tbody tr').first()).toBeVisible()
  expect(await width()).toBe(390)
  await scanView(page)
  await page.getByRole('button', { name: 'Show barcodes to scan' }).click()
  await expect(page.locator('svg.barcode')).toHaveCount(3)
  expect(await width()).toBe(390)
  await page.getByRole('button', { name: 'Back office' }).click()
  await expect(page.getByTestId('history')).toBeVisible()
  expect(await width()).toBe(390)
})
