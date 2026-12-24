import { describe, expect, it } from "vitest";
import { packZip, readPackage, readZip, xmlFault, type Files } from "./package";
import { notCompared, settleCarried, rehearse, suggest, type Input } from "./rehearse";
import { plan, readSettings, runbook, settingsFile } from "./plan";
import { failure, headline } from "./words";
import { IDS, SAMPLE } from "./sample";

const read = (f: Files) => readPackage(f);
const base = (over: Partial<Input> = {}): Input => ({
  release: read(SAMPLE.release), installed: read(SAMPLE.installed), snapshot: read(SAMPLE.snapshot), others: [],
  settings: JSON.parse(SAMPLE.settings), counts: SAMPLE.counts, action: "upgrade", overwrite: false, decisions: {}, ...over,
});
const FORM = `form:${IDS.form}`, VIEW = `view:${IDS.view}`, FLOW = `flow:${IDS.flow}`, ROLE = `role:${IDS.role}`;
const STATUS = "choice:msnfp_disbursement.mg_paymentstatus", PAID_ON = "column:msnfp_award.mg_paidon";
const get = (r: ReturnType<typeof rehearse>, key: string) => r.findings.find((f) => f.key === key)!;
const edit = (f: Files, from: string | RegExp, to: string, file = "customizations.xml"): Files => {
  const next = f[file].replace(from, to);
  if (next === f[file]) throw new Error("the edit changed nothing");
  return { ...f, [file]: next };
};

describe("the sample as it opens: upgrade, no overwrite", () => {
  const r = rehearse(base());
  it("goes in, and is still not safe", () => {
    expect(r.blockers).toEqual([]);
    expect(r.outcome).toBe("unsafe");
    expect(r.findings.filter((f) => f.status === "open").map((f) => f.key).sort())
      .toEqual([FORM, VIEW, FLOW, ROLE, STATUS, PAID_ON, "variable:mg_SecondApprovalLimit"].sort());
  });
  it("keeps production's approval section, so the second approver never shows", () => {
    expect(get(r, FORM).hidden.map((c) => c.after)).toEqual(["Second approver", "Second approval on"]);
    const after = Object.values(r.after.get(FORM)!);
    expect(after).toContain("Auditor note");
    expect(after).not.toContain("Second approver");
  });
  it("still takes the release's version of the section production never touched", () => {
    expect(r.after.get(FORM)!["award|field|mg_paidon"]).toBeUndefined();
  });
  it("keeps the whole production view, because a view is not merged", () => {
    expect(r.after.get(VIEW)).toEqual(base().snapshot!.components.get(VIEW)!.facts);
    expect(get(r, VIEW).lost).toEqual([]);
  });
  it("sees that a flow opened and saved in production hides the new flow, though nothing in it differs", () => {
    expect(get(r, FLOW).hidden.length).toBeGreaterThan(0);
    expect(get(r, FLOW).ifReleaseWins).toEqual([]);
  });
  it("replaces the custom role, so the write privilege added in production is gone", () => {
    expect(get(r, ROLE).lost.map((c) => c.fact)).toEqual(["privilege|prvWritemsnfp_disbursement"]);
    expect(r.after.get(ROLE)!["privilege|prvReadmsnfp_report"]).toBe("Global");
  });
  it("finds one option value with two meanings", () => {
    const f = get(r, STATUS);
    expect(f.kind).toBe("clash");
    expect(f.rows).toBe(23);
    expect(r.after.get(STATUS)!["option|913610004"]).toBe("Returned by payee");
  });
  it("deletes the column with its 312 dates", () => {
    expect(get(r, PAID_ON)).toMatchObject({ kind: "delete", rows: 312 });
    expect(r.after.has(PAID_ON)).toBe(false);
  });
});

describe("overwrite customizations", () => {
  const r = rehearse(base({ overwrite: true }));
  it("lets the view and the flow through, at the price of production's own column and sort order", () => {
    expect(r.findings.some((f) => f.key === FLOW && f.status === "open")).toBe(false);
    expect(get(r, VIEW).lost.map((c) => c.fact).sort()).toEqual(["column|msnfp_noticeofawarddate", "sort|msnfp_noticeofawarddate"]);
    expect(get(r, VIEW).status).toBe("open");
  });
  it("does nothing for the form", () => {
    expect(get(r, FORM).hidden).toHaveLength(2);
    expect(get(r, FORM).status).toBe("open");
  });
  it("turns 23 returned payments into payments on hold", () => {
    expect(r.after.get(STATUS)!["option|913610004"]).toBe("On hold");
    expect(get(r, STATUS).status).toBe("open");
  });
});

