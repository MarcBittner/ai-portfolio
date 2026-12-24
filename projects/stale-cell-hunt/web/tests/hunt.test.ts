import initSqlJs from "sql.js";
import { beforeAll, describe, expect, it } from "vitest";
import type { SqlJsStatic } from "sql.js";
import { dangling, dice, hunt, play, price, randomCase, same, size } from "../src/hunt";
import { Oracle } from "../src/oracle";
import { compileRule } from "../src/rule";
import { SAMPLES, runOwnTests } from "../src/samples";
import { parseSchema } from "../src/schema";
import { Sheet } from "../src/sheet";
import type { Case, Rule } from "../src/types";

let sql: SqlJsStatic;
beforeAll(async () => {
  sql = await initSqlJs();
});

const [orders, stock] = SAMPLES as [(typeof SAMPLES)[0], (typeof SAMPLES)[0]];
const rule = (s: typeof orders, i: number) => compileRule(s.versions[i]!.code);
const run = (s: typeof orders, r: Rule, sheets = 300, seed = 1, kept: Case[] = []) => hunt(sql, { schema: s.schema, rule: r, seed, sheets, kept });

describe("a rule that names the right cells, worked out by hand", () => {
  const start = () => new Sheet(parseSchema(orders.schema), orders.rows);
  it("fills the sheet", () => {
    const s = start();
    expect([1, 2, 3].map((r) => s.value("Orders", r, "amount"))).toEqual([20, 50, 18]);
    expect([1, 2].map((r) => s.value("Customers", r, "spent"))).toEqual([70, 18]);
    expect([1, 2].map((r) => s.value("Customers", r, "tax"))).toEqual([14, 1.8]);
  });
  it("moves an order: its amount, two totals and two taxes, and nothing else", () => {
    const s = start();
    const r = s.apply([{ do: "set", table: "Orders", row: 1, column: "customer", value: 2 }], rule(orders, 3));
    expect([...r.changed].sort()).toEqual(["Customers.spent.1", "Customers.spent.2", "Customers.tax.1", "Customers.tax.2", "Orders.amount.1"]);
    expect(r.recalculated).toBe(5);
    expect(s.value("Customers", 1, "spent")).toBe(50);
    expect(s.value("Customers", 2, "spent")).toBe(36);
  });
  it("deletes an order: one total and one tax", () => {
    const s = start();
    const r = s.apply([{ do: "remove", table: "Orders", row: 2 }], rule(orders, 3));
    expect(r.recalculated).toBe(2);
    expect(s.value("Customers", 1, "spent")).toBe(20);
  });
  it("leaves the old customer's total stale with the first patch", () => {
    const s = start();
    s.apply([{ do: "set", table: "Orders", row: 1, column: "customer", value: 2 }], rule(orders, 0));
    expect(s.value("Customers", 1, "spent")).toBe(70);
  });
});

