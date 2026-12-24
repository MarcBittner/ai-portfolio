import { describe, expect, it } from "vitest";
import { applyEdit, EditError, type Edit } from "../src/shared/edits";
import type { State } from "../src/shared/model";
import { PARTNERS } from "../src/shared/partners";
import { consequences, diffFacts, planFor, proofOf } from "../src/shared/plan";
import { sampleState } from "../src/shared/sample";

const harbor = PARTNERS.harbor;
/** The sample with every open task done: Ines, Tomas and Dele checked, everything signed. */
const allDone = (): State => {
  const s = sampleState(harbor);
  const proofs = [...s.proofs];
  for (const t of planFor(s, harbor).tasks) if (t.status !== "done") proofs.push(proofOf(t, "2026-01-01T00:00:00Z", "ref"));
  return { ...s, proofs };
};
const id = (s: State, name: string) => s.app.parties.find((p) => p.name === name)!.id;
const after = (s: State, edit: Edit) => consequences(s, applyEdit(s.app, edit), harbor);
const ids = (l: { id: string }[]) => l.map((x) => x.id).sort();

describe("the sample", () => {
  it("shows the owner a flat form misses and keeps everything the change did not touch", () => {
    const s = sampleState(harbor);
    const tomas = id(s, "Tomas Reyd");
    const plan = planFor(s, harbor);
    expect(plan.tasks.filter((t) => t.status !== "done").map((t) => [t.id, t.status])).toEqual([
      [`identity:${tomas}`, "todo"],
      ["certificate", "reopened"],
    ]);
    expect(plan.tasks.filter((t) => t.status === "done")).toHaveLength(6);
    expect(plan.issues).toEqual([]);
    expect(plan.ready).toBe(false);
    expect(plan.tasks.find((t) => t.id === "certificate")!.changes).toEqual(["Owner Tomas Reyd added"]);
  });
});

describe("what a change reopens, worked out by hand", () => {
  const s = allDone();
  const [ines, tomas, dele] = ["Ines Falk", "Tomas Reyd", "Dele Marsh"].map((n) => id(s, n));
  const person = (pid: string, set: object): Edit => ({ kind: "person", id: pid, set, was: {} });
  const cases: [string, Edit, string[]][] = [
    ["an owner's email", person(ines, { email: "new@example.com" }), []],
    ["an owner's address", person(tomas, { address: "9 New Road" }), ["certificate", `identity:${tomas}`]],
    ["the control person's address", person(ines, { address: "9 New Road" }), ["certificate", `identity:${ines}`]],
    ["a signer's title", person(dele, { title: "Treasurer" }), ["resolution"]],
    ["a signer's address", person(dele, { address: "9 New Road" }), [`identity:${dele}`]],
    ["a signer's legal name", person(dele, { name: "Dele Marsh-Cole" }), [`agreement:${dele}`, `identity:${dele}`, "resolution"]],
    ["the business legal name", { kind: "business", set: { legalName: "Larkfield Labs LLC" }, was: {} },
      [`agreement:${ines}`, `agreement:${dele}`, "business", "certificate", "resolution"]],
    ["the tax number", { kind: "business", set: { ein: "00-7654321" }, was: {} }, ["business"]],
  ];
  it.each(cases)("%s", (_name, edit, expected) => {
    const c = after(s, edit);
    expect(ids(c.reopened)).toEqual(expected);
    expect(c.added).toEqual([]);
    expect(c.kept).toHaveLength(planFor(s, harbor).tasks.length - expected.length);
  });

  it("a bigger share for someone already on the certificate reopens nothing", () => {
    const rows = s.app.holdings.filter((h) => h.of === "business").map((h) => ({ owner: h.owner, bps: h.owner === tomas ? 2600 : h.owner === ines ? 3800 : h.bps }));
    const c = after(s, { kind: "holdings", of: "business", rows, spread: false, was: null });
    expect([c.added, c.reopened, c.dropped]).toEqual([[], [], []]);
  });

  it("a new signer needs a check and an agreement, and reopens only the signer list", () => {
    const c = after(s, person(id(s, "Priya Vance"), { signer: true }));
    const priya = id(s, "Priya Vance");
    expect(ids(c.added)).toEqual([`agreement:${priya}`, `identity:${priya}`]);
    expect(ids(c.reopened)).toEqual(["resolution"]);
  });

  it("changing the control person reopens what that person signed", () => {
    const c = after(s, person(dele, { control: true }));
    expect(ids(c.reopened)).toEqual(["certificate", "resolution"]);
  });

  it("a nonprofit has no owner check: Tomas drops out", () => {
    const c = after(s, { kind: "business", set: { type: "Nonprofit" }, was: {} });
    expect(ids(c.dropped)).toEqual([`identity:${tomas}`]);
  });

  it("undoing a change brings the earlier proofs back", () => {
    const changed = { ...s, app: applyEdit(s.app, person(tomas, { address: "9 New Road" })) };
    expect(planFor(changed, harbor).ready).toBe(false);
    const old = s.app.parties.find((p) => p.id === tomas)!.address;
    const back = consequences(changed, applyEdit(changed.app, person(tomas, { address: old })), harbor);
    expect(ids(back.restored)).toEqual(["certificate", `identity:${tomas}`]);
    expect(planFor({ ...changed, app: applyEdit(changed.app, person(tomas, { address: old })) }, harbor).ready).toBe(true);
  });
});

