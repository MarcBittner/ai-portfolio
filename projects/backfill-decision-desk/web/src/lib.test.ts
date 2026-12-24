import { describe, expect, it } from "vitest";
import { at, days, duration, editNode, firstInputs, iso, nights, setDeadline, slim, ticks, when, withRunTimes, runTime } from "./lib";
import type { Inputs } from "./types";

const raw = {
  metadata: { project_name: "p" }, macros: { "macro.a": { macro_sql: "secret" } },
  nodes: {
    "model.p.a": { name: "a", resource_type: "model", compiled_code: "select 1", raw_code: "{{ x }}", meta: { released: true }, config: { materialized: "table" } },
    "test.p.t": { name: "t", resource_type: "test" },
  },
  sources: { "source.p.s.t": { name: "t", source_name: "s", loaded_at_field: "d", columns: { d: {}, v: {} }, config: { meta: { keep_days: 9 } } } },
  exposures: { "exposure.p.e": { name: "e", owner: { name: "Ops", email: "ops@example.com" }, depends_on: { nodes: ["model.p.a"] } } },
};
const base = { source: "landing.x", column: "c", date_column: "d", bad_from: "2026-01-01", bad_to: "2026-01-02", today: "2026-01-03",
  start: "2026-01-03T20:00", keep_days: 21, credit_cap: 60 } as Inputs;

describe("a project of the reader's own", () => {
  it("sends models, and leaves macros, tests, raw code and addresses behind", () => {
    const text = JSON.stringify(slim(raw));
    for (const word of ["secret", "test.p.t", "{{", "example.com"]) expect(text).not.toContain(word);
    expect(slim(raw).nodes["model.p.a"].config.meta.released).toBe(true);
  });
  it("refuses other JSON files in words", () => {
    for (const bad of [null, 3, [], {}, { nodes: [] }, { nodes: {} }]) expect(() => slim(bad)).toThrow(/manifest\.json/);
    expect(() => withRunTimes(slim(raw), {})).toThrow(/run_results/);
  });
  it("starts from its first source, last week", () => {
    const i = firstInputs(slim(raw), base, "2026-03-02");
    expect(i).toMatchObject({ source: "s.t", column: "v", date_column: "d", keep_days: 9, bad_from: "2026-02-23", bad_to: "2026-03-01" });
  });
  it("takes run times over by model", () => {
    const r = withRunTimes(slim(raw), { results: [{ unique_id: "model.p.a", execution_time: 90 }, { unique_id: "x", execution_time: 1 }] });
    expect(r.matched).toBe(1);
    expect(r.manifest.nodes["model.p.a"].run_seconds).toBe(90);
  });
  it("edits a copy, not the sample", () => {
    const m = slim(raw);
    expect(editNode(m, "model.p.a", { sql: "select 2", meta: { released: false } }).nodes["model.p.a"].compiled_code).toBe("select 2");
    expect(setDeadline(m, "e", "2026-01-05T07:00").exposures["exposure.p.e"].config.meta.due).toBe("2026-01-05T07:00");
    expect(m.nodes["model.p.a"].compiled_code).toBe("select 1");
    expect(m.exposures["exposure.p.e"].config.meta.due).toBeUndefined();
  });
});

describe("time", () => {
  it("prints wall-clock times", () => {
    expect(when("2026-11-17T07:00")).toBe("Tue 17 Nov, 07:00");
    expect(days("2026-10-30", "2026-11-11")).toBe("30 Oct to 11 Nov");
    expect(duration(212)).toBe("3 h 32 min");
  });
  it("finds the nightly loads in a run, also across midnight", () => {
    const run = (a: string, b: string) => nights(at("2026-11-16T20:00"), at("2026-11-17T13:00"), a, b).map((n) => n.map(iso));
    expect(run("01:00", "03:30")).toEqual([["2026-11-17T01:00", "2026-11-17T03:30"]]);
    expect(run("23:00", "02:00")).toEqual([["2026-11-16T23:00", "2026-11-17T02:00"]]);
    expect(run("19:00", "21:00")).toEqual([["2026-11-16T20:00", "2026-11-16T21:00"]]);
  });
  it("keeps the axis readable", () => {
    for (const hours of [3, 17, 60, 400]) expect(ticks(0, hours * 3_600_000).length).toBeLessThanOrEqual(10);
  });
});

it("shows how a run time was worked out", () => {
  expect(runTime({ fixed: 6, per_day: 27, days: 13, parts: [1] }, "M", "Medium", 1.7))
    .toBe("On Small: 6 min to start and 27 min for each of 13 days. Medium does the days 1.7 times faster.");
  expect(runTime({ fixed: 5, per_day: 15, days: 13, parts: [1, 2] }, "XS", "X-Small", 1.7))
    .toBe("On Small: 5 min to start and 15 min for each of 13 days. X-Small needs 1.7 times as long for the days. The start is paid again for each of the 2 parts.");
  expect(runTime({ fixed: 3, per_day: 0, days: 0, parts: [] }, "L", "Large", 1.7)).toBe("On Small: 3 min to start.");
});
