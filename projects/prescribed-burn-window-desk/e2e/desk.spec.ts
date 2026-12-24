import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

test("the map is drawn", async ({ page }) => {
  await page.goto("/");
  await expect.poll(async () => (await page.locator(".esri-view-root").boundingBox())?.height, { timeout: 30_000 }).toBeGreaterThan(200);
});

test("request and approve an ignition", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Request ignition" }).click();
  await expect(page.getByRole("alert").filter({ hasText: "Ignition requested for Aspen Draw" })).toBeVisible();
  await page.getByRole("combobox", { name: "Your role" }).click();
  await page.getByRole("option", { name: "Fire management officer" }).click();
  await page.getByRole("button", { name: "Approve ignition" }).click();
  await expect(page.getByText("Record the mitigation")).toBeVisible();
  await page.getByLabel("Smoke mitigation or reason").fill("Stop lighting by 11 and tell the school");
  await page.getByRole("button", { name: "Approve ignition" }).click();
  await expect(page.getByRole("table", { name: "Decision log entries" })).toContainText("Approved ignition");
});

test("no serious accessibility faults and no sideways scroll on a phone", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await expect(page.getByRole("table", { name: "Burn units" })).toContainText("Aspen Draw");
  const found = await new AxeBuilder({ page }).exclude(".esri-view").analyze();
  expect(found.violations.filter((v) => v.impact === "serious" || v.impact === "critical").map((v) => `${v.id}: ${v.nodes[0]?.target}`)).toEqual([]);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(390);
});