describe("the hunt", () => {
  it("lets every version pass the tests that came with it", () => {
    for (const s of SAMPLES) for (const v of s.versions) expect(runOwnTests(s, compileRule(v.code)).filter((t) => !t.passed)).toEqual([]);
  });

  it("cuts the first patch down to one moved order", () => {
    const r = run(orders, rule(orders, 0));
    if (r.result !== "found") throw new Error("nothing found");
    const { finding } = r;
    expect(finding.case.edits).toHaveLength(1);
    expect(finding.case.edits[0]).toHaveLength(1);
    const step = finding.case.edits[0]![0]!;
    expect(step).toMatchObject({ do: "set", table: "Orders", column: "customer" });
    const customers = Object.keys(finding.case.rows.Customers!).map(Number);
    if (step.do === "set" && step.value !== null) expect(customers).toContain(step.value);
    expect(size(finding.case).rows).toBeLessThanOrEqual(3);
    expect(finding.failure).toMatchObject({ kind: "stale", right: 0, cell: { table: "Customers", column: "spent" } });
  });

  it("cuts the second one down to one deleted order", () => {
    const r = run(orders, rule(orders, 1));
    if (r.result !== "found") throw new Error("nothing found");
    expect(r.finding.case.edits).toEqual([[{ do: "remove", table: "Orders", row: expect.any(Number) }]]);
    expect(size(r.finding.case).rows).toBe(2);
  });

  it("finds no stale cell in the third, but one delete recalculates every total", () => {
    const r = run(orders, rule(orders, 2));
    if (r.result !== "clean") throw new Error("found something");
    expect(r.price.worst?.edit).toBe("Delete a row of Orders");
    expect(r.price.worst!.recalculated).toBe(1001);
    expect(r.price.worst!.needed).toBe(2);
  });

  it.each([1, 2, 3])("finds nothing wrong with the last versions (seed %i)", (seed) => {
    for (const s of [orders, stock]) {
      const r = run(s, rule(s, s.versions.length - 1), 600, seed);
      expect(r.result).toBe("clean");
      if (r.result === "clean") expect(r.price.worst).toBeNull();
    }
  });

  it("finds the two columns with the same name", () => {
    const r = run(stock, rule(stock, 0));
    if (r.result !== "found") throw new Error("nothing found");
    expect(r.finding.failure.cell).toMatchObject({ table: "Items", column: "value" });
    expect(r.finding.case.edits).toHaveLength(1);
  });

  it.each([1, 2, 3, 4, 5, 6, 7, 8])("finds each fault from any start (seed %i)", (seed) => {
    expect(run(orders, rule(orders, 0), 300, seed).result).toBe("found");
    expect(run(orders, rule(orders, 1), 300, seed).result).toBe("found");
    expect(run(stock, rule(stock, 0), 300, seed).result).toBe("found");
  });

  it("gives a case from which no row can go", () => {
    for (const [sample, version] of [[orders, 0], [orders, 1], [stock, 0]] as const) {
      const r = rule(sample, version);
      const found = run(sample, r);
      if (found.result !== "found") throw new Error("nothing found");
      const schema = parseSchema(sample.schema);
      const oracle = new Oracle(sql, schema);
      const c = found.finding.case;
      expect(play(schema, oracle, r, c)?.kind).toBe("stale");
      for (const [table, rows] of Object.entries(c.rows)) {
        for (const id of Object.keys(rows)) {
          const { [Number(id)]: _, ...rest } = rows;
          const smaller = { ...c, rows: { ...c.rows, [table]: rest } };
          expect(dangling(schema, smaller) || play(schema, oracle, r, smaller) === null).toBe(true);
        }
      }
    }
  });

  it("plays kept cases first", () => {
    const first = run(orders, rule(orders, 0));
    if (first.result !== "found") throw new Error("nothing found");
    const again = run(orders, rule(orders, 0), 300, 99, [first.finding.case]);
    expect(again.result === "found" && again.finding.sheet).toBe(0);
    const fixed = run(orders, rule(orders, 3), 20, 1, [first.finding.case]);
    expect(fixed.keptPassed).toBe(1);
  });

  it("gives the same answer for the same seed", () => {
    expect(JSON.stringify(run(orders, rule(orders, 0), 300, 5))).toBe(JSON.stringify(run(orders, rule(orders, 0), 300, 5)));
  });

  it("reports a rule that throws or answers nonsense, with a small case", () => {
    const throws = run(orders, compileRule("export function affected(c) { if (c.kind === 'row removed') throw new Error('no row'); return []; }"), 300);
    expect(throws.result).toBe("found");
    const nothing = run(orders, compileRule("export function affected() {}"));
    if (nothing.result !== "found") throw new Error("nothing found");
    expect(nothing.finding.failure).toMatchObject({ kind: "stopped", message: "The rule did not answer with a list of cells." });
    expect(nothing.finding.case.edits).toHaveLength(1);
    const wrong = run(orders, compileRule("export const affected = () => [{ table: 'Orders', column: 'qty', row: 1 }]"));
    expect(wrong.result === "found" && wrong.finding.failure.message).toContain("not a formula cell");
    const empty = run(orders, compileRule("export const affected = () => [null]"));
    expect(empty.result === "found" && empty.finding.failure.message).toContain("not a formula cell");
  });

  it("answers a cell that cannot be copied or printed in plain words", () => {
    const extras = run(orders, compileRule("export const affected = () => [{ table: 'Orders', column: 'amount', row: 1, f() {} }]"));
    expect(() => structuredClone(extras)).not.toThrow();
    const loop = run(orders, compileRule("export function affected() { const a = {}; a.a = a; return [a]; }"));
    expect(loop.result === "found" && loop.finding.failure.message).toBe("The rule answered a value that cannot be printed, which is not a formula cell.");
  });

  it("does not blame a cell when the rule changes its mind", () => {
    let refused = 0;
    for (let calls = 0; calls < 24; calls++) {
      // Right on every call but a short run of them, so the same case can fail once and pass the next time.
      const moody = compileRule(`let n = 0;
        export function affected(change, doc) {
          n++;
          if (n >= ${calls} && n < ${calls + 6}) return [];
          return ["Customers.spent", "Customers.tax", "Orders.amount"].flatMap((c) => {
            const [table, column] = c.split(".");
            return doc.allRows(table).map((row) => ({ table, column, row }));
          });
        }`);
      try {
        const r = run(orders, moody, 20);
        if (r.result === "found") expect(r.finding.frames.at(-1)!.stale).toContainEqual(r.finding.failure.cell);
      } catch (e) {
        expect((e as Error).message).toContain("two different answers");
        refused++;
      }
    }
    expect(refused).toBeGreaterThan(0);
  });

  it("names a small waste too", () => {
    const code = orders.versions[3]!.code.replace("return cells;", 'cells.push({ table: "Customers", column: "tax", row: 900 });\n  return cells;');
    const r = run(orders, compileRule(code), 100);
    if (r.result !== "clean") throw new Error("found something");
    expect(r.price.worst).not.toBeNull();
  });

  it("calls a rule that recalculates everything right but wasteful", () => {
    const all = `export function affected(change, doc) {
      return ["Customers.spent", "Customers.tax", "Orders.amount"].flatMap((c) => {
        const [table, column] = c.split(".");
        return doc.allRows(table).map((row) => ({ table, column, row }));
      });
    }`;
    const r = run(orders, compileRule(all), 100);
    if (r.result !== "clean") throw new Error("found something");
    expect(r.price.worst!.recalculated).toBeGreaterThan(2500);
  });
});

