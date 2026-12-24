import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { Detail } from "./Detail";
import { Sandbox } from "./Sandbox";
import type { Comparison, State, ToolRow } from "./types";
import { agreement, missing, predicted, skippedCell, tone, TOUR, ignoredLine, measuredLine } from "./view";

const tool: ToolRow = {
  name: "close_it", description: "", table: "incident", operation: "update", verdict: "needs a gate", why: "It can skip a rule",
  skipped: [{ field: "note", label: "Note", form: "mandatory", rule: "Notes when closed", kind: "UI policy", when: "yes",
    condition: "state is 7", agent: "The tool may leave it out", notes: [], view: "" }],
  covered: [], limits: [], effects: [], sets_off: [], definition: {}, gate: {},
  unread: [{ what: "Helper", why: "it is not in the export", rule: "r", script: "r", line: 3, code: "new Helper()", blocking: true }],
};
const same: Comparison = { rows: [{ kind: "email", what: "e-mails", predicted: 3, at_most: 3, happened: 3 }], surprises: [],
  excused: [], not_seen: [], unread: [], errors: [], changed: [], ms: 1, reads: 1 };

describe("the comparison", () => {
  it("never calls a run proven when something was unread or not predicted", () => {
    expect(agreement(same).ok).toBe(true);
    expect(agreement({ ...same, unread: tool.unread }).ok).toBe(false);
    expect(agreement({ ...same, excused: [{ kind: "email", rule: "r" }] }).ok).toBe(false);
    expect(agreement({ ...same, surprises: [{ kind: "email", rule: "r" }] }).text).toContain("not predicted");
  });
  it("shows a range when an effect is only possible", () => {
    expect(predicted({ kind: "email", what: "", predicted: 0, at_most: 2, happened: 1 })).toBe("0 to 2");
  });
});

describe("the report", () => {
  it("treats a verdict it does not know as a stop", () => {
    expect([tone("ready"), tone("needs a gate"), tone("something new")]).toEqual(["ok", "gate", "stop"]);
  });
  it("shows what could not be read before everything else", () => {
    const html = renderToStaticMarkup(<Detail tool={tool} policies={[]} onScript={() => {}} busy={false} />);
    expect(html.indexOf("Could not read")).toBeLessThan(html.indexOf("A person on the form"));
    expect(html).toContain("Paste the script of Helper");
    expect(html).toContain("Rule skipped");
    expect(skippedCell(tool)).toBe("Note (mandatory)");
  });
  it("asks only for scripts that are missing", () => {
    const report = { tools: [tool, { ...tool, unread: [{ ...tool.unread[0], what: "a table name", why: "built at run time" }] }] };
    expect(missing(report as never)).toEqual(["Helper"]);
  });
});

describe("the sandbox", () => {
  const state = { now: "", outbox: [], comparison: same, approvals: [
    { id: "a", tool: "resolve_incident", summary: "This closes 3 tickets", status: "waiting", note: "", people: 3 },
    { id: "b", tool: "resolve_incident", summary: "This closes 2 tickets", status: "void", note: "", people: 2 }],
    run: { tool: "resolve_incident", task: "", gated: true, status: "waiting", steps: [], acting: { kind: "script", label: "A script acts" } },
  } as unknown as State;
  const html = (tool: string) => renderToStaticMarkup(<Sandbox tool={tool} tasks={["t"]} task={0} setTask={() => {}} gated setGated={() => {}}
    state={state} acting="someone" busy={false} act={() => {}} />);
  it("offers a decision only on a request that still waits, and says who acts", () => {
    expect(html("resolve_incident")).toContain("closes 3 tickets");
    expect(html("resolve_incident")).not.toContain("closes 2 tickets");
    expect(html("resolve_incident")).toContain("A script acts");
  });
  it("does not show the run of another tool", () => {
    expect(html("order_laptop")).not.toContain("Predicted");
  });
});

it("the tour has seven steps and opens the tool it speaks about", () => {
  expect(TOUR).toHaveLength(7);
  expect(TOUR.filter((s) => s.tool).every((s) => s.text.length > 20)).toBe(true);
});

describe("the line about the check", () => {
  it("claims no share when there was no script to read", () => {
    expect(measuredLine({ records: 1, scripts: 0, understood: 0, share: 100, ms: 1 })).not.toContain("%");
  });
  it("names what in the export was not read", () => {
    expect(ignoredLine([{ what: "sys_ui_page", count: 2 }])).toBe("sys_ui_page (2)");
  });
});
