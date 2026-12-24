import { expect, test } from "vitest";
import { defaults } from "../src/core/job.ts";
import { type Db, EngineDied, Pg } from "../src/core/load.ts";
import { supervise, without } from "../src/supervise.ts";
import type { Job } from "../src/core/types.ts";
import { openNodeWorker } from "../src/node-worker.ts";
import { hangingSample, state } from "./helpers.ts";

test("a schema that hangs ends in time, keeps what is known, and goes on without the statement", async () => {
  const job: Job = { app: "hanging", files: hangingSample(), options: defaults() };
  const start = Date.now();
  const stopped = await supervise(openNodeWorker, job, undefined, 4000);
  expect(Date.now() - start).toBeLessThan(15_000);
  expect(stopped.stopped).toMatchObject({ key: "fill:vouchers", stage: "Create two salons" });
  expect(stopped.stopped?.sql).toContain("insert into vouchers");
  expect(stopped.owner?.table).toBe("salons");
  expect(state(stopped, "customers", "member.read")).toBe("unchecked");

  const last = await supervise(openNodeWorker, without(job, stopped.stopped)!, undefined, 4000);
  expect(last.stopped).toBeNull();
  expect(state(last, "customers", "member.read")).toBe("reached");
  expect(state(last, "vouchers", "member.read")).toBe("unchecked");
  expect(last.objects.find((o) => o.name === "vouchers")?.unfilled?.reason).toContain("did not finish within 4 seconds");
});

test("a Postgres that died is never read as an empty answer", async () => {
  const dead: Db = { query: async () => ({ rows: [], affectedRows: 0 }), exec: async () => [], describeQuery: async () => ({ queryParams: [] }) };
  await expect(new Pg(dead).rows("select * from customers")).rejects.toThrow(EngineDied);
});
