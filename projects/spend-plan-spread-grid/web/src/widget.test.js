import { readFileSync } from "node:fs";
import { beforeEach, describe, expect, it, vi } from "vitest";
import "./widget.js";
import { options } from "./merge.js";

const manifest = JSON.parse(readFileSync("public/widget/spend-plan-grid.json", "utf8"));
const months = (/** @type {Record<number, number>} */ at) => Array.from({ length: 12 }, (_, m) => at[m] ?? 0);
const plan = (over = {}) => ({
  lines: [["<b>A</b>", "p", "travel"], ["<b>A</b>", "p", "contract"]],
  values: [months({ 0: 100, 3: 300 }), months({ 5: 200, 8: 400 })],
  obligated: [months({ 0: 100 }), months({ 5: 190 })],
  committed: [months({}), months({})],
  allotments: { "<b>A</b>": [500, 800, 900, 900] },
  closed: 1,
  ...over,
});
/** @type {any} */
let grid;
const text = (/** @type {string} */ id) => grid.ui[id].textContent;

beforeEach(() => {
  grid = document.createElement("spend-plan-grid");
  document.body.replaceChildren(grid);
  grid.onCustomWidgetAfterUpdate({ planJson: JSON.stringify(plan()) });
});

describe("custom widget contract", () => {
  it("offers everything its manifest declares", () => {
    expect(customElements.get(manifest.webcomponents[0].tag)).toBeDefined();
    for (const name of ["planJson", "entriesJson", "readOnly"]) {
      expect(manifest.properties).toHaveProperty(name);
      expect(name in grid).toBe(true);
    }
    for (const name of Object.keys(manifest.methods)) expect(typeof grid[name]).toBe("function");
    for (const call of ["BeforeUpdate", "AfterUpdate", "Resize", "Destroy"]) expect(typeof grid[`onCustomWidget${call}`]).toBe("function");
  });
  it("runs each manifest method body against the element and fires the declared events", () => {
    const seen = [];
    for (const name of Object.keys(manifest.events)) grid.addEventListener(name, () => seen.push(name));
    const call = (name, ...args) => {
      const m = manifest.methods[name];
      return new Function(...(m.parameters ?? []).map((p) => p.name), m.body).apply(grid, args);
    };
    call("selectCell", "<b>A</b>|p", "FY");
    call("propose", "-100");
    expect(seen).toEqual(["onSelect"]);
    call("applyEntry");
    expect(seen).toEqual(["onSelect", "onDraftChange"]);
    const cells = JSON.parse(call("getChangesJson"));
    expect(cells.reduce((t, c) => t + c[2], 0)).toBe(800);
    call("undo");
    expect(call("getChangesJson")).toBe("[]");
  });
});

describe("entering a total", () => {
  it("previews without storing, and names a total that fits when refused", () => {
    grid.propose("200");
    expect(text("says")).toContain("$290 is the lowest");
    expect(grid.ui.apply.disabled).toBe(true);
    grid.ui.nearest.click();
    expect(grid.ui.entry.value).toBe("290");
    expect(grid.entries).toEqual([]);
    grid.ui.apply.click();
    expect(grid.entries).toHaveLength(1);
  });
  it("shows the damage of a plain spread and still applies the held one", () => {
    grid.propose("-100");
    grid.ui.views.querySelector("[value=plain]").click();
    expect(text("says")).toContain("rewrites 1 cell in closed months");
    expect(grid.ui.body.querySelector(".broken")).not.toBeNull();
    grid.applyEntry();
    expect(grid.draft.values[0]).toBe(100);
    expect(grid.ui.body.querySelector(".broken")).toBeNull();
  });
  it("refuses entries while read only", () => {
    grid.propose("-100");
    grid.readOnly = true;
    expect(grid.applyEntry()).toBe(false);
    expect(grid.ui.entry.disabled).toBe(true);
  });
  it("shows names as text", () => {
    expect(grid.ui.body.querySelector("b")).toBeNull();
    expect(grid.ui.body.textContent).toContain("<b>A</b>");
  });
  it("works from the keyboard", () => {
    const press = (key) => grid.ui.scroll.dispatchEvent(new KeyboardEvent("keydown", { key }));
    press("ArrowDown");
    press("ArrowRight");
    expect(text("where")).toBe("<b>A</b>, Q1");
    press("-");
    expect(grid.ui.entry.value).toBe("-");
  });
  it("draws only the rows in view of 3,000 lines", () => {
    const lines = Array.from({ length: 3000 }, (_, i) => ["A", "p", `c${i}`]);
    const rows = lines.map(() => months({ 5: 10 }));
    grid.expanded = new Set(["", "A", "A\u001fp"]);
    grid.planJson = JSON.stringify(plan({ lines, values: rows, obligated: rows.map(() => months({})), committed: rows.map(() => months({})) }));
    expect(grid.rows).toHaveLength(3003);
    expect(grid.ui.body.querySelectorAll("tr").length).toBeLessThan(40);
  });
});

describe("talking to the server", () => {
  it("does not mix a plan with commitments of another version", async () => {
    const { readPlan } = await import("./server.js");
    let revision = 1;
    vi.stubGlobal("fetch", async (/** @type {string} */ url) =>
      url.endsWith(".xml")
        ? new Response(`<commitments epoch="e" revision="2"/>`)
        : Response.json({ ...plan(), epoch: "e", revision: revision++ }));
    expect((await readPlan("x")).revision).toBe(2);
    revision = 5;
    await expect(readPlan("x")).rejects.toThrow("different versions");
    vi.unstubAllGlobals();
  });
  it("reports a lost answer as unknown, never as failed", async () => {
    const { publish } = await import("./server.js");
    const body = { analyst: "a", note: "", draft: "d", cells: [] };
    for (const answer of [() => Promise.reject(new TypeError("network")), async () => new Response("oops", { status: 503 })]) {
      vi.stubGlobal("fetch", answer);
      expect(await publish("x", grid.plan, body)).toEqual({ kind: "unknown" });
    }
    vi.unstubAllGlobals();
  });
});

it("an entry that no longer fits the newer plan is counted, not dropped", () => {
  const latest = { ...grid.plan, committed: grid.plan.committed.map((c, i) => (i === 3 ? 300 : c)) };
  latest.held = latest.obligated.map((o, i) => o + latest.committed[i]);
  const [again] = options(grid.plan, latest, [{ id: 1, kind: "amount", path: [], period: "M3", op: "set", amount: 200 }]);
  expect(again.refused).toBe(1);
  expect(again.entries).toHaveLength(1);
});
