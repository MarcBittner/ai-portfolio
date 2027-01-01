import { describe, expect, it } from "vitest";
import { compare, decide, launchNote } from "../src/engine/decide";
import { SAMPLE_AGREEMENT } from "../src/engine/sample";
import type { Cell, Finding, Report, Role, Status } from "../src/engine/types";

const cell = (table: string, status: Status, role: Role = "visitor"): Cell => ({ table, role, action: "read", scope: "none", status, leaked: 0, blocked: 0, inside: 0, outside: 1, reason: "" });
const finding = (kind: "leak" | "lockout", role: Role, personal: boolean): Finding => ({
  id: "x", table: "learners", role, kind, actions: ["read"], title: "T", why: "W", personal, weight: 1, evidence: { who: "", sql: "", http: "", rows: [], said: "" },
});
const report = (findings: Finding[], cells: Cell[] = [cell("learners", "kept")]): Report => ({ cells, findings, extras: [], questions: [], people: [], skipped: [], requests: 0 });
const ask = (r: Report, live = false, answered: string[] = [], confirmed = true) => decide(r, { ...SAMPLE_AGREEMENT, confirmed }, live, answered).verdict;

describe("the decision", () => {
  it("stops a launch for a leak, holds it for a lockout", () => {
    expect(ask(report([finding("lockout", "staff", false), finding("leak", "educator", false)]))).toBe("stop");
    expect(ask(report([finding("lockout", "staff", true)]))).toBe("hold");
    expect(ask(report([]))).toBe("go");
  });

  it("weighs the same leak differently once real people use the product", () => {
    expect(ask(report([finding("leak", "visitor", true)]), true)).toBe("offline");
    expect(ask(report([finding("leak", "educator", true)]), true)).toBe("offline");
    expect(ask(report([finding("leak", "visitor", false)]), true)).toBe("today");
    expect(ask(report([finding("lockout", "educator", true)]), true)).toBe("stay");
  });

  it("does not pass what nobody has confirmed, tried or read", () => {
    expect(ask(report([]), false, [], false)).toBe("open");
    expect(ask(report([], [cell("learners", "unproven")]))).toBe("open");
    const r = { ...report([]), questions: [{ id: "bucket a", title: "Look", why: "" }] };
    expect(ask(r)).toBe("open");
    expect(ask(r, false, ["bucket a"])).toBe("go");
  });

  it("does not take a repair on a copy for a repair of the real product", () => {
    const built = report([finding("leak", "visitor", true)]);
    const live = decide(report([]), SAMPLE_AGREEMENT, true, [], built);
    expect(live.verdict).toBe("offline");
    expect(live.headline).toBe("The repair holds. Stay offline until it is in");
    const half = decide(report([finding("lockout", "educator", true)]), SAMPLE_AGREEMENT, true, [], built);
    expect(half.verdict).toBe("offline");
    expect(half.headline).toBe("Take it offline. This repair is not finished");
    const draft = decide(report([]), SAMPLE_AGREEMENT, false, [], built);
    expect([draft.verdict, draft.headline]).toEqual(["go", "Ready to ship once this repair is in, as far as the database goes"]);
  });

  it("does not ask for the repair again when the agreement contradicts itself", () => {
    const r = report([{ ...finding("leak", "staff", true), clash: true }]);
    const d = decide(r, SAMPLE_AGREEMENT, false, [], r);
    expect(d.verdict).toBe("stop");
    expect(d.next.join(" ")).toContain("change the agreement");
    expect(d.next.join(" ")).not.toContain("Write the repair");
  });

  it("counts what a repair closed, left open and broke", () => {
    const before = report([], [cell("a", "leak"), cell("b", "leak"), cell("c", "kept"), cell("d", "leak")]);
    const after = report([], [cell("a", "kept"), cell("b", "lockout"), cell("c", "lockout"), cell("d", "leak")]);
    // b swapped a leak for a lockout: the leak is closed and a need is newly broken.
    expect(compare(before, after)).toEqual({ closed: 2, open: 1, broken: 2 });
  });

  it("writes the note from the result", () => {
    const note = launchNote("Pilot", decide(report([finding("leak", "visitor", true)]), SAMPLE_AGREEMENT, false, []), report([finding("leak", "visitor", true)]), SAMPLE_AGREEMENT, null);
    expect(note).toContain("# Pilot: Do not ship");
    expect(note).toContain("- T");
    expect(note).toContain("| learners | nothing | read, add, change, delete: own rows | nothing |");
  });
});
