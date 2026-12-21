import { expect, test } from "@playwright/test";

test("guided path: audit, pipeline report, release gate", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Audit broken variant" }).first().click();
  await expect(page.getByRole("status").first()).toContainText("button-name");

  await page.getByRole("tab", { name: "2. Pipeline" }).click();
  await expect(page.getByRole("row", { name: /vitest/ })).toContainText("pass");

  await page.getByRole("tab", { name: "4. Release gate" }).click();
  await page.getByRole("button", { name: "Run release gate" }).click();
  await expect(page.getByTestId("gate-result")).toContainText("Release: ship");
  await page.getByLabel(/TextField.*hand-written/).check();
  await page.getByRole("button", { name: "Run release gate" }).click();
  await expect(page.getByTestId("gate-result")).toContainText("Release: hold");
});
