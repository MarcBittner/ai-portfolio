import { beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import { createWorkspace, editClause, land, requestRedline, reset, revise, setAside, undo, view, exportDocx } from "@/lib/store";
import type { RedlineView, View } from "@/lib/view";
import { testDatabase } from "./database";

let desk: string;
beforeAll(testDatabase);
beforeEach(async () => {
  vi.unstubAllEnvs();
  desk = await createWorkspace();
});

const named = (v: View, title: string): RedlineView => v.redlines.find((r) => r.title === title)!;
const clause = (v: View, number: string) => v.clauses.find((c) => c.number === number)!;
const statuses = (v: View) => Object.fromEntries(v.redlines.map((r) => [r.title, r.verdict?.status ?? r.state]));
const keys = (r: RedlineView) => r.verdict!.findings.map((f) => f.key);

describe("the sample matter", () => {
  it("opens with eight redlines drafted on version 1 and a contract at version 4", async () => {
    const v = await view(desk);
    expect(v.version).toBe(4);
    expect(statuses(v)).toEqual({
      "Interest on late payment": "ready", "Raise the liability cap": "conflict", "Remove the sole remedy": "blocked",
      "Pay from the invoice date": "confirm", "Mutual right to terminate": "confirm", "Refund of prepaid sums": "confirm",
      "Faster outage report": "blocked", "Higher standard of care": "ready",
    });
    expect(named(v, "Interest on late payment").verdict!.moved).toEqual([
      { drafted: "6.2", now: "7.2", means: expect.stringContaining("liability"), wouldHit: expect.stringContaining("does not apply to information that is public") },
    ]);
    expect(named(v, "Raise the liability cap").verdict!.findings[0].since).toBe("Version 4, Colleague: Clause 7.2: liability cap raised to 125%");
  });

  it("can be worked through to the end", async () => {
    let v = await view(desk);
    const go = async (title: string) => {
      const r = named(v, title);
      v = await land(desk, r.id, v.version, keys(r));
    };
    const settle = async (title: string, target?: string) => {
      const r = named(v, title);
      v = await revise(desk, r.id, v.version, { how: "fix", key: r.verdict!.findings.find((f) => f.fix)!.key, target });
    };
    await go("Interest on late payment");
    expect(clause(v, "4.5").text).toContain("the limit in clause 7.2");
    await settle("Raise the liability cap");
    await go("Raise the liability cap");
    expect(clause(v, "7.2").text).toContain("one hundred and fifty per cent (150%)");
    await settle("Remove the sole remedy", clause(v, "3.3").id);
    await go("Remove the sole remedy");
    expect(clause(v, "9.2").text).toBe("Subject to clause 3.3, the remedies in this Agreement are in addition to those given by law.");
    await go("Pay from the invoice date");
    expect(clause(v, "4.2").text).toBe("The Customer shall pay each invoice within forty-five (45) days of the date of the invoice.");
    await settle("Mutual right to terminate");
    await go("Mutual right to terminate");
    expect(clause(v, "8.2").text).toBe("Either party may end this Agreement on ninety (90) days' written notice.");
    await settle("Refund of prepaid sums", "Charges");
    await go("Refund of prepaid sums");
    await settle("Faster outage report");
    await go("Faster outage report");
    expect(clause(v, "3.2").text).toContain("within two (2) Business Days");
    await go("Higher standard of care");
    expect(v.version).toBe(12);
    expect(v.redlines.every((r) => r.state === "landed")).toBe(true);
    expect((await exportDocx(desk)).version).toBe(12);
  });
});

describe("landing is refused", () => {
  it("while anything is open, and nothing is written", async () => {
    const v = await view(desk);
    await expect(land(desk, named(v, "Remove the sole remedy").id, 4, [])).rejects.toMatchObject({ status: 422 });
    const r = named(v, "Pay from the invoice date");
    await expect(land(desk, r.id, 4, [])).rejects.toMatchObject({ status: 422, message: expect.stringContaining("same sentence") });
    await expect(land(desk, r.id, 4, ["sentence-made-up"])).rejects.toMatchObject({ status: 422 });
    expect((await view(desk)).version).toBe(4);
  });

  it("when the contract moved while the reader was looking", async () => {
    const v = await view(desk);
    await editClause(desk, clause(v, "9.1").id, 4, "A notice under this Agreement must be in writing and signed.", "Colleague");
    await expect(land(desk, named(v, "Higher standard of care").id, 4, [])).rejects.toMatchObject({ status: 409 });
    expect((await view(desk)).version).toBe(5);
  });

  it("to one of two people who land at the same moment", async () => {
    const v = await view(desk);
    const ids = ["Higher standard of care", "Interest on late payment"].map((t) => named(v, t).id);
    const got = await Promise.allSettled([land(desk, ids[0], 4, []), land(desk, ids[1], 4, []), land(desk, ids[0], 4, [])]);
    expect(got.filter((g) => g.status === "fulfilled")).toHaveLength(1);
    expect((await view(desk)).version).toBe(5);
  });
});

describe("hand edits", () => {
  it("merge with a colleague's edit elsewhere in the clause, and wait in the queue when they collide", async () => {
    const v = await view(desk);
    const c = clause(v, "4.4");
    const mine = await editClause(desk, c.id, 4, c.text.replace("once a year", "once in each calendar year"), "You");
    expect(mine).toMatchObject({ saved: true });
    const late = await editClause(desk, c.id, 4, c.text.replace("once a year", "every two years"), "Colleague");
    expect(late.saved).toBe(false);
    const waiting = late.view.redlines.find((r) => r.id === late.redlineId)!;
    expect(waiting.verdict!.status).toBe("conflict");
    expect(waiting.verdict!.findings[0].versions).toEqual([{ drafted: "once a year", now: "once in each calendar year", redline: "every two years" }]);
    expect(clause(late.view, "4.4").text).toContain("once in each calendar year");
  });

  it("cannot cite a clause that does not exist", async () => {
    const v = await view(desk);
    const r = await editClause(desk, clause(v, "9.1").id, 4, "Notices follow clause 44.", "You");
    expect(r.saved).toBe(false);
    expect(r.view.version).toBe(4);
  });

  it("drop characters the database cannot store instead of failing", async () => {
    const v = await view(desk);
    const r = await editClause(desk, clause(v, "9.1").id, 4, "Notices\u0000 are \ud800written ⟦dp⟧.", "You");
    expect(clause(r.view, "9.1").text).toBe("Notices are written dp.");
    expect((await requestRedline(desk, "Change 45 days to 60 days in clause 4.2 \u0000\ud800")).view.version).toBe(5);
  });

  it("refuse empty text and unknown clauses", async () => {
    const v = await view(desk);
    await expect(editClause(desk, clause(v, "9.1").id, 4, "  ", "You")).rejects.toMatchObject({ status: 422 });
    await expect(editClause(desk, "nope", 4, "x", "You")).rejects.toMatchObject({ status: 404 });
    await expect(editClause(desk, clause(v, "9.1").id, 99, "x", "You")).rejects.toMatchObject({ status: 409 });
  });
});

describe("undo, dismiss, reset", () => {
  it("undo adds a version and puts the redline back, once", async () => {
    let v = await view(desk);
    const before = v.clauses;
    v = await land(desk, named(v, "Interest on late payment").id, 4, []);
    v = await undo(desk, 5);
    expect(v.version).toBe(6);
    expect(v.clauses).toEqual(before);
    expect(named(v, "Interest on late payment").state).toBe("pending");
    await expect(undo(desk, 6)).rejects.toMatchObject({ status: 409 });
  });

  it("dismissed redlines can be put back but not landed", async () => {
    let v = await view(desk);
    const { id } = named(v, "Faster outage report");
    v = await setAside(desk, id, true);
    expect(statuses(v)["Faster outage report"]).toBe("dismissed");
    await expect(land(desk, id, 4, [])).rejects.toMatchObject({ status: 409 });
    v = await setAside(desk, id, false);
    expect(statuses(v)["Faster outage report"]).toBe("blocked");
  });

  it("one visitor's reset leaves another visitor's matter alone", async () => {
    const other = await createWorkspace();
    const v = await view(other);
    await land(other, named(v, "Higher standard of care").id, 4, []);
    await reset(desk);
    expect((await view(other)).version).toBe(5);
    await expect(land(desk, named(v, "Interest on late payment").id, 4, [])).rejects.toMatchObject({ status: 404 });
  });
});

describe("asking for a redline", () => {
  it("without a model, rules draft the plain ones and say so", async () => {
    vi.stubEnv("LLM_GATEWAY_URL", "");
    const { view: v, redlineId, note } = await requestRedline(desk, "Change 45 days to 60 days in clause 4.2");
    const r = v.redlines.find((x) => x.id === redlineId)!;
    expect(note).toBe("No model is connected.");
    expect(r.draftedBy).toBe("Rules");
    expect(r.verdict!.status).toBe("ready");
    expect(r.verdict!.preview[0].segs).toContainEqual({ t: "ins", s: "sixty (60)" });
    await expect(requestRedline(desk, "Make it fairer")).rejects.toThrow(/No model is connected.*understands/);
  });
});
