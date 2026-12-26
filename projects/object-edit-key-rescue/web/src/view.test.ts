import { describe, expect, it } from "vitest";
import type { Edit, Plan } from "./api";
import { headline, landing, when } from "./view";

const edit = { edited_by: "planner 1", property: "note", value: "x", made_on: { id: "A / 1", label: "pump" }, today: "right", today_on: null, merge: "wrong", merge_on: { id: "B / 1", label: "plate" } } as unknown as Edit;
const base = { verdict: "stop", tried_key: null, edits: [edit], undecided: [], last_edit: "2026-03-05T12:40", totals: { edits: 3, today: { wrong: 1, lost: 0 }, merge: { wrong: 2, lost: 0 }, fates: { move: 2 } } } as unknown as Plan;

describe("headline", () => {
  it("shows one edit that is right today and wrong after the merge", () => {
    const h = headline(base);
    expect(h.text).toContain("2 of 3 edits would show on the wrong object. 1 already does today.");
    expect(h.text).toContain("on A / 1, pump. After the merge it stands on B / 1, plate.");
  });
  it("puts the reason first when a tried key fails", () => {
    expect(headline({ ...base, tried_key: { columns: ["a", "b"], ok: false, why: "Blank.", kept: 0, score: 0 } }).text).toBe("a + b: Blank.");
  });
  it("counts what stays behind", () => {
    expect(headline({ ...base, verdict: "ready" }).text).toContain("1 stays behind");
  });
  it("gives no green light for edits it could not check", () => {
    const h = headline({ ...base, verdict: "fine", totals: { edits: 3, merge: { right: 1, gone: 1, unplaced: 1 } } } as unknown as Plan);
    expect(h.tone).toBe("wait");
    expect(h.title).toBe("1 edit cannot be checked");
    expect(h.text).toContain("1 of 3 edits stays on its object.");
  });
  it("does not promise an object to an edit that has none", () => {
    const h = headline({ ...base, verdict: "decide", undecided: ["due"], totals: { edits: 3, fates: { gone: 1, unplaced: 1 } } } as unknown as Plan);
    expect(h.text).toContain("2 of 3 edits have no object to go to.");
  });
});

describe("words", () => {
  it("says where an edit lands", () => {
    expect(landing(edit, "today")).toBe("the same object");
    expect(landing(edit, "merge")).toBe("B / 1, plate");
    expect(landing({ ...edit, merge: "lost" }, "merge")).toContain("the key is gone");
  });
  it("shortens a time", () => {
    expect(when("2026-03-05T14:00:00+00:00")).toBe("2026-03-05 14:00");
  });
});
