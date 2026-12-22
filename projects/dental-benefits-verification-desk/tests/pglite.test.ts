import { expect, it } from "vitest";
import { runVerification } from "../src/agent.js";
import { openDb } from "../src/db.js";
import { list, resolve, start } from "../src/service.js";

// The hosted demo runs without DATABASE_URL, so the embedded engine gets the same path as the server.
it("verifies, escalates and resolves on the embedded PostgreSQL", async () => {
  const db = await openDb("");
  const idle = { kind: "t", publish: async () => {}, drain: async () => {} };
  for (const s of ["clean", "bad-math"]) await runVerification(db, await start(db, idle, s), { baseUrl: "" });
  await resolve(db, 2, { note: "Called payer", values: { annualRemaining: 750 } });
  const state = await list(db);
  expect(state.verifications.map((v) => v.status)).toEqual(["resolved", "verified"]);
  expect(state.verifications[0]!.events.length).toBeGreaterThan(3);
  expect(state.pms.map((p) => p.breakdown.annualRemaining).sort()).toEqual([1180, 750].sort());
  await db.close();
});
