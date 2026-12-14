import { describe, expect, it } from "vitest";
import { audit, contrastRatio } from "../core/audit";
import { toTsx } from "../core/codegen";
import { applyOp } from "../core/ops";
import { plan } from "../core/planner";
import { emptyPage, node, type UiNode } from "../core/schema";
import { count } from "../core/tree";
import { MAX_NODES } from "../core/validate";
import { visibleRange } from "../core/window";

function build(prompt: string, page: UiNode = emptyPage()) {
  let p = page;
  const blocked: string[] = [];
  for (const s of plan(prompt, p)) {
    if (!s.op) continue;
    const r = applyOp(p, s.op);
    if (r.blocked) blocked.push(r.blocked.code);
    else p = r.page;
  }
  return { page: p, blocked };
}

describe("planner and validator", () => {
  it("builds a signup form with labelled fields and the quoted button text", () => {
    const { page, blocked } = build('Add a sign-up form with email and password and a button that says "Join now"');
    expect(blocked).toEqual([]);
    const tsx = toTsx(page);
    expect(tsx).toContain('label="Email"');
    expect(tsx).toContain('text="Create your account"');
    expect(tsx).toContain('type="password"');
    expect(tsx).toContain('label="Join now"');
    expect(audit(page)).toEqual([]);
  });

  it("blocks a colour that is not a design token", () => {
    const form = build("Add a signup form").page;
    const r = build("Make the button red", form);
    expect(r.blocked).toEqual(["bad_value"]);
    expect(toTsx(r.page)).not.toContain("red");
  });

  it("blocks components that are not in the library", () => {
    expect(build("Add a carousel").blocked).toEqual(["unknown_component"]);
  });

  it("refuses markup in text and oversized pages", () => {
    const bad = applyOp(emptyPage(), { kind: "insert", parentId: "root", node: node("n1", "Heading", { text: "<img src=x>", level: 1 }) });
    expect(bad.blocked?.code).toBe("bad_value");
    let page = emptyPage();
    let last = "";
    for (let i = 0; i < MAX_NODES + 5; i++) {
      const r = applyOp(page, { kind: "insert", parentId: "root", node: node(`n${i + 1}`, "Text", { text: "x" }) });
      if (r.blocked) last = r.blocked.code;
      else page = r.page;
    }
    expect(last).toBe("too_large");
    expect(count(page)).toBe(MAX_NODES);
  });

  it("does not allow a nested card inside a card", () => {
    const card = node("n1", "Card", {}, [node("n2", "Card")]);
    expect(applyOp(emptyPage(), { kind: "insert", parentId: "root", node: card }).blocked?.code).toBe("bad_nesting");
  });
});

describe("accessibility audit", () => {
  it("flags an icon-only button and offers a fix that clears it", () => {
    const { page } = build("Add a delete icon button");
    const f = audit(page);
    expect(f.map((x) => x.rule)).toEqual(["button-name"]);
    expect(audit(applyOp(page, f[0]!.fix!).page)).toEqual([]);
  });

  it("flags warning tone: white on amber is under 4.5:1", () => {
    expect(contrastRatio("#f59e0b", "#ffffff")).toBeLessThan(4.5);
    expect(contrastRatio("#1d4ed8", "#ffffff")).toBeGreaterThan(4.5);
    const form = build("Add a signup form").page;
    const warned = build("Make the button yellow", form).page;
    expect(audit(warned).map((x) => x.rule)).toEqual(["contrast"]);
  });

  it("flags a table without caption and a heading jump", () => {
    const page = emptyPage();
    page.children.push(node("n1", "Heading", { text: "A", level: 1 }), node("n2", "Heading", { text: "B", level: 3 }), node("n3", "DataTable", { source: "products" }));
    expect(audit(page).map((x) => x.rule)).toEqual(["heading-order", "table-caption"]);
  });
});

describe("windowing", () => {
  it("keeps the rendered range small and inside bounds", () => {
    expect(visibleRange(0, 28, 280, 5000)).toEqual({ first: 0, last: 14 });
    const r = visibleRange(28 * 4990, 28, 280, 5000);
    expect(r.last).toBe(5000);
    expect(r.last - r.first).toBeLessThan(30);
  });
});
