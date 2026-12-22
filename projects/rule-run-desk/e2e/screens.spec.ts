import { expect, test } from '@playwright/test';


test('rule builder loads the 5 seeded rules, and the disclaimer', async ({ page }) => {
  await page.goto('/');
  await expect(page.locator('tr[data-rule]')).toHaveCount(5);
  await expect(page.locator('[data-t=disclaimer]')).toContainText('Not investment advice');
  await expect(page.locator('[data-t=disclaimer]')).toContainText('No AI model is called');

  await page.locator('#tpl').selectOption('stop-loss');
  await expect(page.locator('#f-name')).toHaveValue('Stop loss');
  await page.locator('#f-threshold').fill('0');
  await expect(page.locator('[data-t=rule-errors]')).toContainText('thresholdPct');
  await expect(page.locator('#save-rule')).toBeDisabled();
  await page.locator('#f-threshold').fill('9');
  await page.locator('#save-rule').click();
  await expect(page.locator('tr[data-rule]')).toHaveCount(6);
});

test('duplicate trigger shows one order row', async ({ page }) => {
  await page.goto('/');
  await page.locator('[data-tab=runlog]').click();
  await page.locator('#sel-rule').selectOption('r-dca');
  await page.locator('#b-fire').click();
  await expect(page.locator('tr[data-order]')).toHaveCount(1);
  await page.locator('#b-dup').click();
  await expect(page.locator('[data-t=log]')).toContainText('Same idempotency key');
  await expect(page.locator('tr[data-order]')).toHaveCount(1);
});

test('exchange timeout retries with backoff and still ends as one filled order', async ({ page }) => {
  await page.goto('/');
  await page.locator('[data-tab=runlog]').click();
  await page.locator('#b-timeout').click();
  await expect(page.locator('tr[data-order]')).toHaveCount(1);
  await expect(page.locator('tr[data-order]').first()).toContainText('backoff 500 ms');
  await expect(page.locator('tr[data-order]').first()).toHaveAttribute('data-status', 'filled');
});

test('the reconcile screen shows the late-fill mismatch and then the repair', async ({ page }) => {
  await page.goto('/');
  await page.locator('[data-tab=runlog]').click();
  await page.locator('#b-late').click();
  await expect(page.locator('tr[data-order]').first()).toHaveAttribute('data-status', 'submitted');
  await page.locator('[data-tab=reconcile]').click();
  await expect(page.locator('[data-mismatch]')).toHaveCount(1);
  await page.locator('[data-repair]').click();
  await expect(page.locator('[data-mismatch]')).toHaveCount(0);
  await expect(page.locator('[data-t=all-match]')).toBeVisible();
  await expect(page.locator('tr[data-kind=adjustment]')).toHaveCount(2);

  await page.locator('#bt-run').click();
  await expect(page.locator('[data-bt-result] svg[role=img]')).toBeVisible();
  await expect(page.locator('[data-t=bt-summary]')).toContainText('Buy-and-hold');
});

test('a compound rule saves and one trigger for 2000 customers stores each order once', async ({ page }) => {
  await page.goto('/');
  await page.locator('#tpl').selectOption('dip-oversold');
  await page.getByRole('button', { name: 'Save rule' }).click();
  await expect(page.locator('[data-t=rules]')).toContainText('AND RSI(14) of NMB is below 40');
  await page.locator('[data-tab=scale]').click();
  await page.locator('#sc-run').click();
  await expect(page.locator('[data-t=sc-stored]')).toHaveText('2000');
  await expect(page.locator('[data-t=sc-refused]')).toHaveText('2000');
});

test('no sideways scrolling at 390 px with the tables filled', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 800 });
  await page.goto('/');
  const width = () => page.evaluate(() => document.documentElement.scrollWidth);
  await expect(page.locator('tr[data-rule]').first()).toBeVisible();
  expect(await width()).toBe(390);
  await page.locator('[data-tab=runlog]').click();
  await page.locator('#b-timeout').click();
  await expect(page.locator('tr[data-order]').first()).toBeVisible();
  expect(await width()).toBe(390);
  for (const tab of ['scale', 'reconcile']) {
    await page.locator(`[data-tab=${tab}]`).click();
    expect(await width()).toBe(390);
  }
});

test('health answers 200', async ({ request }) => {
  const res = await request.get('/health');
  expect(res.status()).toBe(200);
});
