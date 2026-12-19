import { makeStore } from "./index";
import { brief, draft, ui, walk, WALK_STEPS } from "./slices";

describe("brief slice", () => {
  it("builds lines token by token and records removed claims", () => {
    const s = makeStore();
    s.dispatch(brief.actions.started({ dealId: "D-104", guardrailDemo: false }));
    s.dispatch(brief.actions.lineStarted({ kind: "risk", cites: ["D-104.c1"] }));
    s.dispatch(brief.actions.appended("Champion "));
    s.dispatch(brief.actions.appended("quiet."));
    s.dispatch(brief.actions.finished({ removed: [{ text: "x", reason: "no source" }] }));
    const b = s.getState().brief;
    expect(b.lines).toEqual([{ kind: "risk", cites: ["D-104.c1"], text: "Champion quiet." }]);
    expect(b.status).toBe("done");
    expect(b.removed).toHaveLength(1);
  });

  it("stopping mid-stream keeps what was written", () => {
    const s = makeStore();
    s.dispatch(brief.actions.started({ dealId: "D-104", guardrailDemo: false }));
    s.dispatch(brief.actions.lineStarted({ kind: "header", cites: [] }));
    s.dispatch(brief.actions.appended("Partial"));
    s.dispatch(brief.actions.stopped());
    expect(s.getState().brief.status).toBe("done");
    expect(s.getState().brief.lines[0].text).toBe("Partial");
  });
});

describe("guided walk", () => {
  it("completes steps from the actions that prove them", () => {
    const s = makeStore();
    s.dispatch(brief.actions.finished({ removed: [] }));
    s.dispatch(ui.actions.stageRolledBack({ id: "D-105", message: "no" }));
    s.dispatch(draft.actions.finished([]));
    expect(s.getState().walk.done).toMatchObject({ brief: true, rollback: true, draft: true });
    expect(s.getState().walk.done.practice).toBeUndefined();
    expect(Object.keys(s.getState().walk.done)).toHaveLength(3);
    s.dispatch(walk.actions.reset());
    expect(s.getState().walk.done).toEqual({});
  });

  it("has a route for every step", () => {
    expect(WALK_STEPS).toHaveLength(6);
    for (const w of WALK_STEPS) expect(w.to.startsWith("/")).toBe(true);
  });

  it("remembers progress in session storage", () => {
    const s = makeStore();
    s.dispatch(walk.actions.complete("deal"));
    expect(JSON.parse(sessionStorage.getItem("revfloor.walk") ?? "{}")).toEqual({ deal: true });
    expect(makeStore().getState().walk.done).toEqual({ deal: true });
    s.dispatch(walk.actions.reset());
  });
});

describe("theme", () => {
  it("remembers the chosen mode across visits", () => {
    const s = makeStore();
    const next = s.getState().ui.mode === "dark" ? "light" : "dark";
    s.dispatch(ui.actions.toggleMode());
    expect(localStorage.getItem("revfloor.mode")).toBe(next);
    expect(makeStore().getState().ui.mode).toBe(next);
  });
});
