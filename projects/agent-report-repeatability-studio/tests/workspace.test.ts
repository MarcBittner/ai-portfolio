import type { AddressInfo } from "node:net";
import { describe, expect, it } from "vitest";
import { createApp } from "../src/app.js";
import { check } from "../src/checks.js";
import { aggregate, GOALS, ORDERS } from "../src/data.js";
import { evaluate, repeat } from "../src/evals.js";
import { liveModel, simulatedModel } from "../src/model.js";
import { execute, MAX_REPAIRS, orchestrate } from "../src/orchestrator.js";
import type { Rule, RunEvent } from "../src/types.js";

const goal = GOALS[0];
const table = aggregate(goal);
const rule = (id: Rule["id"]): Rule => ({ id, note: "" });
const failed = (text: string, rules: Rule[] = []) => check(text, table, rules).filter((r) => !r.passed).map((r) => r.id);
const clean = () =>
  [`Q3 revenue came to $${table.total.current}.`, ...table.rows.map((r) => `${r.name} recorded $${r.current}.`)].join(" ");

describe("analyst", () => {
  it("totals match the source rows", () => {
    const q3 = ORDERS.filter((o) => o.quarter === "Q3").reduce((n, o) => n + o.revenue, 0);
    expect(table.total.current).toBe(q3);
    expect(table.rows.reduce((n, r) => n + r.current, 0)).toBe(q3);
  });
});

describe("checks", () => {
  it("pass a draft that only quotes the table", () => expect(failed(clean())).toEqual([]));
  it("catch a wrong figure", () => {
    expect(failed(clean().replace(`$${table.rows[0].current}`, "$999999"))).toEqual(["numbers"]);
  });
  it("catch one row's figure attributed to another", () => {
    const [a, b] = table.rows;
    expect(failed(clean().replace(`${a.name} recorded $${a.current}`, `${a.name} recorded $${b.current}`))).toEqual(["numbers"]);
  });
  it("catch a dropped row and an invented cause", () => {
    const short = clean().replace(new RegExp(` ${table.rows.at(-1)!.name} recorded \\$\\d+\\.`), "");
    expect(failed(`${short} It was driven by weather.`)).toEqual(["coverage", "causes"]);
  });
  it("enforce remembered rules", () => {
    expect(failed(`${clean()} An impressive quarter.`, [rule("no-hype"), rule("show-change")])).toEqual(["no-hype", "show-change"]);
  });
});

describe("orchestration", () => {
  const options = { rules: [] as Rule[], repair: true, model: simulatedModel };

  it("hands the checker's findings back to the writer, within a bound", async () => {
    let repaired = 0;
    for (let seed = 1; seed <= 30; seed++) {
      const events: RunEvent[] = [];
      for await (const e of orchestrate(goal, { ...options, seed })) events.push(e);
      const back = events.filter((e) => e.type === "handoff" && e.from === "checker");
      expect(back.length).toBeLessThanOrEqual(MAX_REPAIRS);
      repaired += back.length;
    }
    expect(repaired).toBeGreaterThan(0);
  });
  it("publishes only when every check passes", async () => {
    for (let seed = 1; seed <= 40; seed++) {
      const run = await execute(goal, { ...options, seed });
      expect(run.status === "published").toBe(run.attempts.at(-1)!.results.every((r) => r.passed));
    }
  });
  it("replays a seed exactly and varies across seeds", async () => {
    expect(await execute(goal, { ...options, seed: 8 })).toEqual(await execute(goal, { ...options, seed: 8 }));
    expect((await repeat(goal, [], 10, 1)).distinctWordings).toBeGreaterThan(3);
  });
  it("falls back to the simulated writer when the live model fails", async () => {
    const broken = liveModel("http://model.invalid", "m", "", async () => new Response("no", { status: 500 }));
    const run = await execute(goal, { ...options, model: broken, seed: 1 });
    expect(run.attempts[0].text).toContain("Q3");
  });
  it("judges a live model's prose with the same checks", async () => {
    const reply = async () => Response.json({ choices: [{ message: { content: "Sales hit $1." } }] });
    const run = await execute(goal, { ...options, model: liveModel("http://m", "m", "k", reply), seed: 1 });
    expect(run.status).toBe("held");
  });
});

describe("eval gate", () => {
  it("shows the repair loop beating a single draft", async () => {
    const report = await evaluate([]);
    expect(report.withRepair.published).toBeGreaterThan(report.oneShot.published);
    expect(report.verdict).toBe("ship");
  });
  it("holds the release when a new rule is not met often enough", async () => {
    const report = await evaluate([rule("show-change")]);
    expect(report.withRepair.failures["show-change"]).toBeGreaterThan(0);
    expect(report.verdict).toBe("hold");
  });
});

describe("api", () => {
  it("keeps remembered rules per visitor and streams a run", async () => {
    const server = createApp().listen(0);
    const base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
    try {
      const add = (body: unknown) =>
        fetch(`${base}/api/rules?session=visitor-one`, {
          method: "POST",
          headers: { "content-type": "application/json" },
          body: JSON.stringify(body),
        });
      expect((await add({ id: "nope" })).status).toBe(400);
      expect(await (await add({ id: "no-hype" })).json()).toHaveLength(1);
      expect(await (await fetch(`${base}/api/rules?session=visitor-two`)).json()).toEqual([]);
      const stream = await (await fetch(`${base}/api/run?goal=${goal.id}&seed=8&session=visitor-one`)).text();
      expect(stream).toContain('"type":"done"');
      expect(stream).toContain("Your rule: No hype words");
      expect((await fetch(`${base}/api/run?goal=x&seed=1`)).status).toBe(400);
    } finally {
      server.close();
    }
  });
});
