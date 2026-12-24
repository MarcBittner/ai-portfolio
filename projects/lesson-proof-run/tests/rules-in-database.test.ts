import { afterAll, beforeAll, describe, expect, test } from "bun:test";
import type { Db } from "../src/pipeline/db.ts";
import { familyOf, resetNight } from "../src/pipeline/night.ts";
import { readAsFamily, tryToPublish } from "../src/pipeline/refusals.ts";
import { hashOf } from "../src/pipeline/steps.ts";
import { freshDb } from "./db.ts";

let db: Db;
let drop: () => Promise<void>;
beforeAll(async () => { ({ db, drop } = await freshDb()); await resetNight(db, { start: false }); });
afterAll(() => drop());

const prove = (text: string, verdict: string) => db.query("insert into proof (text_hash, verdict, engine, lines, wrong, not_checked, report) values ($1, $2, 't', 3, $3, 0, '{}')", [hashOf(text), verdict, verdict === "failed" ? 1 : 0]);
const publish = (id: string, body: string) => db.query("update lesson set body = $2, status = 'published' where id = $1", [id, body]).then(() => "published", (e) => e.message as string);

describe("the database refuses to publish", () => {
  test("without a proof", async () => { expect(await publish("child-01", "text a")).toContain("no proof exists for this text"); });
  test("with a failed proof", async () => { await prove("text b", "failed"); expect(await publish("child-01", "text b")).toContain("its proof says failed"); });
  test("with a proof that needs a person", async () => { await prove("text p", "needs_person"); expect(await publish("child-01", "text p")).toContain("its proof says needs_person"); });
  test("with a proof of an older text", async () => {
    await prove("text c", "passed");
    expect(await publish("child-01", "text c, changed by one word")).toContain("no proof exists for this text");
    expect(await publish("child-01", "text c")).toBe("published");
  });
  test("a later change of a published text, or a hash given by the application", async () => {
    expect(await db.query("update lesson set body = 'another text' where id = 'child-01'").catch((e) => e.message)).toContain("no proof exists");
    expect(await db.query("update lesson set body = 'x', text_hash = $1, status = 'published' where id = 'child-02'", [hashOf("text c")]).catch((e) => e.message)).toContain("no proof exists");
    expect(await db.query("insert into lesson (id, child_id, due_at, status, body) values ('new', 1, now(), 'published', 'y')").catch((e) => e.message)).toContain("no proof exists");
  });
  test("a newer failed proof takes an older pass back", async () => {
    await prove("text d", "passed");
    await prove("text d", "failed");
    expect(await publish("child-02", "text d")).toContain("its proof says failed");
  });
  test("a proof cannot be edited, deleted, or passed with wrong lines", async () => {
    for (const q of ["update proof set verdict = 'passed'", "delete from proof"]) expect(await db.query(q).catch((e) => e.message)).toContain("written once");
    expect(await db.query("insert into proof (text_hash, verdict, engine, lines, wrong, not_checked, report) values ('h', 'passed', 't', 3, 1, 0, '{}')").catch((e) => e.message)).toContain("check constraint");
  });
  test("the page's three attempts are real and leave nothing behind", async () => {
    const before = (await db.query("select count(*) from proof")).rows[0].count;
    const r = await tryToPublish(db);
    expect(r.map((x) => x.refused)).toEqual([true, true, true]);
    expect(r[0]!.message).toContain("no proof exists");
    expect(r[1]!.message).toContain("its proof says failed");
    expect(r[2]!.message).toContain("no proof exists");
    expect((await db.query("select count(*) from proof")).rows[0].count).toBe(before);
  });
});

describe("row level security", () => {
  test("a family reads the published lesson of its own child and nothing else", async () => {
    await prove("lesson of 5", "passed");
    await prove("lesson of 6", "passed");
    expect([await publish("child-05", "lesson of 5"), await publish("child-06", "lesson of 6")]).toEqual(["published", "published"]);
    expect((await readAsFamily(db, familyOf(5))).map((l) => l.child_id)).toEqual([5]);
    expect((await readAsFamily(db, familyOf(6))).map((l) => l.child_id)).toEqual([6]);
    expect(await readAsFamily(db, familyOf(7))).toEqual([]); // not published yet
    expect(await readAsFamily(db, "11111111-1111-4111-8111-111111111111")).toEqual([]);
  });
  test("a family cannot read proofs, children or the run, and cannot write", async () => {
    const as = async (sql: string) => {
      const t = await db.connect();
      try {
        await t.query("begin");
        await t.query("set local role authenticated");
        await t.query(sql);
        return "allowed";
      } catch (e) { return (e as Error).message; } finally { await t.query("rollback"); t.release(); }
    };
    for (const q of ["select * from proof", "select * from child", "select * from step", "select * from version", "select note from lesson", "update lesson set status = 'waiting'", "delete from family_member"]) expect(await as(q)).toContain("permission denied");
  });
});
