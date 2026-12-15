import { beforeEach, describe, expect, it } from "vitest";
import { applyOp } from "../core/ops";
import { plan } from "../core/planner";
import { emptyPage, node, type UiNode } from "../core/schema";
import { renderInto } from "../preview/dom";

let host: HTMLElement;
beforeEach(() => {
  document.body.innerHTML = '<main id="app"></main>';
  host = document.getElementById("app")!;
});

function built(prompt: string): UiNode {
  let page = emptyPage();
  for (const p of plan(prompt, page)) page = applyOp(page, p.op!).page;
  return page;
}

describe("sandboxed preview runtime", () => {
  it("renders a sign-up tree and marks the fresh node", () => {
    const tree = built("Add a sign-up form");
    const r = renderInto(host, tree, ["n3"]);
    expect(r.nodes).toBe(7);
    expect(host.querySelector('[data-node-id="n3"]')!.classList.contains("fresh")).toBe(true);
    expect(host.querySelector("button")!.textContent).toContain("Create account");
    expect(host.querySelectorAll("label").length).toBe(2);
  });

  it("refuses a tree with an unregistered component", () => {
    const tree = { ...emptyPage(), children: [{ id: "n1", type: "Carousel" as never, props: {}, children: [] }] };
    const r = renderInto(host, tree, []);
    expect(r.refused).toMatch(/not registered/);
    expect(host.querySelector("[role=alert]")).not.toBeNull();
    expect(r.nodes).toBe(0);
  });

  it("refuses a raw colour that reached the preview", () => {
    const tree = { ...emptyPage(), children: [node("n1", "Button", { label: "x", tone: "#ff00ff" })] };
    expect(renderInto(host, tree, []).refused).toMatch(/raw colour/);
  });

  it("renders every row without virtualisation and a window with it", () => {
    const all = { ...emptyPage(), children: [node("n1", "DataTable", { source: "products", caption: "P", rows: 2000, virtualize: "off" })] };
    expect(renderInto(host, all, []).domRows).toBe(2000);
    const win = { ...emptyPage(), children: [node("n1", "DataTable", { source: "products", caption: "P", rows: 5000, virtualize: "on" })] };
    const r = renderInto(host, win, []);
    expect(r.domRows).toBeGreaterThan(5);
    expect(r.domRows).toBeLessThan(40);
  });

  it("flags a retired tone without crashing", () => {
    const tree = { ...emptyPage(), children: [node("n1", "Button", { label: "x", tone: "amber" })] };
    renderInto(host, tree, []);
    expect(host.querySelector<HTMLElement>("button")!.dataset.drift).toBe("amber");
  });
});
