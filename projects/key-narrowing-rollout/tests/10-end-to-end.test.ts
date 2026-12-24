import { execFile } from "node:child_process";
import { mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { promisify } from "node:util";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { processes, START_MS } from "./processes.ts";
import expected from "./expected.json" with { type: "json" };

describe("the first screen, the attacks, revoking and an export, against the real processes", () => {
  let p: Awaited<ReturnType<typeof processes>>;
  beforeAll(async () => { p = await processes(); }, START_MS);
  afterAll(() => p.stop());

  it("the first screen has its counted sentence from a run", async () => {
    const { body } = await p.api("/api/state");
    expect(body.headline).toEqual({ keys: 12, couldDo: 158, busiest: 13, broken: expected.brokenByRoles });
    expect(body.keys).toHaveLength(12);
    expect(body.keys.find((k: any) => k.name === "legacy-deploy-hook")).toMatchObject({ state: "not used", did: 0 });
    expect(body.stops.map((s: any) => s.key)).toEqual(expected.brokenByRoles);
    expect(body.stops[0]).toMatchObject({ key: "nightly-sync", role: "observer", refused: ["schema.publish", expect.stringMatching(/^shop\/staging\//)], operation: "NightlySync", calls: 90 });
  });

  it("eight attacks: with the old key all work, with the token only what the pipeline needs", async () => {
    const r = await p.api("/api/keys/ci-publish-2022/attacks", {});
    expect(r.status).toBe(200);
    expect(r.body.results.map((x: any) => x.oldKey.worked)).toEqual(Array(8).fill("yes"));
    expect(r.body.results.filter((x: any) => x.narrowed.worked !== "no").map((x: any) => x.name)).toEqual(["Publish an empty schema for payments in production"]);
    expect((await p.db.owner.query("select count(*)::int n from org where practice")).rows[0].n).toBe(0);
  }, 30_000);

  it("what opens a narrowed key again is never one of the dangerous actions", async () => {
    const opened: string[] = [];
    for (const k of ["preview-bot", "router-config"]) for (const x of (await p.api(`/api/keys/${k}/attacks`, {})).body.results) if (x.narrowed.opened) opened.push(x.narrowed.answer);
    expect(new Set(opened)).toEqual(new Set(["FORBIDDEN: schema.read", "FORBIDDEN: schema.check", "FORBIDDEN: schema.publish"]));
  }, 30_000);

  it("a revoked key is refused at both gateways within a moment", async () => {
    const { body } = await p.api("/api/keys/legacy-deploy-hook/revoke", {});
    for (const g of body.gateways) { expect(g.workedBefore).toBeGreaterThan(0); expect(g.ms).toBeLessThan(3000); }
  });

  it("no call watched is not said to be a good sign", async () => {
    await p.api("/api/keys/year-end-report/watch", {});
    const k = await p.key("year-end-report");
    expect(k.watching.calls).toBe(0);
    expect(k.know).not.toMatch(/none would be refused/);
  });

  it("metrics are Prometheus text, and an export goes in and comes out", async () => {
    expect((await p.api("/metrics")).body).toMatch(/narrow_decide_seconds_bucket\{.*gateway="B".*\} \d+/);
    const csv = (await p.api("/api/sample-export.csv")).body;
    const { body } = await p.api("/api/export", { csv });
    expect(body.noReads).toBe(true);
    expect(body.keys.find((k: any) => k.key === "ci-publish-2022").grants).toHaveLength(2);
    const dir = mkdtempSync(join(tmpdir(), "narrow-")), file = join(dir, "audit.csv"), out = join(dir, "grants.json");
    writeFileSync(file, csv);
    // The one file the page offers runs in an empty folder, without this project and without an install, also on Node 20, which has no Map.groupBy.
    const tool = await p.api("/narrow.mjs");
    expect(tool.status).toBe(200);
    writeFileSync(join(dir, "narrow.mjs"), tool.body);
    await promisify(execFile)("node", ["--import", "data:text/javascript,delete Map.groupBy; delete Object.groupBy", "narrow.mjs", "audit.csv", "--out", "grants.json"], { cwd: dir });
    expect(JSON.parse(readFileSync(out, "utf8")).keys["router-config"].grant).toEqual([{ action: "routing.write", kind: "list", resources: ["logistics/prod", "logistics/staging"] }]);
  });
});
