import { afterAll, beforeAll, expect, test } from "vitest";
import { GET as audit } from "@/app/api/cases/[id]/audit/route";
import { GET as read, POST as act } from "@/app/api/cases/[id]/route";
import { POST as add } from "@/app/api/cases/route";
import { GET as desk, POST as change } from "@/app/api/desk/route";
import { pool } from "@/lib/db";
import { LEASE_SECONDS } from "@/lib/engine";

let cookie = "";
const req = (b?: unknown, raw?: string) =>
  new Request("http://localhost/x", { method: b === undefined && !raw ? "GET" : "POST", headers: { cookie }, body: raw ?? (b === undefined ? undefined : JSON.stringify(b)) });
const on = (id: string) => ({ params: Promise.resolve({ id }) });
const send = async (id: string, b: unknown) => { const r = await act(req(b), on(id)); return { status: r.status, j: await r.json() }; };

beforeAll(async () => {
  const r = await desk(req());
  cookie = r.headers.get("set-cookie")!.split(";")[0];
  const j = await r.json();
  expect(j.cases.map((c: { id: string; status: string }) => `${c.id} ${c.status}`)).toEqual(
    ["L-2017 settled", "L-2023 settled", "L-2030 settled", "L-2041 open", "L-2052 open"]);
});
afterAll(() => pool().end());

test("the whole path: changed case, shipped order, lost answer, one payment", async () => {
  const first = await (await read(req(), on("L-2041"))).json();
  const yes = { action: "approve", version: first.case.version, cover: "after_notice", note: "The notice came three weeks late." };
  expect((await send("L-2041", { action: "spend" })).status).toBe(200);
  const old = await send("L-2041", yes);
  expect(old.status).toBe(409);
  expect(old.j.error).toContain("Spent $25.00");

  const now = await (await read(req(), on("L-2041"))).json();
  const paused = await send("L-2041", { ...yes, version: now.case.version });
  expect([paused.j.ended, paused.j.case.status]).toEqual(["paused", "paused"]);
  const cut = await send("L-2041", { ...yes, version: paused.j.case.version, cut: true });
  expect([cut.j.ended, cut.j.case.status]).toEqual(["cut", "running"]);
  expect((await send("L-2041", { action: "resume" })).status).toBe(409);
  await new Promise((r) => setTimeout(r, LEASE_SECONDS * 1000 + 100));
  const done = await send("L-2041", { action: "resume" });
  expect(done.j.case.status).toBe("settled");
  expect(done.j.checks.every((c: { ok: boolean }) => c.ok)).toBe(true);
  expect(done.j.bank.filter((b: { repeated: boolean }) => b.repeated)).toHaveLength(1);

  const file = await audit(req(), on("L-2041"));
  expect(file.headers.get("cache-control")).toBe("private, no-store");
  expect(await file.text()).toContain("asked again, not paid again");
});

test("input that makes no sense gets a sentence, not a crash", async () => {
  const code = async (r: Response) => { const j = await r.json(); expect(j.error).toMatch(/\.$/); return r.status; };
  expect(await code(await act(req(undefined, "{"), on("L-2052")))).toBe(422);
  expect(await code(await act(req(undefined, "[]"), on("L-2052")))).toBe(422);
  expect(await code(await act(req({ action: "approve", version: 1, cover: "nobody" }), on("L-2052")))).toBe(422);
  expect(await code(await act(req({ action: "approve", version: "1" }), on("L-2052")))).toBe(422);
  expect(await code(await act(req({ action: "approve", version: 1, cover: "program", note: "a\u0000b".repeat(9) }), on("L-2052")))).toBe(422);
  expect(await code(await act(req({ action: "spend" }), on("L-0001")))).toBe(404);
  expect(await code(await read(req(), on("../etc")))).toBe(404);
  expect(await code(await change(req({ action: "limit", dollars: "-1" })))).toBe(422);
  expect(await code(await add(req({ rule: "by_day", activity: "x".repeat(30_000) })))).toBe(422);
});

test("a higher limit settles the case that fits, and a visitor never sees another visitor's", async () => {
  const mine = cookie;
  cookie = "";
  const r = await desk(req());
  cookie = r.headers.get("set-cookie")!.split(";")[0];
  const j = await (await change(req({ action: "limit", dollars: "9999" }))).json();
  expect(j.settled).toBe(1);
  // L-2052 bought something after the notice. That stays with a person, whatever the limit.
  expect(j.cases.filter((c: { status: string }) => c.status === "open").map((c: { id: string }) => c.id)).toEqual(["L-2052"]);
  cookie = mine;
  expect((await (await desk(req())).json()).limit).toBe(5000);
});

test("after a restart a change is refused and the next visit starts from the sample", async () => {
  cookie = "settle_ws=00000000-0000-4000-8000-000000000000";
  expect((await send("L-2041", { action: "spend" })).status).toBe(404);
  const r = await desk(req());
  expect(r.headers.get("set-cookie")).toContain("HttpOnly");
  expect((await r.json()).cases).toHaveLength(5);
});

test("a case typed in before a restart is not lost", async () => {
  cookie = "settle_ws=00000000-0000-4000-8000-000000000000";
  const r = await add(req({ rule: "by_day", term_start: "2026-09-01", term_end: "2026-12-31", released: "500", left_on: "2026-10-01", notice_on: "2026-10-02", activity: "" }));
  expect(r.status).toBe(201);
  cookie = r.headers.get("set-cookie")!.split(";")[0];
  expect((await (await read(req(), on((await r.json()).case.id))).json()).case.status).toBe("settled");
});
