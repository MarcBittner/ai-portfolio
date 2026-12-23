import type { AddressInfo } from "node:net";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { createApp } from "../src/server/app.js";
import type { Submission } from "../src/shared/types.js";

const server = createApp("src/web");
let base = "";
beforeAll(async () => {
  await new Promise<void>((done) => server.listen(0, done));
  base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
});
afterAll(() => server.close());

const post = (path: string, body: unknown) => fetch(base + path, { method: "POST", body: JSON.stringify(body) });
const review: Submission = {
  taskId: "pilot-deck",
  decisions: { "check-1": "confirmed", "check-2": "dismissed" },
  dismissReasons: { "check-2": "Short bullets still fit." },
  notes: [{ where: "slide 3", criterion: "quality", severity: "major", comment: "Drops the review step.", fix: "Keep human review." }],
  scores: { accuracy: 2, quality: 2, usability: 4 },
  reasons: { accuracy: "Wrong minutes saved.", quality: "Unsafe advice.", usability: "One busy slide." },
  verdict: "needs edits",
};

describe("api", () => {
  it("refuses an unfinished or inconsistent review", async () => {
    const res = await post("/api/records", { ...review, decisions: {}, verdict: "use as is" });
    expect(res.status).toBe(422);
    const { errors } = (await res.json()) as { errors: string[] };
    expect(errors.join(" ")).toMatch(/every automatic check/);
    expect(errors.join(" ")).toMatch(/use as is/);
    const high = await post("/api/records", { ...review, scores: { accuracy: 5, quality: 2, usability: 4 } });
    expect(high.status).toBe(422);
  });
  it("saves a review and exports it as JSONL", async () => {
    expect((await post("/api/records", review)).status).toBe(201);
    const lines = (await (await fetch(`${base}/api/records.jsonl`)).text()).trim().split("\n");
    const record = JSON.parse(lines[0]!);
    expect(record.issues.map((i: { found_by: string }) => i.found_by)).toEqual(["check", "reviewer"]);
    expect(record.dismissed_checks).toHaveLength(1);
    await post("/api/reset", {});
    expect(await (await fetch(`${base}/api/records`)).json()).toEqual([]);
  });
  it("tests a suggested formula against the source", async () => {
    const good = await post("/api/try-fix", { taskId: "sales-sheet", cell: "B6", formula: "=SUM(B2:B5)" });
    expect(await good.json()).toMatchObject({ value: 570, matches: true });
    const bad = await post("/api/try-fix", { taskId: "sales-sheet", cell: "B6", formula: "=B6" });
    expect(bad.status).toBe(400);
  });
  it("does not serve files outside the web folder", async () => {
    expect((await fetch(`${base}/..%2f..%2fpackage.json`)).status).toBe(404);
    expect((await fetch(`${base}/health`)).status).toBe(200);
  });
});
