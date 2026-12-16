import { START_HINT, fundSwitchReset, sourceAfterNav, tabHint } from "@/lib/hints";

describe("tenant switch leaves nothing of the other fund on screen", () => {
  test("the source panel is cleared and the step hint is replaced", () => {
    const r = fundSwitchReset<{ title: string }>("fund-b");
    expect(r.src).toBeNull();
    expect(r.err).toBe("");
    expect(r.look).toContain("Fund B");
    expect(r.look).not.toContain("step 1");
  });
});

describe("tab hints", () => {
  test("no tab keeps the step 1 start hint", () => {
    for (const t of ["search", "profile", "crm", "audit"] as const) {
      const h = tabHint(t, "fund-a");
      expect(h).not.toBe(START_HINT);
      expect(h).not.toContain("Press step 1");
    }
  });
  test("crm and audit name the active fund", () => {
    expect(tabHint("crm", "fund-b")).toContain("Fund B");
    expect(tabHint("audit", "fund-a")).toContain("Fund A");
  });
});

describe("the source panel follows the view", () => {
  const open = { title: "Marrow Labs website" };
  test("opening another company clears the open source", () => {
    expect(sourceAfterNav(open, { type: "company" })).toBeNull();
  });
  test("switching tab clears it, staying on the tab keeps it", () => {
    expect(sourceAfterNav(open, { type: "tab", from: "search", to: "crm" })).toBeNull();
    expect(sourceAfterNav(open, { type: "tab", from: "crm", to: "crm" })).toBe(open);
  });
});
