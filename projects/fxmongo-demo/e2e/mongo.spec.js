import { test, expect } from "@playwright/test";
import { MongoClient } from "mongodb";

test("mongo round trip and a browser page", async ({ page }) => {
  const c = await MongoClient.connect(process.env.MONGO_URL);
  const col = c.db("app").collection("t");
  await col.insertOne({ v: "hello" });
  const doc = await col.findOne({ v: "hello" });
  await c.close();
  await page.setContent(`<h1>${doc.v}</h1>`);
  await expect(page.locator("h1")).toHaveText("hello");
});