describe("what blocks submitting", () => {
  const s = allDone();
  it("no signer, no control person", () => {
    let a = s.app;
    for (const n of ["Ines Falk", "Dele Marsh"]) a = applyEdit(a, { kind: "person", id: id(s, n), set: { signer: false, control: false }, was: {} });
    const p = planFor({ ...s, app: a }, harbor);
    expect(p.issues.map((i) => i.code).sort()).toEqual(["no-control", "no-signer"]);
    expect(p.ready).toBe(false);
  });
  it("an owner with no details cannot be checked yet, and says which are missing", () => {
    const strict = PARTNERS.slate;
    const t = planFor(s, strict).tasks.find((x) => x.id === `identity:${id(s, "Ben Achter")}`)!;
    expect(t.missing).toEqual(["date of birth", "last four of tax ID", "home address"]);
  });
  it("a signer under 18", () => {
    const a = applyEdit(s.app, { kind: "person", id: id(s, "Dele Marsh"), set: { dob: "2015-01-01" }, was: {} });
    expect(planFor({ ...s, app: a }, harbor).issues.map((i) => i.code)).toEqual(["under-age"]);
  });
});

describe("edits", () => {
  const s = sampleState(harbor);
  const tomas = id(s, "Tomas Reyd");
  const refuse = (e: Edit) => {
    try {
      applyEdit(s.app, e);
    } catch (x) {
      if (x instanceof EditError) return x;
    }
    throw new Error("was not refused");
  };
  const holdings = (of: string, rows: { owner?: string; name?: string; kind?: "person" | "company"; bps: number }[]): Edit => ({ kind: "holdings", of, rows, spread: false, was: null });

  it("refuses more than 100%, the same owner twice, a zero share and a loop", () => {
    const north = id(s, "Northlight Holdings");
    expect(refuse(holdings("business", [{ owner: tomas, bps: 6000 }, { owner: north, bps: 4001 }])).message).toContain("100.01%");
    expect(refuse(holdings("business", [{ owner: tomas, bps: 10 }, { owner: tomas, bps: 10 }])).message).toContain("twice");
    expect(refuse(holdings("business", [{ owner: tomas, bps: 0 }])).message).toContain("above 0%");
    expect(refuse(holdings(north, [{ owner: north, bps: 10 }])).message).toContain("own each other");
  });
  it("does not make a second Tomas Reyd", () => {
    expect(refuse(holdings("business", [{ name: "tomas  reyd", kind: "person", bps: 10 }])).message).toContain("already");
  });
  it("merges edits to different fields and refuses to overwrite the same one", () => {
    const seen = s.app.parties.find((p) => p.id === tomas)!;
    const theirs = applyEdit(s.app, { kind: "person", id: tomas, set: { address: "1 Theirs" }, was: { address: seen.address } });
    const mine = applyEdit(theirs, { kind: "person", id: tomas, set: { email: "a@example.com" }, was: { email: seen.email } });
    expect(mine.parties.find((p) => p.id === tomas)).toMatchObject({ address: "1 Theirs", email: "a@example.com" });
    try {
      applyEdit(theirs, { kind: "person", id: tomas, set: { address: "2 Mine" }, was: { address: seen.address } });
      expect.unreachable();
    } catch (x) {
      expect((x as EditError).conflicts).toEqual([{ field: "address", label: "Home address", theirs: "1 Theirs", yours: "2 Mine" }]);
    }
  });
});

it("says in words how two versions of a document differ", () => {
  const f = (key: string, value: string, label = "Address", group?: { id: string; label: string }) => ({ key, label, value, group });
  const g = { id: "o:1", label: "Owner Ana" };
  expect(diffFacts([f("a", "x"), f("b", "1", "Name", g)], [f("a", "y"), f("b", "1", "Name", g)])).toEqual(['Address: "x" is now "y"']);
  expect(diffFacts([f("b", "1", "Name", g), f("c", "2", "Born", g)], [])).toEqual(["Owner Ana removed"]);
});

describe("the preview of an edit that blocks submitting", () => {
  const partner = PARTNERS.harbor;
  const s = sampleState(partner);
  const after = (edit: Edit) => applyEdit(s.app, edit);
  // Ines 10 + Northlight 30 + Tomas 24 + Ben 6 + Quill 30 = 100, and nobody behind Quill is named.
  const quill = after({
    kind: "holdings", of: "business", spread: false, was: null,
    rows: [{ owner: "p1", bps: 1000 }, { owner: "p5", bps: 3000 }, { owner: "p2", bps: 2400 }, { owner: "p3", bps: 600 }, { name: "Quill Partners", kind: "company", bps: 3000 }],
  });
  it("says that a large holder's owners are not named", () => {
    expect(consequences(s, quill, partner).blocks).toEqual([expect.stringContaining("30% of the business sits with owners of Quill Partners who are not named")]);
  });
  it("does not let anyone certify the owners while some are unknown", () => {
    expect(planFor({ ...s, app: quill }, partner).tasks.find((t) => t.id === "certificate")!.missing).toEqual(["the owners of Quill Partners"]);
  });
  it("says that the last signer and the control person are gone", () => {
    const one = { ...s, app: after({ kind: "person", id: "p4", set: { signer: false }, was: {} }) };
    const none = applyEdit(one.app, { kind: "person", id: "p1", set: { signer: false, control: false }, was: {} });
    expect(consequences(one, none, partner).blocks).toHaveLength(2);
    // A block that was there before is not news.
    expect(consequences({ ...one, app: none }, none, partner).blocks).toEqual([]);
  });
});