describe("solution action", () => {
  it("update leaves the removed column behind and deletes nothing", () => {
    const r = rehearse(base({ action: "update" }));
    expect(get(r, PAID_ON)).toMatchObject({ kind: "leftover", status: "note" });
    expect(r.after.has(PAID_ON)).toBe(true);
  });
  it("stage for upgrade makes room to copy the values first, and there is no plan while other findings are open", () => {
    const r = rehearse(base({ action: "stage" }));
    expect(get(r, PAID_ON).status).toBe("planned");
    expect(plan(base({ action: "stage" }), r)).toEqual([]);
  });
  it("a removed column that is empty needs no care, one with an unknown count does", () => {
    expect(get(rehearse(base({ counts: { "msnfp_award.mg_paidon": 0 } })), PAID_ON).status).toBe("note");
    expect(get(rehearse(base({ counts: {} })), PAID_ON).status).toBe("open");
  });
  it("another solution that uses the column stops the upgrade, and the staged one too, but not an update", () => {
    const others = [read(SAMPLE.reporting)];
    for (const action of ["upgrade", "stage"] as const) {
      const r = rehearse(base({ others, action }));
      expect(r.outcome).toBe("fails");
      expect(r.blockers[0].text).toContain("Awards paid this quarter");
    }
    expect(rehearse(base({ others, action: "update" })).blockers).toEqual([]);
  });
  it("production's own form section that still shows the column stops the upgrade until its layer goes", () => {
    const snapshot = read(edit(SAMPLE.snapshot, '<cell id="{cell-mg_paidon}">', '<cell id="{x}"><labels /><control id="extra" datafieldname="mg_extra" /></cell><cell id="{cell-mg_paidon}">'));
    expect(rehearse(base({ snapshot })).blockers[0].text).toContain("Award: grants officer");
    expect(rehearse(base({ snapshot, decisions: { [FORM]: "release" } })).blockers).toEqual([]);
  });
});

describe("from the suggestion to a release that may go in", () => {
  const first = base();
  const s = suggest(first);
  it("suggests the choice that loses nothing on either side", () => {
    expect(s).toEqual({ action: "stage", overwrite: false,
      decisions: { [FORM]: "carry", [VIEW]: "carry", [FLOW]: "release", [ROLE]: "carry", [STATUS]: "carry" } });
  });
  it("says this package must be rebuilt, not imported", () => {
    const input = { ...first, ...s, settings: settingsFile(first.release, first.settings, { mg_SecondApprovalLimit: "25000" }) };
    const r = rehearse(input);
    expect(r.outcome).toBe("rebuild");
    expect(plan(input, r).map((x) => x.id)).toEqual(["dev", "export", "reload"]);
  });
  it("clears the rebuilt package, and then the tested and the final state are the same", () => {
    const input = { ...first, ...s, release: read(SAMPLE.rebuilt), settings: settingsFile(first.release, first.settings, { mg_SecondApprovalLimit: "25000" }) };
    input.decisions = settleCarried(input);
    const r = rehearse(input);
    expect(r.outcome).toBe("ready");
    for (const [key, c] of input.release.components) expect(r.after.get(key), key).toEqual(c.facts);
    const steps = plan(input, r);
    expect(steps.map((x) => x.id)).toEqual(["backup", "import", "layers", "copy", "apply", "check"]);
    expect(steps[1].command).toBe("pac solution import --path MemberGrants_2_4_1_0_managed.zip --import-as-holding --activate-plugins --async --settings-file deployment-settings.json");
  });
  it("without the limit filled in it stays open", () => {
    const input = { ...first, ...s, release: read(SAMPLE.rebuilt) };
    input.decisions = settleCarried(input);
    expect(rehearse(input).outcome).toBe("unsafe");
  });
  it("letting the release win on the role is allowed, and the loss is still listed", () => {
    const r = rehearse(base({ decisions: { [ROLE]: "release" } }));
    expect(get(r, ROLE)).toMatchObject({ status: "planned" });
    expect(get(r, ROLE).lost).toHaveLength(1);
  });
  it("letting the release win on a clash is not a way out while rows use the value", () => {
    expect(get(rehearse(base({ decisions: { [STATUS]: "release" } })), STATUS).status).toBe("open");
    expect(get(rehearse(base({ decisions: { [STATUS]: "release" }, counts: { "msnfp_disbursement.mg_paymentstatus=913610004": 0 } })), STATUS).status).toBe("planned");
  });
});

