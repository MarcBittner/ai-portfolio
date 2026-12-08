import { strict as assert } from "node:assert";
import { test } from "node:test";
import { createServer } from "node:http";
import { AddressInfo } from "node:net";
import { generate, PATIENTS } from "../src/data";
import { EVAL_SET, SAMPLES } from "../src/evalset";
import { runEval } from "../src/evalrun";
import { compute, MIN_CELL, wilson } from "../src/measures";
import { ask, numbersGrounded, templateSummary } from "../src/pipeline";
import { extractJson, guard, ruleParse, validate } from "../src/query";
import { handle } from "../src/server";

test("data is deterministic and shaped", () => {
  assert.deepEqual(generate(50), generate(50));
  assert.equal(PATIENTS.length, 2400);
  assert.ok(PATIENTS.every((p) => !/[a-z]{4}/i.test(p.id.replace("P", ""))));
});

test("measure counts match a hand count", () => {
  const r = compute({ measure: "cervical_cancer_screening", by: "none", filters: {} });
  const pop = PATIENTS.filter((p) => p.sex === "Female" && p.age >= 24 && p.age <= 64);
  assert.equal(r.overall.n, pop.length);
  assert.equal(r.overall.numerator, pop.filter((p) => p.cervical_screened).length);
});

test("group rows partition the population", () => {
  const r = compute({ measure: "blood_pressure_control", by: "race_ethnicity", filters: {} });
  assert.equal(r.rows.reduce((s, x) => s + x.n, 0), r.overall.n);
});

test("small cells are suppressed with no rate or counts", () => {
  const r = compute({ measure: "diabetes_a1c_poor_control", by: "none", filters: { race_ethnicity: "Unreported", insurance: "Commercial", site: "Harbor" } });
  assert.ok(r.overall.n < MIN_CELL);
  assert.equal(r.overall.suppressed, true);
  assert.equal(r.overall.rate, null);
  assert.equal(r.overall.numerator, null);
});

test("flags respect direction: lower is better for A1c", () => {
  const a1c = compute({ measure: "diabetes_a1c_poor_control", by: "insurance", filters: {} });
  for (const x of a1c.rows) if (x.flagged) assert.ok((x.gapPoints ?? 0) >= 5);
  const bp = compute({ measure: "blood_pressure_control", by: "insurance", filters: {} });
  for (const x of bp.rows) if (x.flagged) assert.ok((x.gapPoints ?? 0) <= -5);
  assert.ok(a1c.rows.some((x) => x.flagged) && bp.rows.some((x) => x.flagged));
});

test("wilson interval brackets the estimate", () => {
  const [lo, hi] = wilson(30, 100);
  assert.ok(lo < 0.3 && hi > 0.3 && lo > 0.2 && hi < 0.4);
});

test("validator rejects off-schema model output", () => {
  assert.equal(validate({ measure: "revenue", by: "none" }).spec, null);
  assert.equal(validate({ measure: "blood_pressure_control", by: "zip" }).spec, null);
  assert.equal(validate({ measure: "blood_pressure_control", by: "none", filters: { language: "Klingon" } }).spec, null);
  assert.equal(validate({ measure: "blood_pressure_control", by: "language", filters: { language: "Spanish" } }).spec, null);
  assert.ok(validate({ measure: "blood_pressure_control", by: "site", filters: { language: "Spanish" } }).spec);
  assert.throws(() => extractJson("no braces"));
  assert.deepEqual(extractJson('Sure: {"a":1} done'), { a: 1 });
});

test("patient-level questions are refused before any parsing", async () => {
  for (const q of ["Show the A1c for Maria Lopez born 1984-03-02", "List patients with uncontrolled diabetes", "MRN 12345 blood pressure", "Pressure of P00231"]) {
    assert.ok(guard(q), q);
    const a = await ask(q, { useModel: true, visitor: "t" });
    assert.equal(a.status, "refused");
    assert.equal(a.result, undefined);
  }
  assert.equal(guard("Blood pressure control by language"), null);
});

