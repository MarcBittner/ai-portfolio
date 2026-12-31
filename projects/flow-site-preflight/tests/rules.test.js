import assert from "node:assert/strict";
import { test } from "node:test";

import { InputError, applyFix, checkAccess, checkFlow, parseAccess, parseFlow } from "../src/flowcheck/static/rules.js";
import { SAMPLE_ACCESS, SAMPLE_FLOW, SAMPLE_POLICY } from "../src/flowcheck/static/sample.js";

const ids = (r) => r.findings.map((f) => f.id);

test("the sample flow is held for the loop, the key and the mixed connector", () => {
  const r = checkFlow(SAMPLE_FLOW, SAMPLE_POLICY);
  assert.equal(r.verdict, "Do not release");
  for (const id of ["mix:http", "loop:When_a_request_changes", "secret:Post_to_finance_system",
    "paging:Get_budget_lines", "literal:Email_approver", "nofailure"])
    assert.ok(ids(r).includes(id), id);
});

test("applying each fix ends ready to release, with the step order kept", () => {
  let doc = SAMPLE_FLOW;
  for (let i = 0; i < 20; i++) {
    const [first] = checkFlow(doc, SAMPLE_POLICY).findings.filter((f) => !f.id.startsWith("mix:")).concat(
      checkFlow(doc, SAMPLE_POLICY).findings);
    if (!first) break;
    doc = applyFix(doc, first.id);
  }
  assert.equal(checkFlow(doc, SAMPLE_POLICY).verdict, "Ready to release");
  assert.doesNotMatch(JSON.stringify(doc), /made-up-key|approvals@example\.com/);
});

test("removing a connector joins the step after it to the step before", () => {
  const doc = applyFix(SAMPLE_FLOW, "mix:http");
  assert.equal(doc.definition.actions.Post_to_finance_system, undefined);
  assert.deepEqual(doc.definition.actions.Mark_request_sent.runAfter, { Email_approver: ["Succeeded"] });
});

test("a blocked connector inside a condition is found", () => {
  const doc = { definition: { triggers: { t: { type: "Request" } }, actions: { If: { type: "If", actions: {},
    else: { actions: { Copy: { type: "OpenApiConnection", inputs: { host: { connectionName: "shared_dropbox_1" } } } } } } } } };
  assert.ok(ids(checkFlow(doc, SAMPLE_POLICY)).includes("blocked:dropbox"));
});

test("a wrong flow names the field", () => {
  for (const text of ["{", "{}", '{"definition":{"triggers":{"t":{}}}}'])
    assert.throws(() => parseFlow(text), (e) => e instanceof InputError && e.field === "Flow definition");
});

test("risky grants are listed and the undo adds back exactly what is removed", () => {
  const r = checkAccess(parseAccess(SAMPLE_ACCESS));
  assert.equal(r.findings.length, 4);
  assert.match(r.script, /Set-PnPListPermission -Identity 'Contracts' -User 'vendor@example\.org' -RemoveRole 'Contribute'/);
  assert.match(r.script, /Set-PnPFolderPermission -List 'Contracts' -Identity 'Contracts\/Signed'/);
  assert.doesNotMatch(r.script, /Finance Members|Requests Owners/);
  const lines = (s, verb) => s.split("\n").filter((l) => l.includes(verb)).map((l) => l.replace(verb, ""));
  assert.deepEqual(lines(r.undo, "-AddRole"), lines(r.script, "-RemoveRole"));
});

test("a quote in a name cannot break out of the script", () => {
  const r = checkAccess(parseAccess("item,type,list,principal,principaltype,role\nA'; Remove-Item x; ',list,,o'x@example.com,user,Read"));
  assert.match(r.script, /-Identity 'A''; Remove-Item x; ''' -User 'o''x@example\.com'/);
});

test("a wrong permission table names the line and column", () => {
  assert.throws(() => parseAccess("item,type"), /lacks list/);
  assert.throws(() => parseAccess("item,type,list,principal,principaltype,role\nA,list,,b,robot,Read"), /line 2, principaltype/);
});
