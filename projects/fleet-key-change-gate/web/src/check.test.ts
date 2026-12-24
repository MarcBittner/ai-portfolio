import { existsSync, readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { expect, it, vi } from "vitest";
import { asOf, checkPlan } from "./check";

const built = existsSync("public/keygate.wasm") && existsSync("public/wasm_exec.js");

// The Go build has to be there: `sh web/wasm.sh`. The project's ci.sh does that first.
it.skipIf(!built)("checks a plan with secrets in the tab and sends nothing but a request for the checker", async () => {
  createRequire(import.meta.url)("../public/wasm_exec.js");
  const asked: unknown[][] = [];
  vi.stubGlobal("fetch", async (...args: unknown[]) => {
    asked.push(args);
    return new Response(readFileSync("public/keygate.wasm"));
  });
  for (const way of ["XMLHttpRequest", "WebSocket", "EventSource"]) {
    vi.stubGlobal(way, function () {
      throw new Error(`the check used ${way}`);
    });
  }
  const plan = readFileSync("../plans/rename-ingest-users.plan.json", "utf8");
  const fleet = readFileSync("../plans/fleet.csv", "utf8");
  expect(plan).toContain("invented-secret-demoharbor07a");
  const report = await checkPlan(plan, fleet, asOf(fleet)!);
  expect(report.verdict).toBe("refuse");
  expect(report.sentence).toContain("41 of 60 sensors at 5 customers");
  expect(asked).toEqual([["/keygate.wasm"]]);
  expect(JSON.stringify(report)).not.toContain("invented-secret");
  await expect(checkPlan("{", fleet, asOf(fleet)!)).rejects.toThrow("plan:");
});
