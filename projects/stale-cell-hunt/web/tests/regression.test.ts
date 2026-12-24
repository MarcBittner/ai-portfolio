import initSqlJs from "sql.js";
import { transform } from "sucrase";
import { expect, it } from "vitest";
import { hunt } from "../src/hunt";
import { testFile } from "../src/regression";
import { compileRule } from "../src/rule";
import { SAMPLES } from "../src/samples";
import * as schema from "../src/schema";
import * as sheet from "../src/sheet";

/** Runs the downloaded file with a given rule in place of ../src/recalc. */
function runFile(text: string, code: string) {
  const modules: Record<string, unknown> = {
    vitest: { expect, it: (_: string, body: () => void) => body() },
    "../src/recalc": { affected: compileRule(code) },
    "../src/schema": schema,
    "../src/sheet": sheet,
  };
  const js = transform(text, { transforms: ["typescript", "imports"], production: true }).code;
  new Function("exports", "require", js)({}, (name: string) => modules[name]);
}

it("downloads a test that fails on the faulty rule and passes on the repaired one", async () => {
  const sql = await initSqlJs();
  for (const s of SAMPLES) {
    const r = hunt(sql, { schema: s.schema, rule: compileRule(s.versions[0]!.code), seed: 1, sheets: 300, kept: [] });
    if (r.result !== "found") throw new Error("nothing found");
    const text = testFile(s.schema, r.finding);
    expect(() => runFile(text, s.versions[0]!.code)).toThrow();
    runFile(text, s.versions.at(-1)!.code);
  }
});