describe("two engines, one answer", () => {
  const FORMULAS = [
    "$a + $b * 2 - 3", "($a - $b) / $c", "-$a / 4", "IF($a > $b, $a, $b)", "IF($k = \"North\", 1, 0)", "IF($to = $id, 5, $to.a)",
    "SUM(T.a WHERE k = $k)", "COUNT(T WHERE to = $id)", "FIRST(T.b WHERE a = $b)", "SUM(U.x WHERE owner = $to) + COUNT(U WHERE k = $k)",
    "FIRST(U.k WHERE x = $a)", "$to.k", "IF($a <> 0, $k, \"\")", "$k", "$to.b + $to.c", "IF($a <= $b, $a / $b, $b / $a)", "FIRST(U.owner WHERE k = $k)",
  ];
  it("agrees with SQLite on every formula, sheet and edit", () => {
    const correct = rule(orders, 3);
    let edits = 0;
    for (let seed = 1; seed <= 60; seed++) {
      const d = dice(seed);
      const text = `T\n  a number\n  b number\n  c number\n  k text\n  to -> T\n  f = ${d.pick(FORMULAS)}\n  g = ${d.pick(FORMULAS)}\nU\n  x number\n  k text\n  owner -> T\n  h = SUM(T.a WHERE to = $owner)\n`;
      const schema = parseSchema(text);
      const oracle = new Oracle(sql, schema);
      for (let n = 0; n < 12; n++) {
        const c = randomCase(schema, seed * 1000 + n);
        const sheet = new Sheet(schema, c.rows);
        oracle.start(c.rows);
        for (const e of c.edits) {
          sheet.apply(e, correct);
          const right = oracle.apply(e);
          edits++;
          for (const [t, rows] of Object.entries(right)) {
            expect([...sheet.rows.get(t)!.keys()].sort((a, b) => a - b)).toEqual(Object.keys(rows).map(Number));
            for (const [id, row] of Object.entries(rows)) {
              for (const [col, v] of Object.entries(row)) {
                if (!same(sheet.value(t, Number(id), col), v)) throw new Error(`${text}\n${t}.${col} row ${id}: ${sheet.value(t, Number(id), col)} but SQLite ${v}`);
              }
            }
          }
        }
      }
      oracle.close();
    }
    expect(edits).toBeGreaterThan(5000);
  });
  it("counts a sensible price for a sheet with formulas of the reader", () => {
    expect(price(parseSchema("T\n  a number\n  b = $a * 2\n"), rule(orders, 3)).edits[0]).toEqual({ edit: "Change T.a", recalculated: 1, needed: 1 });
  });
});
