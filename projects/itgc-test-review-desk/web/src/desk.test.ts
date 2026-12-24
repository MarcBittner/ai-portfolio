import { describe, expect, it } from "vitest";
import { type Desk, act, fresh, restore, resultOf, serialise, stageOf, statusNote } from "./desk";

const wp = (d: Desk, ref: string) => d.papers.find((p) => p.paper.ref === ref)!;
const res = (d: Desk, ref: string) => resultOf(d, wp(d, ref));
const id = (d: Desk, ref: string) => wp(d, ref).paper.id;

describe("the sample engagement", () => {
  const d = fresh();
  it("has six tests marked effective and only one that holds", () => {
    expect(d.papers.every((p) => p.paper.conclusion === "effective")).toBe(true);
    expect(d.papers.map((p) => [p.paper.ref, resultOf(d, p).outcome])).toEqual([
      ["CM-02", "unproven"], ["AC-03", "not-effective"], ["AC-01", "expand"], ["AC-05", "not-effective"], ["AC-07", "unproven"], ["CM-06", "effective"]]);
  });
  it("shows the seven releases with no ticket", () => {
    expect(res(d, "CM-02").points[0]).toMatchObject({ code: "list-incomplete" });
    expect(res(d, "CM-02").points[0].items).toHaveLength(7);
    expect(res(d, "CM-02").population).toBe(137);
  });
});

it("asks AC-01 for 34 tests in total", () => {
  // 212 grants, 22 bad would be too many. P(at most 1 found) is 0.109 at 33 tested and 0.098 at 34.
  expect(res(fresh(), "AC-01").expandTo).toBe(34);
});

describe("return, revise, sign", () => {
  it("turns a passed test into a failed one once the missing releases are tested", () => {
    let d = fresh();
    const i = id(d, "CM-02");
    expect(() => act(d, { type: "sign", id: i })).toThrow(/open/);
    expect(() => act(d, { type: "revise", id: i })).toThrow(/Return/);
    d = act(d, { type: "return", id: i });
    expect(stageOf(d, wp(d, "CM-02"))).toBe("returned");
    expect(() => act(d, { type: "sign", id: i })).toThrow();
    d = act(d, { type: "revise", id: i });
    expect(res(d, "CM-02")).toMatchObject({ outcome: "not-effective", exceptions: 3, tested: 27, canSign: true });
    d = act(d, { type: "sign", id: i });
    expect(stageOf(d, wp(d, "CM-02"))).toBe("signed");
  });
  it("every returned sample test can be signed after its revision", () => {
    let d = fresh();
    for (const ref of ["CM-02", "AC-03", "AC-01", "AC-05", "AC-07"]) {
      d = act(act(act(d, { type: "return", id: id(d, ref) }), { type: "revise", id: id(d, ref) }), { type: "sign", id: id(d, ref) });
    }
    expect(d.papers.map((p) => p.signed?.conclusion ?? null)).toEqual(["ineffective", "ineffective", "effective", "ineffective", "effective", null]);
  });
  it("lapses a sign-off when the files or the sampling policy change afterwards", () => {
    let d = fresh();
    const i = id(d, "CM-06");
    d = act(d, { type: "sign", id: i });
    expect(stageOf(d, wp(d, "CM-06"))).toBe("signed");
    const edited = act(d, { type: "files", id: i, files: { evidence: wp(d, "CM-06").paper.files.evidence + " " } });
    expect(stageOf(edited, wp(edited, "CM-06"))).toBe("lapsed");
    const stricter = act(d, { type: "settings", settings: { ...d.settings, sizes: { ...d.settings.sizes, weekly: [12, 15] } } });
    expect(stageOf(stricter, wp(stricter, "CM-06"))).toBe("lapsed");
    expect(res(stricter, "CM-06").canSign).toBe(false);
  });
  it("wants a real reason to accept a point and refuses a fact", () => {
    const d = fresh();
    expect(() => act(d, { type: "accept", id: id(d, "CM-02"), code: "list-incomplete", reason: "ok" })).toThrow(/reason/);
    expect(() => act(d, { type: "accept", id: id(d, "AC-03"), code: "missed", reason: "The client says it is fine" })).toThrow();
  });
});

describe("the status note", () => {
  it("says an effective interim test still needs a roll-forward, and drops that once the period reaches year end", () => {
    const d = fresh();
    expect(statusNote(d)).toContain("Tested up to 30 Sep 2026. The time to 31 Dec 2026 still needs a roll-forward.");
    expect(statusNote({ ...d, yearEnd: "2026-09-30", today: "2026-09-30" })).not.toContain("roll-forward");
  });
});

describe("what survives a reload", () => {
  it("restores the desk but never writes a visitor's own files", () => {
    let d = act(fresh(), { type: "own", program: "leavers" });
    expect(d.papers).toHaveLength(7);
    d = act(d, { type: "sign", id: id(d, "CM-06") });
    const back = restore(serialise(d));
    expect(back.papers).toHaveLength(6);
    expect(stageOf(back, wp(back, "CM-06"))).toBe("signed");
  });
  it("starts from the sample when the saved copy is damaged", () => {
    for (const bad of [null, "", "{", "[]", '{"v":1,"papers":[{}]}', '{"v":1,"papers":[{"paper":null}],"settings":{}}']) expect(restore(bad)).toEqual(fresh());
  });
});
