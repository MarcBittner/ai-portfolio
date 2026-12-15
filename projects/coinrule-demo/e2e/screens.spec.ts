import { expect, test } from '@playwright/test';

const AFFILIATION = 'Independent portfolio demo built for Coinrule; not affiliated with Coinrule and not their product.';

test('rule builder loads the 5 seeded rules, the disclaimers and the affiliation line', async ({ page }) => {
  await page.goto('/');
  await expect(page.locator('tr[data-rule]')).toHaveCount(5);
  await expect(page.locator('[data-t=disclaimer]')).toContainText('Not investment advice');
  await expect(page.locator('[data-t=ai-note]')).toContainText('nowhere');
  await expect(page.locator('[data-t=affiliation]')).toHaveText(AFFILIATION);
  await expect(page.getByText('Rules engine (no model)')).toBeVisible();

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

test('health answers 200', async ({ request }) => {
  const res = await request.get('/health');
  expect(res.status()).toBe(200);
});
