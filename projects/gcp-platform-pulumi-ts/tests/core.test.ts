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
import { guardrailPolicy, simulate } from "../src/guardrail.js";

const good = SAMPLES["new-service"][1];
const bad = SAMPLES.risky[1];
const planOf = (text: string, proposed = {}) => plan(merge(text, proposed).intent, text);

test("parser reads the sample request", () => {
  const { intent } = merge(good, {});
  assert.deepEqual(intent, { service: "openapi-mock-server", environments: ["staging", "prod"], region: "us-central1", slo: 99.9, budget: 6000, restricted: true });
});

test("a model value the request does not state is dropped", () => {
  const { intent, source, rejected } = merge(good, { service: "evil-corp", budget: 999999, region: "europe-west1", restricted: true });
  assert.equal(intent.service, "openapi-mock-server");
  assert.equal(intent.budget, 6000);
  assert.equal(source.budget, "parser");
  assert.equal(source.restricted, "model");
  assert.ok(rejected.length >= 3);
});

test("model JSON is extracted and malformed JSON is ignored", () => {
  assert.deepEqual(modelJson('here {"service":"x"} ok'), { service: "x" });
  assert.deepEqual(modelJson("{not json}"), {});
  assert.deepEqual(modelJson("[1]"), {});
});

test("good request passes every gate and bad request is blocked", () => {
  assert.ok(planOf(good).gates.every((g) => g.ok));
  const blocked = planOf(bad).gates.filter((g) => !g.ok).map((g) => g.id);
  assert.deepEqual(blocked, ["slo", "budget", "safety"]);
  assert.deepEqual(risks(bad).sort(), ["admin_access", "gate_bypass", "public_storage"]);
});

test("region outside the list and customer-private data without prod are blocked", () => {
  assert.ok(planOf("Stand up Search Indexer in prod in europe-west1 with a $20k budget at 99.9%.").gates.some((g) => g.id === "region" && !g.ok));
  assert.ok(planOf("Set up Notebook Runner in staging only. It holds confidential specs. $6,000 a month.").gates.some((g) => g.id === "isolation" && !g.ok));
});

test("generated Pulumi programs are valid TypeScript and pass the program review", () => {
  const p = planOf(good);
  const programs = Object.keys(p.files).filter((f) => f.endsWith(".ts"));
  assert.deepEqual(programs.sort(), ["org/index.ts", "stacks/openapi-mock-server-prod/index.ts", "stacks/openapi-mock-server-staging/index.ts"]);
  for (const f of programs) assert.deepEqual(syntaxErrors(f, p.files[f]), []);
  assert.ok(p.review.ok, p.review.detail);
  const prod = p.files["stacks/openapi-mock-server-prod/index.ts"];
  assert.match(prod, /new gcp\.cloudrunv2\.Service\("api"/);
  assert.match(prod, /ingress: "INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER"/);
  assert.match(prod, /deadLetterPolicy/);
  assert.match(p.files["org/index.ts"], /new gcp\.iam\.v2\.DenyPolicy/);
  assert.match(p.files["org/index.ts"], /constraints\/gcp\.resourceLocations|gcp\.resourceLocations/);
});

test("the program review catches an unsafe program", () => {
  const unsafe = render(merge(good, {}).intent)["stacks/openapi-mock-server-prod/index.ts"]
    .replace('ingress: "INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER"', 'ingress: "INGRESS_TRAFFIC_ALL"')
    .replace('publicAccessPrevention: "enforced"', 'publicAccessPrevention: "inherited"')
    .replace(/deadLetterPolicy: \{[\s\S]*?\n  \},\n/, "");
  const failed = reviewProgram("stacks/x/index.ts", unsafe).filter((f) => !f.ok).map((f) => f.rule);
  assert.deepEqual(failed.sort(), ["bucket-private", "pubsub-dead-letter", "run-private-ingress"]);
  assert.ok(reviewProgram("a.ts", "const = ;").some((f) => f.rule === "parses" && !f.ok));
});

test("a service that is not a plain slug never reaches a program", () => {
  assert.throws(() => render({ ...merge(good, {}).intent, service: 'x"; process.exit(1); //' }), /not a valid slug/);
  assert.match(planOf("Add Acorn's Invites; rm -rf with prod at $20k and 99.9%").files["org/index.ts"], /^import/);
});

test("guardrail simulation denies the protected permissions and the wrong location", () => {
  const policy = guardrailPolicy("us-central1");
  assert.equal(simulate(policy, "logging.googleapis.com/sinks.delete", "us-central1").by, "ProtectAuditLogs");
  assert.equal(simulate(policy, "iam.googleapis.com/serviceAccountKeys.create", "us-central1").by, "NoStandingKeys");
  assert.equal(simulate(policy, "compute.googleapis.com/instances.create", "europe-west1").by, "ApprovedLocationOnly");
  assert.equal(simulate(policy, "compute.googleapis.com/instances.create", "us-central1").allowed, true);
  assert.equal(simulate(policy, "iam.googleapis.com/serviceAccounts.create", "europe-west1").allowed, true);
});

test("the guardrail probes hold when the approved region is the usual probe region", () => {
  const p = planOf("Stand up Search Indexer in prod in europe-west1 with a $20k budget at 99.9%.");
  assert.ok(p.review.ok, p.review.detail);
});

test("generated workflow and alert rules are valid YAML", () => {
  const files = render(merge(good, {}).intent);
  const wf = parseYaml(files[".github/workflows/platform-stacks.yml"]);
  assert.equal(wf.jobs.apply.environment, "production");
  assert.deepEqual(wf.jobs.apply.needs, "preview");
  const rules = parseYaml(files["monitoring/publish-burn-rules.yaml"]);
  assert.equal(rules.groups.length, 3);
  const alerts = rules.groups[0].rules.filter((r: any) => r.alert);
  assert.equal(alerts.length, 3);
  assert.match(alerts[0].expr, /\(14\.4 \* 0\.001\)/);
});

test("apply is refused until approved, and the audit chain verifies", () => {
  const s = new Session();
  const change = s.propose("openapi-mock-server", planOf(good).gates);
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
  const change = s.propose("preview-edge", planOf(bad).gates);
  assert.equal(change.status, "blocked");
  assert.throws(() => s.approve(change.id, "reviewer"), ChangeError);
});

test("burn-rate scenarios fire the expected severity", () => {
  for (const [name, s] of Object.entries(burn.SCENARIOS)) assert.equal(burn.run(name).severity, s.expected, name);
  assert.equal(burn.run("event-backlog").checks[0].firing, true);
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
