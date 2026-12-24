import { expect, test } from "bun:test";
import { nightState, resetNight } from "../src/pipeline/night.ts";
import { nightAction } from "../src/server/night-action.ts";
import { FRESH_AFTER_MS, OWNER_GONE_MS, freshStart, sawVisitor } from "../src/server/visitors.ts";
import { perTest } from "./night.ts";

const { setup } = perTest();

test("a visitor cannot restart, reset, kill or cut off the run of another visitor", async () => {
  const { db } = await setup();
  await resetNight(db, { start: false });
  // here for the whole test, however slow the machine is
  sawVisitor("anna", Date.now() + 600_000);
  await nightAction(db, { action: "start", visitor: "anna" });
  const before = (await nightState(db, "anna"))!;
  expect(before.by).toBe("you");
  expect((await nightState(db, "bert"))!.by).toBe("another");
  for (const action of ["start", "reset", "kill", "writer-down"]) {
    await expect(nightAction(db, { action, visitor: "bert" })).rejects.toThrow("Another visitor started this run");
  }
  expect((await nightState(db, "bert"))!.run).toBe(before.run);
  await nightAction(db, { action: "start", visitor: "anna" });
  expect((await nightState(db, "anna"))!.run).not.toBe(before.run);
});

test("the turn ends with the run, or when the visitor has left", async () => {
  const { db } = await setup();
  await resetNight(db, { start: true, by: "anna" });
  sawVisitor("anna", Date.now() - OWNER_GONE_MS - 1);
  await nightAction(db, { action: "start", visitor: "bert" });
  sawVisitor("bert", Date.now() + 600_000);
  await expect(nightAction(db, { action: "start", visitor: "anna" })).rejects.toThrow("Another visitor");
  await db.query("update night set finished_at = clock_timestamp()");
  await nightAction(db, { action: "start", visitor: "anna" });
  expect((await nightState(db, "anna"))!.by).toBe("you");
});

test("who opens the page alone gets a fresh night, who reloads keeps the run", async () => {
  const { db } = await setup();
  await resetNight(db, { start: true, writerDown: true, by: "anna" });
  // later than any real visit of the tests above
  const at = Date.now() + 1_200_000;
  sawVisitor("anna", at);
  expect(await freshStart(db, at + FRESH_AFTER_MS * 2)).toBe(false);
  await db.query("update night set finished_at = clock_timestamp()");
  expect(await freshStart(db, at + 5_000)).toBe(false);
  expect(await freshStart(db, at + FRESH_AFTER_MS + 1)).toBe(true);
  expect((await nightState(db))!).toMatchObject({ started: false, writer: { down: false } });
});
