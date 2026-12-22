import pg from "pg";
import { afterAll, beforeAll, beforeEach, describe, expect, it } from "vitest";
import { build } from "../src/server/app.js";
import { migrate } from "../src/server/db.js";
import { seed } from "../src/server/seed.js";

const url = process.env.DATABASE_URL;
const [researcher, reviewer, tidewater, lantern] = [1, 2, 3, 4];

describe.skipIf(!url)("api", () => {
  const pool = new pg.Pool({ connectionString: url });
  const app = build(pool, null);
  const get = (user: number, path: string) => app.inject({ url: path, headers: { "x-user-id": String(user) } });
  const post = (user: number, path: string, payload: object = {}) =>
    app.inject({ method: "POST", url: path, headers: { "x-user-id": String(user) }, payload });

  beforeAll(async () => { await migrate(pool); });
  beforeEach(async () => { await seed(pool); });
  afterAll(async () => { await app.close(); await pool.end(); });

  it("applies each migration once", async () => {
    expect(await migrate(pool)).toEqual([]);
  });

  it("shows a client only its own published findings, without internal notes", async () => {
    const list = (await get(tidewater, "/api/engagements/1/findings")).json() as { status: string }[];
    expect(list.map((f) => f.status).sort()).toEqual(["published", "resolved"]);
    expect((await get(tidewater, "/api/findings/1")).json()).not.toHaveProperty("internal_notes");
    expect((await get(tidewater, "/api/findings/3")).statusCode).toBe(404);
    expect((await get(lantern, "/api/findings/1")).statusCode).toBe(404);
    expect((await get(lantern, "/api/engagements/1/findings")).statusCode).toBe(404);
    expect((await post(lantern, "/api/findings/1/actions", { action: "submit_fix", fix_commit: "abcdef1" })).statusCode).toBe(404);
    expect((await post(tidewater, "/api/engagements/1/assist", { notes: "x".repeat(30) })).statusCode).toBe(403);
  });

  it("takes notes through review, publication, fix and retest", async () => {
    const notes = `Vault.sol withdraw() makes an external call before updating the balance. key ${"0x" + "1f".repeat(32)}`;
    const made = (await post(researcher, "/api/engagements/1/assist", { notes })).json();
    expect(made.notes).not.toContain("1f1f1f1f");
    expect(made.similar.length).toBeGreaterThan(0);
    const saved = await post(researcher, "/api/engagements/1/findings", made.draft);
    expect(saved.statusCode).toBe(201);
    const path = `/api/findings/${saved.json().id}/actions`;
    expect((await post(researcher, path, { action: "submit" })).json().status).toBe("in_review");
    expect((await post(researcher, path, { action: "publish" })).statusCode).toBe(403);
    expect((await post(reviewer, path, { action: "publish" })).json().status).toBe("published");
    expect((await post(tidewater, path, { action: "submit_fix" })).statusCode).toBe(400);
    expect((await post(tidewater, path, { action: "submit_fix", fix_commit: "9f3c2a1" })).json().status).toBe("fix_submitted");
    expect((await post(researcher, path, { action: "retest_pass" })).json().status).toBe("resolved");
  });

  it("rejects bad input without leaking details", async () => {
    expect((await post(researcher, "/api/engagements/1/findings", { title: "x" })).statusCode).toBe(400);
    expect((await get(researcher, "/api/findings/abc")).statusCode).toBe(400);
    expect((await app.inject({ url: "/api/engagements" })).statusCode).toBe(401);
  });
});
