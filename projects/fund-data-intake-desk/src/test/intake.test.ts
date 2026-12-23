import assert from "node:assert/strict";
import { after, beforeEach, test } from "node:test";
import { query } from "../api.js";
import { pool, reset, scoped } from "../db.js";
import { acceptColumns, addRatesAndReplay, deliver } from "../intake.js";
import { rpc } from "../mcp.js";
import { FILES } from "../seed.js";

const send = (k: string) => deliver("alder", FILES[k].name, FILES[k].body);
const count = async () => (await pool.query("SELECT count(*)::int AS n FROM cashflows")).rows[0].n;
const call = async (client: string, name: string, args = {}) => {
  const r = (await rpc(client, { id: 1, method: "tools/call", params: { name, arguments: args } })) as any;
  return { text: r.result.content[0].text as string, isError: r.result.isError as boolean };
};

beforeEach(reset);
after(() => pool.end());

test("sending the same file twice adds nothing", async () => {
  assert.equal((await send("monthly")).added, 5);
  const n = await count();
  const again = await send("monthly");
  assert.deepEqual([again.added, again.revised, again.unchanged], [0, 0, 5]);
  assert.equal(await count(), n);
});

test("a renamed column holds the whole file until accepted", async () => {
  const n = await count();
  const held = await send("renamed");
  assert.equal(held.status, "held");
  assert.match(held.note, /Missing: amount\. New: net_amount/);
  assert.equal(await count(), n);
  const done = await acceptColumns("alder", held.id);
  assert.deepEqual([done.status, done.contract, done.added], ["loaded", 2, 2]);
  await assert.rejects(acceptColumns("alder", held.id), /not waiting/);
});

test("bad rows are quarantined with a reason, corrections are revisions, replay recovers", async () => {
  await send("monthly");
  const r = await send("messy");
  assert.deepEqual([r.added, r.revised, r.quarantined], [1, 1, 3]);
  assert.deepEqual(await addRatesAndReplay("alder"), { loaded: 1, stillHeld: 2 });
});

test("old column names still load after a new one is accepted, and a resend cannot undo a correction", async () => {
  const held = await send("renamed");
  await acceptColumns("alder", held.id);
  assert.equal((await send("monthly")).added, 5);
  assert.equal((await send("messy")).revised, 1);
  assert.equal((await send("monthly")).revised, 0);
  const t = await pool.query("SELECT amount::float8 AS a FROM cashflows WHERE txn_id = 'T-104'");
  assert.equal(t.rows[0].a, 1250000);
});

test("row-level security keeps each client to its own funds", async () => {
  const a = (await query("alder", "{ funds { id } }")).data as any;
  const c = (await query("cedar", "{ funds { id } }")).data as any;
  assert.deepEqual(a.funds.map((f: any) => f.id), ["GF2", "INF1"]);
  assert.deepEqual(c.funds.map((f: any) => f.id), ["RE3"]);
  assert.equal(JSON.parse((await call("cedar", "fund_cashflows", { fund_id: "GF2" })).text).length, 0);
  await assert.rejects(
    scoped({ client: "cedar", role: "intake" }, (db) => db.query("INSERT INTO cashflows VALUES ('alder','X','GF2','LP-01','2026-10-01','call','USD',1,1,1,0)")),
    /row-level security/,
  );
});

test("an agent sees references, never names", async () => {
  const flows = await call("alder", "fund_cashflows", { fund_id: "GF2" });
  assert.match(flows.text, /LP-01/);
  assert.doesNotMatch(flows.text, /Northfield/);
  const names = await call("alder", "investor_names");
  assert.equal(names.isError, true);
  assert.match(names.text, /permission denied/);
  const log = await pool.query("SELECT action FROM audit_log ORDER BY id");
  assert.ok(log.rows.some((x) => x.action === "tool investor_names: refused"));
});

test("deprecated fields are counted per client", async () => {
  await query("alder", "{ funds { cashflows { usd } } }");
  const u = await pool.query("SELECT calls FROM field_usage WHERE field = 'Cashflow.usd' AND deprecated AND client_id = 'alder'");
  assert.equal(u.rows[0].calls, 1);
});
