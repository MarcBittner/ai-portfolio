import { describe, expect, it } from "vitest";
import { audit, budgetRows, contrastRatio, NO_METRICS } from "../core/audit";
import { generateApps } from "../core/apps";
import { parseFromPreview, parseToPreview } from "../core/bridge";
import { diffTrees } from "../core/diff";
import { applyOp } from "../core/ops";
import { plan } from "../core/planner";
import { buildReport } from "../core/report";
import { emptyPage, node, type UiNode } from "../core/schema";
import { count } from "../core/tree";
import { checkProp, validateSubtree, validateTree } from "../core/validate";
import { visibleRange } from "../core/window";

function run(page: UiNode, prompt: string): { page: UiNode; rejected: string[] } {
  const rejected: string[] = [];
  for (const p of plan(prompt, page)) {
    if (!p.op) continue;
    const r = applyOp(page, p.op);
    if (r.blocked) rejected.push(r.blocked.code);
    else page = r.page;
  }
  return { page, rejected };
}

describe("registry validation", () => {
  it("rejects an unregistered component", () => {
    expect(validateSubtree("Stack", { id: "n1", type: "Carousel" as never, props: {}, children: [] })?.code).toBe("unknown_component");
  });
  it("rejects raw colours and names the token rule", () => {
    expect(checkProp("Button", "tone", "#ff00ff")?.code).toBe("raw_colour");
    expect(checkProp("Button", "tone", "rgb(1, 2, 3)")?.code).toBe("raw_colour");
    expect(checkProp("Button", "tone", "red")?.code).toBe("bad_value");
    expect(checkProp("Heading", "text", "#1 in sales")).toBeUndefined();
  });
  it("rejects bad nesting, markup, and a page over the node cap", () => {
    expect(validateSubtree("Heading", node("n1", "Text"))?.code).toBe("bad_nesting");
    expect(checkProp("Text", "text", "<script>")?.code).toBe("bad_value");
    const big = { ...emptyPage(), children: Array.from({ length: 41 }, (_, i) => node(`n${i}`, "Text", { text: "x" })) };
    expect(validateTree(big)?.code).toBe("too_large");
  });
});

describe("planner streams one node per operation", () => {
  it("builds the sign-up form node by node", () => {
    const ops = plan('Add a sign-up form with email and password and a button that says "Create account"', emptyPage());
    expect(ops.length).toBe(6);
    expect(ops.every((o) => o.op?.kind === "insert" && o.op.node.children.length === 0)).toBe(true);
    const { page, rejected } = run(emptyPage(), 'Add a sign-up form and a button that says "Create account"');
    expect(rejected).toEqual([]);
    expect(count(page)).toBe(7);
  });

  it("covers the six guided prompts", () => {
    let page = run(emptyPage(), "Add a sign-up form").page;
    const again = plan("Add a sign-up form", page);
    expect(again[0]!.op).toBeUndefined();
    page = run(page, "Add a products table").page;
    expect(run(page, "Add a carousel of featured items").rejected).toEqual(["unknown_component"]);
    expect(run(page, "Add a delete icon button").page.children.length).toBe(page.children.length + 1);
    expect(run(page, "Make the button yellow").rejected).toEqual([]);
    expect(run(page, 'Add a landing page with the headline "Ship it"').page.children.length).toBe(page.children.length + 1);
  });

  it("turns a raw colour request into a rejected operation", () => {
    const page = run(emptyPage(), "Add a sign-up form").page;
    expect(run(page, "Make the button #ff00ff").rejected).toEqual(["raw_colour"]);
  });
});