describe("imports that fail", () => {
  const blockers = (over: Partial<Input>) => rehearse(base(over)).blockers.map((b) => b.id);
  it("unmanaged, older, or another solution", () => {
    expect(blockers({ release: read(edit(SAMPLE.release, "<Managed>1", "<Managed>0", "solution.xml")) })).toEqual(["unmanaged"]);
    expect(blockers({ release: read(SAMPLE.installed) })).toEqual(["version"]);
    expect(blockers({ release: read(edit(SAMPLE.release, "2.4.0.0", "2.10.0.0", "solution.xml")), installed: read(edit(SAMPLE.installed, "2.3.0.0", "2.9.0.0", "solution.xml")) })).toEqual([]);
    expect(blockers({ installed: read(SAMPLE.reporting) })).toContain("name");
  });
  it("the same column name with another type", () => {
    const snapshot = read(edit(SAMPLE.snapshot, /(<Type>)nvarchar(<\/Type>\s*<Name>mg_auditnote)/, "$1memo$2"));
    expect(blockers({ release: read(SAMPLE.rebuilt), snapshot })).toEqual(["type"]);
  });
  it("a required solution that production does not have, or one that only exists unmanaged in Dev", () => {
    const need = (s: string) => read(edit(SAMPLE.release, "<MissingDependencies />",
      `<MissingDependencies><MissingDependency><Required type="1" schemaName="mg_board" displayName="Board" solution="${s}" /><Dependent type="26" displayName="Board view" /></MissingDependency></MissingDependencies>`, "solution.xml"));
    expect(blockers({ release: need("GrantReporting (1.4.0.0)") })).toEqual(["requires"]);
    expect(blockers({ release: need("GrantReporting (1.4.0.0)"), others: [read(SAMPLE.reporting)], action: "update" })).toEqual([]);
    expect(blockers({ release: need("GrantReporting (1.5.0.0)"), others: [read(SAMPLE.reporting)], action: "update" })).toEqual(["requires"]);
    expect(blockers({ release: need("Active") })).toEqual(["requires"]);
  });
});

describe("other shapes of production", () => {
  it("a first install without layers is ready once the settings are filled", () => {
    const r = rehearse(base({ installed: null, snapshot: null, settings: settingsFile(base().release, null, { mg_SecondApprovalLimit: "1", mg_approvals: "abc" }) }));
    expect(r.outcome).toBe("ready");
  });
  it("another managed solution on top hides the release, with or without overwrite", () => {
    const top = read(edit({ ...SAMPLE.installed }, "<UniqueName>MemberGrants", "<UniqueName>GrantExtras", "solution.xml"));
    for (const overwrite of [false, true]) {
      const r = rehearse(base({ snapshot: null, others: [top], overwrite, action: "update" }));
      expect(get(r, VIEW)).toMatchObject({ kind: "above", status: "open" });
    }
  });
  it("a component that was put in the snapshot without having a layer can be taken out", () => {
    const r = rehearse(base({ decisions: { [FLOW]: "nolayer" } }));
    expect(r.after.get(FLOW)).toEqual(base().release.components.get(FLOW)!.facts);
    expect(r.findings.some((f) => f.key === FLOW && f.status === "open")).toBe(false);
  });
  it("a production change the release does not touch is kept and only noted", () => {
    const installed = read(edit(SAMPLE.release, "2.4.0.0", "2.3.9.0", "solution.xml"));
    const r = rehearse(base({ installed, snapshot: read(edit(SAMPLE.release, '<cell name="mg_approver" width="150" />', "")) }));
    expect(get(r, VIEW)).toMatchObject({ status: "note", hidden: [] });
  });
});

