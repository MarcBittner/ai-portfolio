// Random edits, deployed over parked runs and answered to the end: no write twice, no payment nobody approved.
import { after, before, test } from 'node:test';
import assert from 'node:assert/strict';
import { migrate, open } from '../src/db';
import { parse } from '../src/definition';
import { advance, claim } from '../src/engine';
import { rules } from '../src/model';
import { SAMPLES } from '../src/samples';
import { Refused, Store } from '../src/store';

const db = open();
const store = new Store(db);
let seed = 7;
const rnd = (n: number) => { seed = (seed * 1103515245 + 12345) % 2147483648; return Math.floor((seed / 2147483648) * n); };
const workspaces: string[] = [];

before(() => migrate(db));
after(async () => { await db.query('delete from workspaces where ws = any($1)', [workspaces]); await db.pool.end(); });

function mutate(src: string): string {
  const cut = src.indexOf('  - id: ');
  let steps = src.slice(cut).split(/\n(?= {2}- id: )/).map((s) => s.trimEnd() + '\n');
  for (let i = 0; i <= rnd(3); i++) {
    const k = rnd(steps.length);
    switch (rnd(7)) {
      case 0: steps.splice(k, 1); break;
      case 1: { const [s] = steps.splice(k, 1); steps.splice(rnd(steps.length + 1), 0, s); break; }
      case 2: steps = steps.map((s) => s.replace('amount: "{{ order.total }}"', 'amount: "{{ order.goods }}"')); break;
      case 3: steps = steps.map((s) => s.replace(/> (\d+)/, () => `> ${[3, 10, 100, 250, 320][rnd(5)]}`)); break;
      case 4: steps.splice(k, 0, `  - id: extra${rnd(1000)}\n    tool: orders.risk\n    with: { order: "{{ event.order }}" }\n`); break;
      case 5: steps = steps.map((s) => s.replace('amount: 10 ', 'amount: 12 ')); break;
      default: steps = steps.map((s) => s.replace('approval: finance', 'approval: controller'));
    }
  }
  return src.slice(0, cut) + steps.join('\n');
}

test('60 random changes keep the two promises', async (t) => {
  const drafts: string[] = [];
  for (let tries = 0; drafts.length < 60 && tries < 4000; tries++) {
    const src = mutate(SAMPLES[0].source);
    try { parse(src); drafts.push(src); } catch { /* an invalid edit never reaches the plan */ }
  }
  assert.equal(drafts.length, 60);
  const seen = { moves: 0, asks_again: 0, stays: 0 };
  await Promise.all([0, 1, 2, 3].map(async (lane) => {
    for (let i = lane; i < drafts.length; i += 4) {
      const ws = `random-${process.pid}-${i}`;
      workspaces.push(ws);
      await store.ensure(ws);
      let check;
      try { check = await store.check(ws, 'refund-request', drafts[i]); } catch (e) { if (e instanceof Refused && /same as version/.test(e.message)) continue; throw e; }
      for (const p of check.plans) seen[p.verdict] += 1;
      await store.deploy(ws, 'refund-request', drafts[i], check.token, []);
      for (let round = 0; round < 12; round++) {
        for (let r = await claim(db, 'random'); r; r = await claim(db, 'random')) await advance(db, r, { write: async (x) => rules(x, '') });
        const busy = async () => (await db.query("select 1 from runs where ws = $1 and status in ('queued', 'running')", [ws])).rowCount;
        while (await busy()) await new Promise((r) => setTimeout(r, 5));
        const { rows } = await db.query("select id from cards where ws = $1 and status = 'open' and run like 'RF%'", [ws]);
        if (!rows.length) break;
        for (const c of rows) await store.decide(ws, c.id, true, false);
      }
      const { rows } = await db.query(
        `select r.id, r.status, r.error, (select count(*) from ledger l where l.ws = r.ws and l.run = r.id and l.tool = 'payments.refund') as refunds,
                (select max(calls) from ledger l where l.ws = r.ws and l.run = r.id) as calls,
                (select input from ledger l where l.ws = r.ws and l.run = r.id and l.tool = 'payments.refund') as paid,
                (select count(*) from ledger l where l.ws = r.ws and l.run = r.id and l.tool = 'credits.issue') as credits,
                array(select question->'action'->'input' from cards c where c.ws = r.ws and c.run = r.id and c.status = 'approved') as approved
         from runs r where r.ws = $1 and r.id like 'RF%'`, [ws]);
      for (const r of rows) {
        const at = `${r.id} ${r.error}\n${drafts[i]}`;
        assert.equal(r.status, 'done', at);
        assert.equal(r.calls, 1, at);
        assert.ok(r.refunds <= 1 && r.credits <= 1, at);
        if (r.paid) assert.ok(r.approved.some((a: any) => a.order === r.paid.order && a.amount === r.paid.amount), at);
      }
    }
  }));
  t.diagnostic(JSON.stringify(seen));
  assert.ok(Object.values(seen).every((v) => v > 20), JSON.stringify(seen));
});
