import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

test("the yellow button blocks Publish until Apply fix, the fixed page has no serious violations", async ({ page }) => {
  await page.goto("/");
  const preview = page.frameLocator("iframe[title^='Sandboxed preview']");
  await expect(preview.getByRole("button", { name: "Create account" })).toBeVisible();

  await page.locator("#g-yellow").click();
  await expect(page.getByText(/set prop n\d+\.tone = "warning"/)).toBeVisible();
  await page.locator("[data-tab=gate]").click();
  await expect(page.locator("#publish")).toBeDisabled();
  await expect(page.getByTestId("gate-status")).toContainText("Publish is blocked");
  await expect(page.locator("[data-rule=contrast]")).toBeVisible();

  await page.locator("[data-fix=contrast]").click();
  await expect(page.locator("#publish")).toBeEnabled();

  const result = await new AxeBuilder({ page: page as unknown as ConstructorParameters<typeof AxeBuilder>[0]["page"] }).analyze();
  const serious = result.violations.filter((v) => v.impact === "serious" || v.impact === "critical");
  expect(serious.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(", ")}`)).toEqual([]);

  await page.locator("#publish").click();
  await expect(page.locator("#publish")).toBeDisabled();

  await page.locator("[data-tab=build]").click();
  const fixed = page.frameLocator("iframe[title^='Sandboxed preview']").getByRole("button", { name: "Create account" });
  await expect(fixed).toHaveCSS("background-color", "rgb(146, 64, 14)");
  await expect(page.locator("iframe[title^='Sandboxed preview']")).toHaveAttribute("sandbox", "allow-scripts");
});

test("a raw colour and an unregistered component are rejected in the step log, and the page is unchanged", async ({ page }) => {
  await page.goto("/");
  const preview = page.frameLocator("iframe[title^='Sandboxed preview']");
  await expect(preview.getByRole("button", { name: "Create account" })).toBeVisible();
  await page.locator("#x-hex").click();
  await expect(page.getByText(/raw colour #ff00ff is not allowed/)).toBeVisible();
  await page.locator("#g-carousel").click();
  await expect(page.getByText(/"Carousel" is not registered/)).toBeVisible();
  await expect(preview.getByRole("button", { name: "Create account" })).toHaveCSS("background-color", "rgb(29, 78, 216)");
});

test("rollback restores the prior tree and the gallery stays windowed", async ({ page }) => {
  await page.goto("/");
  await page.locator("#g-yellow").click();
  await page.locator("[data-tab=gate]").click();
  await page.locator("[data-fix=contrast]").click();
  await page.locator("#publish").click();
  await page.locator("[data-tab=apps]").click();
  await expect(page.getByTestId("diff")).toContainText("caution");
  await page.locator("[data-rollback]").first().click();
  await page.locator("[data-tab=build]").click();
  await expect(page.frameLocator("iframe[title^='Sandboxed preview']").getByRole("button", { name: "Create account" })).toHaveCSS("background-color", "rgb(29, 78, 216)");
  await page.locator("[data-tab=apps]").click();
  await expect(page.locator(".gallery-row").first()).toBeVisible();
  expect(await page.locator(".gallery-row").count()).toBeLessThan(200);
});

test("health endpoint answers 200", async ({ request }) => {
  const res = await request.get("/health");
  expect(res.status()).toBe(200);
  const budget = await (await request.get("/api/budget")).json();
  expect(budget.jsGzipBytes).toBeGreaterThan(0);
  expect(budget.jsGzipBytes).toBeLessThanOrEqual(200 * 1024);
});