describe("reading files", () => {
  it("round-trips through a real zip", () => {
    const back = readZip(packZip(SAMPLE.release));
    expect(back).toEqual(SAMPLE.release);
    expect(read(back).components.size).toBe(read(SAMPLE.release).components.size);
  });
  it("reads a zip whose files sit in one folder", () => {
    const nested = Object.fromEntries(Object.entries(SAMPLE.release).map(([k, v]) => [`out/${k}`, v]));
    expect(read(readZip(packZip(nested))).version).toBe("2.4.0.0");
  });
  it("says what is wrong with a file it cannot use", () => {
    expect(() => readZip(new TextEncoder().encode("hello"))).toThrow(/not a zip/);
    expect(() => read({ "a.txt": "x" })).toThrow(/solution\.xml/);
    expect(() => read({ ...SAMPLE.release, "customizations.xml": "<a><b></a>" })).toThrow(/customizations\.xml/);
    expect(() => read({ "solution.xml": SAMPLE.release["solution.xml"], "customizations.xml": "<html/>" })).toThrow(/customizations\.xml/);
    expect(() => read({ ...SAMPLE.release, [Object.keys(SAMPLE.release).find((k) => k.startsWith("Workflows"))!]: "{" })).toThrow(/Award approval routing/);
  });
  it("counts the component types it does not compare", () => {
    const p = read(edit(SAMPLE.release, "<RootComponents>", '<RootComponents><RootComponent type="61" schemaName="mg_/award.js" behavior="0" />', "solution.xml"));
    expect(p.unread).toEqual([{ name: "Web resource", count: 1 }]);
  });
  it("treats a cell marked as removed in a managed form as gone", () => {
    const p = read(edit(SAMPLE.installed, '<cell id="{cell-mg_paidon}">', '<cell id="{cell-mg_paidon}" solutionaction="Removed">'));
    expect(p.components.get(FORM)!.facts["award|field|mg_paidon"]).toBeUndefined();
  });
});

it("fills the settings file without losing what was in it", () => {
  const s = settingsFile(base().release, base().settings, { mg_SecondApprovalLimit: "25000" });
  expect(s.EnvironmentVariables).toEqual([{ SchemaName: "mg_SecondApprovalLimit", Value: "25000" }]);
  expect(s.ConnectionReferences[0].ConnectionId).toMatch(/^4c1e/);
});

describe("role changes in both directions", () => {
  const taken = read(edit(SAMPLE.snapshot, /\s*<RolePrivilege name="prvAppendmsnfp_disbursement" level="Global" \/>\s*<RolePrivilege name="prvWritemsnfp_disbursement" level="Global" \/>/, ""));
  it("a privilege production took away comes back, which is not a loss", () => {
    const f = get(rehearse(base({ snapshot: taken })), ROLE);
    expect(f.lost.map((c) => c.fact)).toEqual(["privilege|prvAppendmsnfp_disbursement"]);
    expect(headline(f)).toBe("People get back a permission production took away");
  });
  it("a raised level is lost, a lowered one comes back, and both together are said as both", () => {
    const level = (l: string) => read(edit(SAMPLE.snapshot, 'name="prvWritemsnfp_disbursement" level="Global"', `name="prvReadmsnfp_report" level="${l}"`));
    const release = read(edit(SAMPLE.release, 'name="prvReadmsnfp_report" level="Global"', 'name="prvReadmsnfp_report" level="Local"'));
    expect(headline(get(rehearse(base({ release, snapshot: level("Global") })), ROLE))).toBe("People lose a permission they have today");
    expect(headline(get(rehearse(base({ release, snapshot: level("Basic") })), ROLE))).toBe("People get back a permission production took away");
    const both = read(edit(SAMPLE.snapshot, 'name="prvAppendmsnfp_disbursement" level="Global"', 'name="prvAppendmsnfp_disbursement" level="Basic"'));
    expect(headline(get(rehearse(base({ snapshot: both })), ROLE))).toBe("Production's own permission changes are undone");
  });
});

it("asks for a count for each option value that is in doubt, so none stays unknown", () => {
  const snapshot = read(edit(SAMPLE.snapshot, 'description="Failed"', 'description="Bounced"'));
  const keys = ["msnfp_disbursement.mg_paymentstatus=913610003", "msnfp_disbursement.mg_paymentstatus=913610004"];
  expect(get(rehearse(base({ snapshot })), STATUS).rows).toBeUndefined();
  expect(get(rehearse(base({ snapshot })), STATUS).countKeys).toEqual(expect.arrayContaining(keys));
  const f = get(rehearse(base({ snapshot, counts: { ...SAMPLE.counts, [keys[0]]: 5 } })), STATUS);
  expect(f.rows).toBe(28);
});

