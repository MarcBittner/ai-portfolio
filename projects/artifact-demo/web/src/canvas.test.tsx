import { cleanup, render } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { Canvas } from "./Canvas";
import { design, findings, ghost, layout } from "./fixture";
import { computeWires } from "./wires";

afterEach(cleanup);

const props = { design, layout, findings, selected: null, highlight: [], onSelect: () => {}, onHover: () => {} };

describe("canvas", () => {
  it("renders a pin per finding", () => {
    const { container } = render(<Canvas {...props} ghost={null} />);
    expect(container.querySelectorAll("[data-pin]").length).toBe(findings.length);
    expect(container.querySelector('[data-pin="decoupling:U1:+3V3"]')).not.toBeNull();
  });

  it("renders the ghost part only while a ghost is given", () => {
    const withGhost = render(<Canvas {...props} ghost={ghost} />);
    expect(withGhost.container.querySelector('[data-ghost="added"][data-ref="C2"]')).not.toBeNull();
    withGhost.unmount();
    const without = render(<Canvas {...props} ghost={null} />);
    expect(without.container.querySelector("[data-ghost]")).toBeNull();
    expect(without.container.querySelector('[data-ref="C2"]')).toBeNull();
  });

  it("lights the highlighted net", () => {
    const { container } = render(<Canvas {...props} ghost={null} highlight={["GND"]} />);
    expect(container.querySelector('[data-net="GND"]')?.getAttribute("class")).toContain("lit");
    expect(container.querySelector('[data-net="+3V3"]')?.getAttribute("class")).not.toContain("lit");
  });
});

describe("wires", () => {
  it("draws one stub per part and net and spans each bus", () => {
    const w = computeWires(design, layout.parts, layout.buses);
    expect(w.stubs.length).toBe(7);
    const v3 = w.buses.find((b) => b.net === "+3V3");
    expect(v3).toBeDefined();
    expect(v3!.x2).toBeGreaterThan(v3!.x1);
  });
});
