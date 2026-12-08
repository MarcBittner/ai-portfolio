import { test } from "node:test";
import assert from "node:assert/strict";
import { casValid } from "../src/cas";
import { DOCS } from "../src/docs";
import { extractRules, leftovers } from "../src/extract";
import { gate, runEval } from "../src/evalrun";
import { numbersIn } from "../src/numbers";
import { analyze } from "../src/pipeline";
import { GOLD_PAIRS, resolve, resolveMetrics } from "../src/resolve";
import { check, parseProposals } from "../src/verify";

test("CAS checksum accepts real numbers and rejects look-alikes", () => {
  for (const c of ["67-64-1", "7647-14-5", "108-88-3", "9002-07-7"]) assert.ok(casValid(c), c);
  for (const c of ["1999-01-7", "4471-22-3", "67-64-2"]) assert.ok(!casValid(c), c);
});

test("every hand-labelled CAS passes its own checksum", () => {
  for (const d of DOCS) if (d.gold.cas) assert.ok(casValid(d.gold.cas), d.id);
});

test("number words are read", () => {
  assert.deepEqual(numbersIn("between two and eight degrees"), [2, 8]);
  assert.deepEqual(numbersIn("-20 °C to 99,5"), [-20, 99.5]);
});

test("v2 handles conversions that v1 misses", () => {
  const psi = DOCS.find((d) => d.id === "e01")!.text;
  assert.equal(extractRules(psi, "v1").max_pressure_bar, undefined);
  assert.equal(extractRules(psi, "v2").max_pressure_bar?.value, "8.3");
  const f = DOCS.find((d) => d.id === "r05")!.text;
  assert.equal(extractRules(f, "v2").storage_temp_c?.value, "15/25");
  assert.equal(extractRules(f, "v2").volume_ml?.value, "3785");
});

test("invalid CAS-like part numbers are ignored by v2 but taken by the loose v3", () => {
  const t = DOCS.find((d) => d.id === "r07")!.text;
  assert.equal(extractRules(t, "v2").cas?.value, "75-09-2");
  assert.equal(extractRules(t, "v3").cas?.value, "1999-01-7");
});

test("spans point at the extracted words", () => {
  for (const d of DOCS) for (const h of Object.values(extractRules(d.text, "v2"))) assert.ok(d.text.slice(h.span.start, h.span.end).length > 0);
  const t = DOCS[0].text;
  const h = extractRules(t, "v2").cas!;
  assert.equal(t.slice(h.span.start, h.span.end), "67-64-1");
});

test("a field with a cue but no rule match is routed to the model", () => {
  const d = DOCS.find((x) => x.id === "r04")!;
  const found = extractRules(d.text, "v2");
  assert.deepEqual(leftovers(d.text, found), ["storage_temp_c"]);
  assert.equal(leftovers(DOCS[0].text, extractRules(DOCS[0].text, "v2")).length, 0);
});

test("eval is deterministic and v2 beats v1 on recall without losing precision", () => {
  const a = runEval("v2");
  assert.deepEqual(a, runEval("v2"));
  const b = runEval("v1");
  assert.ok(a.overall.recall > b.overall.recall);
  assert.ok(a.overall.precision >= b.overall.precision);
  assert.equal(a.docs, 20);
});

test("hybrid routing needs fewer calls than one per sheet", () => {
  const r = runEval("v2").routing;
  assert.ok(r.hybridCalls < r.naiveCalls / 2);
});

test("gate passes a genuine improvement and blocks the loosened rules per field", () => {
  assert.ok(gate("v1", "v2").pass);
  const g = gate("v2", "v3");
  assert.ok(!g.pass);
  const failed = g.checks.filter((c) => !c.pass).map((c) => c.name);
  assert.ok(failed.some((n) => n.startsWith("cas")));
  assert.ok(failed.some((n) => n.startsWith("purity_pct")));
});

test("model proposals: quote must be in the sheet and numbers must come from the quote", () => {
  const text = DOCS.find((d) => d.id === "r04")!.text;
  const good = check({ field: "storage_temp_c", value: "2/8", quote: "between two and eight degrees Celsius" }, text);
  assert.ok(good.ok);
  const invented = check({ field: "storage_temp_c", value: "99", quote: "certified for 99 bar service" }, text);
  assert.ok(!invented.ok);
  const wrongNumber = check({ field: "storage_temp_c", value: "4/8", quote: "between two and eight degrees Celsius" }, text);
  assert.ok(!wrongNumber.ok);
  assert.match(wrongNumber.reason, /not in the quote/);
});

test("proposal parser tolerates chatter around the JSON and drops unusable entries", () => {
  const raw = 'Sure! {"storage_temp_c": {"value": "2/8", "quote": "x"}, "volume_ml": {"value": "", "quote": "y"}, "other": 1} done';
  assert.deepEqual(parseProposals(raw, ["storage_temp_c", "volume_ml"]), [{ field: "storage_temp_c", value: "2/8", quote: "x" }]);
  assert.deepEqual(parseProposals("no json", ["volume_ml"]), []);
});

test("simulated wrong answer is rejected and nothing is added", async () => {
  const doc = DOCS.find((d) => d.id === "r04")!;
  const a = await analyze(doc, { version: "v2", useModel: true, simulateBad: true, visitor: "t" });
  assert.equal(a.llm.simulated, true);
  assert.equal(a.checked.length, 1);
  assert.ok(!a.checked[0].ok);
  assert.ok(!a.fields.some((f) => f.source === "model"));
});

test("without a configured model the rules result stands and says so", async () => {
  delete process.env.LLM_GATEWAY_URL;
  const a = await analyze(DOCS.find((d) => d.id === "r04")!, { version: "v2", useModel: true, simulateBad: false, visitor: "t" });
  assert.match(a.llm.error ?? "", /no model/);
  assert.ok(a.fields.length > 0);
});

test("entity resolution never merges automatically without CAS agreement and has no wrong merges", () => {
  const c = resolve();
  const m = resolveMetrics(c);
  assert.equal(m.wrongAuto, 0);
  assert.equal(m.autoMatches, 7);
  assert.ok(c.filter((x) => x.verdict === "match").every((x) => GOLD_PAIRS[x.b] === x.a));
  const noCas = c.find((x) => x.b === "b8")!;
  assert.equal(noCas.verdict, "review");
  assert.equal(c.find((x) => x.b === "b11")!.verdict, "none");
});