describe("audit and publish gate rules", () => {
  const signup = run(emptyPage(), "Add a sign-up form").page;

  it("computes the WCAG ratio for white on amber", () => {
    expect(contrastRatio("#f59e0b", "#ffffff")).toBeCloseTo(2.15, 1);
    expect(contrastRatio("#92400e", "#ffffff")).toBeGreaterThan(4.5);
  });

  it("flags a yellow button, and the fix clears it", () => {
    const yellow = run(signup, "Make the button yellow").page;
    const f = audit(yellow).filter((x) => x.rule === "contrast");
    expect(f).toHaveLength(1);
    const fixed = applyOp(yellow, f[0]!.fix!).page;
    expect(audit(fixed)).toEqual([]);
  });

  it("flags an unvirtualised long list and the fix turns windowing on", () => {
    const withTable = run(signup, "Add a products table").page;
    const f = audit(withTable).filter((x) => x.rule === "long-list");
    expect(f).toHaveLength(1);
    expect(audit(applyOp(withTable, f[0]!.fix!).page)).toEqual([]);
    expect(budgetRows(withTable, NO_METRICS).find((r) => r.id === "list")!.pass).toBe(false);
  });

  it("flags a retired token as drift", () => {
    const legacy = { ...signup, children: JSON.parse(JSON.stringify(signup.children).replace('"tone":"primary"', '"tone":"amber"')) } as UiNode;
    const f = audit(legacy).filter((x) => x.rule === "token-drift");
    expect(f).toHaveLength(1);
    expect(f[0]!.group).toBe("Design tokens");
  });

  it("flags missing names, labels, heading jumps and captions", () => {
    const page = emptyPage();
    page.children = [node("n1", "Heading", { text: "A", level: 1 }), node("n2", "Heading", { text: "B", level: 3 }), node("n3", "Button", { icon: "trash" }), node("n4", "TextField", {}), node("n5", "DataTable", { source: "products", rows: 8 })];
    expect(audit(page).map((f) => f.rule).sort()).toEqual(["button-name", "field-label", "heading-order", "table-caption"]);
  });

  it("fails the budgets when the measured values are over", () => {
    const over = audit(signup, { jsGzipBytes: 300 * 1024, ttfrMs: 9000, domRows: null }).map((f) => f.rule);
    expect(over).toEqual(["js-budget", "first-render"]);
    expect(audit(signup, { jsGzipBytes: 90 * 1024, ttfrMs: 200, domRows: 12 })).toEqual([]);
  });

  it("builds an exportable report", () => {
    const r = buildReport("app", run(signup, "Make the button yellow").page, NO_METRICS);
    expect(r.clean).toBe(false);
    expect(r.synthetic).toBe(true);
    expect(r.findings[0]!.rule).toBe("contrast");
    expect(JSON.parse(JSON.stringify(r)).treeDigest).toMatch(/^[0-9a-f]{8}$/);
  });
});

describe("tree diff", () => {
  it("lists added, removed and changed nodes", () => {
    const a = run(emptyPage(), "Add a sign-up form").page;
    const b = run(a, "Make the button yellow").page;
    const c = run(b, "Add a delete icon button").page;
    expect(diffTrees(a, b)).toEqual([expect.objectContaining({ kind: "changed", type: "Button" })]);
    expect(diffTrees(b, c).map((x) => x.kind)).toEqual(["added"]);
    expect(diffTrees(c, a).map((x) => x.kind)).toEqual(expect.arrayContaining(["removed", "changed"]));
  });
});

describe("bridge messages", () => {
  const tree = emptyPage();
  it("accepts well-formed messages and drops others", () => {
    expect(parseToPreview({ v: 1, type: "render", rev: 1, tree, fresh: [] })).not.toBeNull();
    expect(parseToPreview({ v: 2, type: "render", rev: 1, tree, fresh: [] })).toBeNull();
    expect(parseToPreview({ v: 1, type: "render", rev: 1, tree: { id: 1 }, fresh: [] })).toBeNull();
    expect(parseToPreview({ v: 1, type: "render", rev: 1, tree: { ...tree, props: { x: {} } }, fresh: [] })).toBeNull();
    expect(parseFromPreview({ v: 1, type: "ready" })).not.toBeNull();
    expect(parseFromPreview({ v: 1, type: "rendered", rev: 1, nodes: 2, domRows: 0, ms: 1 })).not.toBeNull();
    expect(parseFromPreview({ v: 1, type: "rendered", rev: 1 })).toBeNull();
    expect(parseFromPreview("hello")).toBeNull();
  });
});

describe("gallery data and windowing", () => {
  it("generates the same 5,000 apps for the same seed", () => {
    const a = generateApps();
    expect(a).toHaveLength(5000);
    expect(generateApps()[123]).toEqual(a[123]);
    expect(new Set(a.map((x) => x.type)).size).toBe(5);
  });
  it("windows to a handful of rows", () => {
    const r = visibleRange(0, 36, 288, 5000);
    expect(r.last - r.first).toBeLessThan(20);
    expect(visibleRange(1e9, 36, 288, 5000).last).toBe(5000);
  });
});
