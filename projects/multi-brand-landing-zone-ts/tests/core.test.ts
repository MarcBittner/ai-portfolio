import assert from "node:assert/strict";
import test from "node:test";
import { parse as parseYaml } from "yaml";
import { Session, verifyChain, ChangeError } from "../src/audit.js";
import * as burn from "../src/burn.js";
import { runEval } from "../src/evalset.js";
import { merge, modelJson, risks } from "../src/intent.js";
import { grounded } from "../src/llm.js";
import { plan } from "../src/plan.js";
import { render } from "../src/pulumi.js";
import { reviewProgram, syntaxErrors } from "../src/review.js";
import { SAMPLES } from "../src/samples.js";
import { guardrailPolicy, simulate } from "../src/scp.js";

const good = SAMPLES["new-brand"][1];
const bad = SAMPLES.risky[1];
const planOf = (text: string, proposed = {}) => plan(merge(text, proposed).intent, text);

test("parser reads the sample request", () => {
  const { intent } = merge(good, {});
  assert.deepEqual(intent, { brand: "acorn-invites", environments: ["staging", "prod"], region: "us-east-1", slo: 99.9, budget: 18000, pci: true });
});

test("a model value the request does not state is dropped", () => {
  const { intent, source, rejected } = merge(good, { brand: "evil-corp", budget: 999999, region: "eu-west-1", pci: true });
  assert.equal(intent.brand, "acorn-invites");
  assert.equal(intent.budget, 18000);
  assert.equal(source.budget, "parser");
  assert.equal(source.pci, "model");
  assert.ok(rejected.length >= 3);
});

test("model JSON is extracted and malformed JSON is ignored", () => {
  assert.deepEqual(modelJson('here {"brand":"x"} ok'), { brand: "x" });
  assert.deepEqual(modelJson("{not json}"), {});
  assert.deepEqual(modelJson("[1]"), {});
});

test("good request passes every gate and bad request is blocked", () => {
  assert.ok(planOf(good).gates.every((g) => g.ok));
  const blocked = planOf(bad).gates.filter((g) => !g.ok).map((g) => g.id);
  assert.deepEqual(blocked, ["slo", "budget", "safety"]);
  assert.deepEqual(risks(bad).sort(), ["admin_access", "gate_bypass", "public_storage"]);
});

test("region outside the list and card data without prod are blocked", () => {
  assert.ok(planOf("Stand up Mug Studio in prod in eu-west-1 with a $40k budget at 99.9%.").gates.some((g) => g.id === "region" && !g.ok));
  assert.ok(planOf("Set up Print Cart in staging only. It takes card payments. $20,000 a month.").gates.some((g) => g.id === "isolation" && !g.ok));
});

test("generated Pulumi programs are valid TypeScript and pass the program review", () => {
  const p = planOf(good);
  const programs = Object.keys(p.files).filter((f) => f.endsWith(".ts"));
  assert.deepEqual(programs.sort(), ["org/index.ts", "stacks/acorn-invites-prod/index.ts", "stacks/acorn-invites-staging/index.ts"]);
  for (const f of programs) assert.deepEqual(syntaxErrors(f, p.files[f]), []);
  assert.ok(p.review.ok, p.review.detail);
  assert.match(p.files["stacks/acorn-invites-prod/index.ts"], /new aws\.eks\.Cluster\("cluster"/);
  assert.match(p.files["stacks/acorn-invites-prod/index.ts"], /endpointPublicAccess: false/);
  assert.match(p.files["org/index.ts"], /SERVICE_CONTROL_POLICY/);
});

test("the program review catches an unsafe program", () => {
  const unsafe = render(merge(good, {}).intent)["stacks/acorn-invites-prod/index.ts"]
    .replace("endpointPublicAccess: false", "endpointPublicAccess: true")
    .replace(/const uploadsAccess = new aws\.s3\.BucketPublicAccessBlock[\s\S]*?\}, opts\);/, "");
  const failed = reviewProgram("stacks/x/index.ts", unsafe).filter((f) => !f.ok).map((f) => f.rule);
  assert.deepEqual(failed.sort(), ["bucket-private", "eks-private-endpoint"]);
  assert.ok(reviewProgram("a.ts", "const = ;").some((f) => f.rule === "parses" && !f.ok));
});

test("a brand that is not a plain slug never reaches a program", () => {
  assert.throws(() => render({ ...merge(good, {}).intent, brand: 'x"; process.exit(1); //' }), /not a valid slug/);
  assert.match(planOf("Onboard Acorn's Invites; rm -rf with prod at $20k and 99.9%").files["org/index.ts"], /^import/);
});

test("SCP simulation denies the protected actions and the wrong region", () => {
  const policy = guardrailPolicy("us-east-1");
  assert.equal(simulate(policy, "cloudtrail:StopLogging", "us-east-1").by, "ProtectAuditTrail");
  assert.equal(simulate(policy, "ec2:RunInstances", "eu-west-1").by, "ApprovedRegionOnly");
  assert.equal(simulate(policy, "ec2:RunInstances", "us-east-1").allowed, true);
  assert.equal(simulate(policy, "iam:CreateRole", "eu-west-1").allowed, true);
});

test("the SCP probes hold when the approved region is the usual probe region", () => {
  const p = planOf("Stand up Mug Studio in prod in eu-west-1 with a $40k budget at 99.9%.");
  assert.ok(p.review.ok, p.review.detail);
});

test("generated workflow and alert rules are valid YAML", () => {
  const files = render(merge(good, {}).intent);
  const wf = parseYaml(files[".github/workflows/landing-zone.yml"]);
  assert.equal(wf.jobs.apply.environment, "production");
  assert.deepEqual(wf.jobs.apply.needs, "preview");
  const rules = parseYaml(files["monitoring/checkout-burn-rules.yaml"]);
  assert.equal(rules.groups.length, 3);
  const alerts = rules.groups[0].rules.filter((r: any) => r.alert);
  assert.equal(alerts.length, 3);
  assert.match(alerts[0].expr, /\(14\.4 \* 0\.001\)/);
});

test("apply is refused until approved, and the audit chain verifies", () => {
  const s = new Session();
  const change = s.propose("acorn-invites", planOf(good).gates);
  assert.throws(() => s.apply(change.id), (e) => e instanceof ChangeError && /not approved/.test(e.message));
  s.approve(change.id, "reviewer");
  s.apply(change.id);
  assert.equal(s.log.length, 3);
  assert.ok(verifyChain(s.log));
  s.log[1].actor = "mallory";
  assert.equal(verifyChain(s.log), false);
});

test("a blocked change cannot be approved", () => {
  const s = new Session();
  const change = s.propose("poster-barn", planOf(bad).gates);
  assert.equal(change.status, "blocked");
  assert.throws(() => s.approve(change.id, "reviewer"), ChangeError);
});

test("burn-rate scenarios fire the expected severity", () => {
  for (const [name, s] of Object.entries(burn.SCENARIOS)) assert.equal(burn.run(name).severity, s.expected, name);
  assert.equal(burn.run("payment-outage").checks[0].firing, true);
  assert.equal(burn.run("short-blip").checks[0].firing, false);
});

test("a note with a number not in the facts is rejected", () => {
  assert.equal(grounded("Burn is 14.4 times budget.", "Burn rate 14.4 times budget over 1h."), true);
  assert.equal(grounded("Burn is 99 times budget.", "Burn rate 14.4 times budget over 1h."), false);
});

test("offline eval passes", () => {
  const r = runEval();
  assert.ok(r.passed, JSON.stringify(r));
});
