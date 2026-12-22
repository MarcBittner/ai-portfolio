import { spawn, type ChildProcess } from "node:child_process";
import AxeBuilder from "@axe-core/playwright";
import { chromium, type Browser, type Page } from "playwright";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

const port = 4100 + (process.pid % 500);
const base = `http://127.0.0.1:${port}`;
let server: ChildProcess;
let browser: Browser;
let page: Page;
const errors: string[] = [];

beforeAll(async () => {
  server = spawn("node", ["dist/server/main.js"], { env: { ...process.env, PORT: String(port), LLM_GATEWAY_URL: "" } });
  for (let i = 0; i < 100 && !(await fetch(`${base}/health`).then((r) => r.ok, () => false)); i++) await new Promise((r) => setTimeout(r, 100));
  browser = await chromium.launch();
  page = await (await browser.newContext({ viewport: { width: 390, height: 800 } })).newPage();
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (m) => m.type() === "error" && errors.push(m.text()));
});
afterAll(async () => {
  await browser?.close();
  server?.kill();
});

const go = async (path: string) => {
  await page.goto(base + path);
  await page.locator("html[data-ready]").waitFor();
};
async function sound() {
  const { violations } = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"]).analyze();
  expect(violations.map((v) => `${v.id}: ${v.nodes[0]?.target}`)).toEqual([]);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(390);
}

describe("storefront in a browser", () => {
  it("renders on the server", async () => {
    const html = await (await fetch(base)).text();
    expect(html).toContain("Find your hair color shade");
    expect(html).toContain("Caramel Brown");
    expect((await fetch(`${base}/nope`)).status).toBe(404);
  });

  it("finds a shade, subscribes, skips a box", async () => {
    await go("/");
    await sound();
    await page.getByRole("button", { name: "Show my shades" }).click();
    await page.getByTestId("matches").getByRole("link").first().click();
    await page.getByRole("button", { name: "Add to bag" }).click();
    await page.getByRole("button", { name: "Place test order" }).click();
    await page.getByRole("alert").waitFor();
    await sound();
    await page.getByLabel("Email").fill("shopper@example.com");
    await page.getByRole("button", { name: "Place test order" }).click();
    await page.getByRole("link", { name: "Manage my subscription" }).click();
    const before = await page.getByTestId("summary").innerText();
    await page.getByRole("button", { name: "Skip next box" }).click();
    await page.getByText(/^Skipped/).waitFor();
    expect(await page.getByTestId("summary").innerText()).not.toBe(before);
    await sound();
  });

  it("sends a past reaction to a colorist with the note attached", async () => {
    await go("/");
    await page.getByLabel("Your question").fill("Box dye gave me a rash last time");
    await page.getByRole("button", { name: "Ask", exact: true }).click();
    await page.getByTestId("source").waitFor();
    expect(await page.getByTestId("answer").innerText()).toContain("patch test");
    await sound();
    await page.getByRole("link", { name: "Book a colorist" }).click();
    await page.getByLabel("Time").selectOption({ index: 1 });
    await page.getByRole("button", { name: "Book visit" }).click();
    await page.getByText("Your colorist will see").waitFor();
    await sound();
  });

  it("shows vitals and guide checks without page errors", async () => {
    await go("/quality");
    await page.getByRole("button", { name: "Run guide checks" }).click();
    await page.getByText("10 of 10 passed").waitFor();
    await sound();
    expect(errors.filter((e) => !e.includes("400"))).toEqual([]);
  });
});