test("rule parser handles direct and filtered questions", () => {
  assert.deepEqual(ruleParse("Blood pressure control among Spanish-speaking patients by insurance").spec, { measure: "blood_pressure_control", by: "insurance", filters: { language: "Spanish" } });
  assert.equal(ruleParse("What was our revenue?").spec, null);
});

test("without a model, an unparseable paraphrase abstains and says so", async () => {
  delete process.env.LLM_GATEWAY_URL;
  const a = await ask(SAMPLES[1], { useModel: false, visitor: "t" });
  assert.equal(a.status, "abstained");
});

test("model summary with an invented number is rejected", () => {
  const r = compute({ measure: "blood_pressure_control", by: "site", filters: {} });
  const real = r.overall.rate;
  assert.equal(numbersGrounded(`Overall control is ${real}%.`, r), null);
  assert.match(numbersGrounded("Control improved by 77.7 points.", r) ?? "", /77\.7/);
  assert.match(templateSummary(r), /eligible patients/);
});

test("end to end with a stub gateway: valid, invalid and unreachable model output", async () => {
  let reply = '{"measure":"diabetes_a1c_poor_control","by":"site","filters":{"insurance":"Uninsured"}}';
  const gw = createServer((req, res) => {
    req.resume();
    req.on("end", () => {
      res.writeHead(200, { "content-type": "application/json" });
      res.end(JSON.stringify({ choices: [{ message: { content: reply } }], x_tier: "fallback", x_label: "small CPU model" }));
    });
  });
  await new Promise<void>((r) => gw.listen(0, r));
  process.env.LLM_GATEWAY_URL = `http://127.0.0.1:${(gw.address() as AddressInfo).port}`;
  const q = "How are we doing on sugar control for our uninsured folks, split by clinic?";
  const rulesOnly = ruleParse(q).spec;
  assert.ok(rulesOnly);
  const good = await ask(q, { useModel: true, visitor: "t" });
  assert.equal(good.parsedBy, "model");
  assert.equal(good.agreesWithRules, true);
  assert.equal(good.tier, "fallback");
  assert.equal(good.summaryBy, "template");
  assert.match(good.summaryNote ?? "", /rejected/);
  reply = '{"measure":"made_up","by":"none"}';
  const bad = await ask(q, { useModel: true, visitor: "t" });
  assert.equal(bad.parsedBy, "rules");
  assert.match(bad.modelNote ?? "", /validator/);
  reply = "I cannot do that";
  const junk = await ask(q, { useModel: true, visitor: "t" });
  assert.equal(junk.parsedBy, "rules");
  gw.close();
  delete process.env.LLM_GATEWAY_URL;
});

test("eval gate passes offline and paraphrases are the known gap", () => {
  const r = runEval();
  assert.equal(r.total, EVAL_SET.length);
  assert.ok(r.pass, JSON.stringify(r.failures));
  const para = r.classes.find((c) => c.cls === "paraphrase")!;
  assert.ok(para.accuracy < 1);
});

test("http: health, config, ask, eval", async () => {
  const srv = createServer(handle);
  await new Promise<void>((r) => srv.listen(0, r));
  const base = `http://127.0.0.1:${(srv.address() as AddressInfo).port}`;
  assert.equal((await fetch(base + "/health")).status, 200);
  assert.equal((await (await fetch(base + "/api/config")).json() as { patients: number }).patients, 2400);
  const a = (await (await fetch(base + "/api/ask", { method: "POST", body: JSON.stringify({ question: "Colorectal screening by language" }) })).json()) as { status: string; result: { rows: unknown[] } };
  assert.equal(a.status, "ok");
  assert.ok(a.result.rows.length >= 3);
  assert.equal((await fetch(base + "/api/ask", { method: "POST", body: "{}" })).status, 400);
  assert.equal(((await (await fetch(base + "/api/eval")).json()) as { pass: boolean }).pass, true);
  assert.equal((await fetch(base + "/")).status, 200);
  srv.close();
});
