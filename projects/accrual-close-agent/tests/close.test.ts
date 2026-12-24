import assert from "node:assert/strict";
import { test } from "node:test";
import type { AddressInfo } from "node:net";
import { createApp } from "../src/app";
import { TEAMS } from "../src/data";
import { runClose, type Books } from "../src/engine";
import { commentary, propose, type Model } from "../src/language";
import type { View } from "../src/types";

const none: Model = async () => null;
const books = (team: "harbor" | "cedar"): Books => ({ period: "2026-11", policy: structuredClone(TEAMS[team].policy), rules: [], answers: {} });
const task = (r: ReturnType<typeof runClose>, id: string) => r.tasks.find((t) => t.id === id)!;

test("posts what a contract proves and asks about the rest", () => {
  const r = runClose(TEAMS.harbor, books("harbor"));
  assert.equal(task(r, "accrual:2026-11:quill").status, "posted");
  assert.equal(task(r, "accrual:2026-11:nimbus").status, "waiting");
  assert.equal(task(r, "accrual:2026-11:brightline").status, "waiting");
  assert.equal(task(r, "prepaid:2026-11:sentry").status, "waiting");
});

test("holds an accrual while a look-alike payee is unconfirmed", () => {
  const r = runClose(TEAMS.harbor, books("harbor"));
  const helix = task(r, "accrual:2026-11:helix");
  assert.equal(helix.status, "waiting");
  assert.equal(helix.options, undefined);
});

test("counts one invoice seen in two ledgers once, and asks when the numbers differ", () => {
  assert.equal(task(runClose(TEAMS.harbor, books("harbor")), "dup:h11-b1").status, "clear");
  assert.equal(task(runClose(TEAMS.cedar, books("cedar")), "dup:c11-b2").status, "waiting");
});

test("every entry balances", () => {
  for (const team of ["harbor", "cedar"] as const)
    for (const e of runClose(TEAMS[team], books(team)).entries)
      assert.equal(e.lines.reduce((n, l) => n + l.debitCents, 0), e.lines.reduce((n, l) => n + l.creditCents, 0));
});

test("an always-ask vendor is never posted by the agent", () => {
  const b = books("harbor");
  b.policy.alwaysAsk = ["quill"];
  assert.equal(task(runClose(TEAMS.harbor, b), "accrual:2026-11:quill").status, "waiting");
});

test("answers teach rules that carry into December, with reversals and a true-up", async () => {
  const server = createApp(none).listen(0);
  const base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  let cookie = "";
  const call = async (path: string, body?: object) => {
    const res = await fetch(base + path, { method: body ? "POST" : "GET", headers: { "content-type": "application/json", cookie }, body: body && JSON.stringify(body) });
    cookie = res.headers.get("set-cookie")?.split(";")[0] ?? cookie;
    return { status: res.status, view: (await res.json()) as View };
  };
  try {
    let view = (await call("/api/run", {})).view;
    assert.equal((await call("/api/next-month", {})).status, 409);
    for (const pick of ["alias", "three", "skip", "prepaid"]) {
      const open = view.tasks.find((t) => t.options?.some((o) => o.id === pick))!;
      view = (await call("/api/answer", { taskId: open.id, optionId: pick, remember: true })).view;
    }
    assert.equal(view.tasks.filter((t) => t.status === "waiting").length, 0);
    await call("/api/next-month", {});
    view = (await call("/api/run", {})).view;
    assert.equal(view.tasks.filter((t) => t.status === "waiting").length, 0);
    assert.ok(view.entries.some((e) => e.kind === "reversal"));
    assert.deepEqual(view.trueUps.find((t) => t.vendor === "Nimbus Cloud"), { vendor: "Nimbus Cloud", accruedCents: 2280000, billedCents: 2318000 });
    const file = await fetch(base + "/api/journal-export", { headers: { cookie } });
    assert.equal(file.headers.get("cache-control"), "private, no-store");
    assert.match(await file.text(), /Accrued liabilities/);
  } finally {
    server.close();
  }
});

test("an instruction changes only what the sentence says, even if the model adds more", async () => {
  const eager: Model = async () => ({ text: '{"limit_dollars":500,"tolerance_percent":40,"always_ask_vendor":"Quill Docs"}', label: "test" });
  const p = await propose(TEAMS.harbor, "Ask me about anything over $500", eager, "v");
  assert.deepEqual(p.changes, { limitCents: 50000 });
  const q = await propose(TEAMS.harbor, "Always check Nimbus with me", none, "v");
  assert.deepEqual(q.changes, { alwaysAsk: ["nimbus"] });
});

test("the CFO note states the totals the books hold", () => {
  const note = commentary("2026-11", [{ account: "6100", actualCents: 100000, budgetCents: 90000 }]);
  assert.equal(note, "November: expenses of $1,000 against a budget of $900, $100 over. Cloud hosting is $100 over.");
});