describe("settings", () => {
  const LIMIT = "variable:mg_SecondApprovalLimit";
  const withValue = (v: string) => rehearse(base({ settings: settingsFile(base().release, base().settings, { mg_SecondApprovalLimit: v }) }));
  it("a number variable with text in it stays open", () => {
    for (const bad of ["abc", "25,000", " "]) expect(get(withValue(bad), LIMIT).status, bad).toBe("open");
  });
  it("a value that was typed in stays on the list, so it can be corrected", () => {
    expect(get(withValue("25000"), LIMIT)).toMatchObject({ status: "planned", value: "25000" });
  });
  it("a settings file with broken entries is refused with a sentence", () => {
    for (const bad of ['{"EnvironmentVariables":[null],"ConnectionReferences":[]}', '{"EnvironmentVariables":[],"ConnectionReferences":[3]}', '{"EnvironmentVariables":[{"SchemaName":"a","Value":5}],"ConnectionReferences":[]}', "null", "[]"])
      expect(() => readSettings(bad), bad).toThrow(/deployment settings file/);
  });
});

describe("what the files cannot tell", () => {
  const need = read(edit(SAMPLE.release, "<MissingDependencies />",
    '<MissingDependencies><MissingDependency><Required type="1" schemaName="x" displayName="Award" solution="GrantsBase (3.1.0.0)" /><Dependent type="26" displayName="Award view" /></MissingDependency></MissingDependencies>', "solution.xml"));
  it("a required solution whose file cannot be exported can be confirmed by hand", () => {
    const r = rehearse(base({ release: need }));
    expect(r.blockers).toMatchObject([{ id: "requires", solution: "GrantsBase (3.1.0.0)" }]);
    expect(rehearse(base({ release: need, present: ["GrantsBase (3.1.0.0)"] })).blockers).toEqual([]);
  });
  it("a clean result still names what was not compared, on the page and in the plan", () => {
    const release = read(edit(SAMPLE.release, "<RootComponents>", '<RootComponents><RootComponent type="61" schemaName="mg_/award.js" behavior="0" />', "solution.xml"));
    const input = base({ release, installed: null, snapshot: null, settings: settingsFile(release, null, { mg_SecondApprovalLimit: "1", mg_approvals: "abc" }) });
    expect(rehearse(input).outcome).toBe("ready");
    expect(notCompared(input)).toEqual(["Web resource (1)"]);
    expect(runbook(input, rehearse(input))).toContain("Web resource (1)");
  });
  it("a form that another managed solution also changes is named as not compared", () => {
    const top = read(edit(SAMPLE.installed, "<UniqueName>MemberGrants", "<UniqueName>GrantExtras", "solution.xml"));
    expect(notCompared(base({ others: [top] }))).toEqual(['Form "Award: grants officer", also changed by Member Grants 2.3.0.0']);
    expect(notCompared(base())).toEqual([]);
  });
});

describe("a verdict that says no more than the files show", () => {
  it("names the missing snapshot, because layers in production are then unknown", () => {
    const input = base({ snapshot: null, action: "stage", settings: settingsFile(base().release, base().settings, { mg_SecondApprovalLimit: "25000" }) });
    expect(rehearse(input).outcome).toBe("ready");
    expect(notCompared(input)).toEqual(["changes made in production, because no snapshot is open"]);
  });
  it("tells a failed import from a staged one whose upgrade cannot be applied", () => {
    const others = [read(SAMPLE.reporting)];
    expect(failure(rehearse(base({ others })), "upgrade")).toBe("The import fails");
    expect(failure(rehearse(base({ others, action: "stage" })), "stage")).toBe("The import goes in, but the upgrade cannot be applied");
    expect(failure(rehearse(base({ others, action: "stage", release: read(SAMPLE.installed) })), "stage")).toBe("The import fails");
  });
  it("says where the XML is broken in one sentence", () => {
    let said = "";
    try { read(edit(SAMPLE.release, "</ImportExportXml>", "")); } catch (e) { said = (e as Error).message; }
    expect(said).toMatch(/^customizations\.xml is not well-formed XML/);
    expect(xmlFault("This page contains the following errors:error on line 7 at column 4: Premature end of data in tag a line 1 Below is a rendering of the page up to the first error."))
      .toBe(" Line 7, column 4: Premature end of data in tag a line 1.");
  });
});
