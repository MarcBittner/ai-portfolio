import { expect, it } from "vitest";
import { loadDb } from "../src/engine/data";
import { like } from "../src/engine/evaluate";
import { parse, QueryError } from "../src/engine/lang";
import { prove } from "../src/engine/proof";
import { findFix } from "../src/engine/repair";
import { SAMPLE_CSVS, SCENARIOS } from "../src/engine/samples";
import { runWorkflow } from "../src/engine/workflow";

const people = Array.from({ length: 1000 }, (_, i) => `P${i},Person ${i},ACTIVE,CA,2020-01-01,${i % 9 ? "2021-01-01" : ""},${i ? `P${Math.floor(i / 8)}` : ""}`);
const courses = Array.from({ length: 1000 }, (_, i) => `T${i},P${i},Supervisor conduct,2024-01-01,${i % 3 ? "2024-02-02" : ""}`);
const big = loadDb({
  ...SAMPLE_CSVS,
  employees: ["id,name,status,work_state,start_date,manager_since,manager_id", ...people].join("\n"),
  trainings: ["id,employee_id,course,assigned_on,completed_on", ...courses].join("\n"),
}).db!;

it("proves, repairs and runs the largest table in a few seconds", () => {
  const q = parse(SCENARIOS[0].query);
  const cases = [{ personId: "P3", expect: true, why: "" }, { personId: "P1", expect: false, why: "" }, { personId: "P0", expect: true, why: "" }, { personId: "P900", expect: true, why: "" }];
  const start = performance.now();
  prove(q, big, "2026-03-02", cases);
  const proved = performance.now();
  runWorkflow(q, big, "2026-03-02", "every-day");
  const ran = performance.now();
  const fix = findFix(q, big, "2026-03-02", cases);
  const fixed = performance.now();
  console.log(`prove ${Math.round(proved - start)} ms, run ${Math.round(ran - proved)} ms, fix ${Math.round(fixed - ran)} ms after ${fix.tried} queries`);
  expect(fixed - start).toBeLessThan(15_000);
});

it("stops a join that explodes", () => {
  const flat = loadDb({
    ...SAMPLE_CSVS,
    employees: ["id,name,manager_id", "B,Boss,", ...Array.from({ length: 900 }, (_, i) => `P${i},Person ${i},B`)].join("\n"),
    devices: ["id,employee_id,kind,serial,returned_on", ...Array.from({ length: 900 }, (_, i) => `D${i},B,Laptop,S${i},`)].join("\n"),
  }).db!;
  expect(() => prove(parse("SELECT name FROM employees WHERE reports.name != 'x' AND devices.kind = 'Laptop'"), flat, "2026-03-02", [])).toThrow(QueryError);
});

it("matches a hostile LIKE pattern quickly", () => {
  const start = performance.now();
  expect(like("a".repeat(2000), "%a".repeat(200) + "b")).toBe(false);
  expect(performance.now() - start).toBeLessThan(2000);
});
