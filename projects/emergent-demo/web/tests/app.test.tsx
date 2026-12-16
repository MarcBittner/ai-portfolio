import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { App } from "../App";
import { GUIDED } from "../BuildScreen";
import { audit } from "../core/audit";
import { useWorkbench } from "../store";

beforeEach(() => {
  useWorkbench.getState().reset();
  useWorkbench.setState({ streamDelayMs: 0, metrics: { jsGzipBytes: null, ttfrMs: null, domRows: null } });
  vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify({ jsGzipBytes: 90000 }), { status: 200 })));
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function mount() {
  return render(
    <QueryClientProvider client={new QueryClient()}>
      <App />
    </QueryClientProvider>,
  );
}

const press = async (text: string | RegExp) => {
  fireEvent.click(screen.getByRole("button", { name: text }));
  await waitFor(() => expect(useWorkbench.getState().streaming).toBe(false));
};
const open = (name: RegExp) => fireEvent.click(screen.getByRole("button", { name }));

describe("build session", () => {
  it("starts with the sign-up form preloaded and no empty state", () => {
    mount();
    expect(screen.queryByText(/Nothing yet/)).toBeNull();
    expect(screen.getAllByText(/Create account/).length).toBeGreaterThan(0);
    expect(useWorkbench.getState().page.children.length).toBe(1);
  });

  it("streams a step log for each of the six guided prompts", async () => {
    mount();
    for (const g of GUIDED) {
      const before = useWorkbench.getState().steps.length;
      await press(g.text);
      const added = useWorkbench.getState().steps.slice(before);
      expect(added[0]!.kind, g.id).toBe("plan");
      expect(added.length, g.id).toBeGreaterThan(1);
    }
    const kinds = new Set(useWorkbench.getState().steps.map((s) => s.kind));
    expect(kinds).toContain("insert");
    expect(kinds).toContain("set");
    expect(kinds).toContain("rejected");
    expect(kinds).toContain("skipped");
  });

  it("applies one node per step while streaming", async () => {
    mount();
    const sizes: number[] = [];
    const un = useWorkbench.subscribe((s) => sizes.push(JSON.stringify(s.page).length));
    await press("Add a landing page with the headline \"Ship your idea this week\"");
    un();
    expect(new Set(sizes).size).toBeGreaterThanOrEqual(6);
  });

  it("shows a rejected raw colour and an unregistered component in the log", async () => {
    mount();
    await press("Make the button #ff00ff");
    await press("Add a carousel of featured items");
    const log = within(screen.getByRole("log"));
    expect(log.getByText(/raw colour #ff00ff is not allowed/)).toBeTruthy();
    expect(log.getByText(/"Carousel" is not registered/)).toBeTruthy();
    expect(useWorkbench.getState().page.children.length).toBe(1);
  });
});

describe("publish gate", () => {
  it("yellow button blocks Publish, Apply fix enables it, Publish creates a version", async () => {
    mount();
    await press("Make the button yellow");
    open(/Publish gate/);
    const publish = screen.getByRole("button", { name: "Publish" }) as HTMLButtonElement;
    expect(publish.disabled).toBe(true);
    expect(screen.getAllByText(/2\.15:1/).length).toBeGreaterThan(0);
    fireEvent.click(screen.getByRole("button", { name: "Apply fix" }));
    expect(publish.disabled).toBe(false);
    expect(screen.getByTestId("gate-status").textContent).toContain("Publish is enabled");
    fireEvent.click(publish);
    expect(useWorkbench.getState().versions[0]!.v).toBe(3);
    expect(publish.disabled).toBe(true);
  });

  it("blocks on the long-list budget and groups findings", async () => {
    mount();
    await press("Add a products table");
    open(/Publish gate/);
    expect(screen.getByRole("heading", { name: "Performance" })).toBeTruthy();
    expect(screen.getAllByText(/2,000 rows into the DOM/).length).toBeGreaterThan(0);
    fireEvent.click(screen.getByRole("button", { name: "Apply fix" }));
    expect(audit(useWorkbench.getState().page)).toEqual([]);
  });

  it("shows the measured JS size from the server and blocks over budget", async () => {
    mount();
    await waitFor(() => expect(useWorkbench.getState().metrics.jsGzipBytes).toBe(90000));
    open(/Publish gate/);
    expect(screen.getByText("87.9 KB")).toBeTruthy();
    useWorkbench.getState().setMetrics({ jsGzipBytes: 300 * 1024 });
    await waitFor(() => expect(screen.getAllByText(/Initial JS is 300 KB gzip/).length).toBeGreaterThan(0));
  });

  it("exports the report", async () => {
    mount();
    open(/Publish gate/);
    const { exportReport } = await import("../GateScreen");
    expect(exportReport().clean).toBe(true);
  });
});

describe("apps and versions", () => {
  it("windows 5,000 apps to far fewer than 200 DOM rows", async () => {
    const { container } = mount();
    open(/Apps and versions/);
    await waitFor(() => expect(container.querySelectorAll(".gallery-row").length).toBeGreaterThan(5));
    expect(container.querySelectorAll(".gallery-row").length).toBeLessThan(200);
    expect(screen.getByTestId("gallery-count").textContent).toContain("5,000 apps match");
    const g = screen.getByTestId("gallery");
    fireEvent.scroll(g, { target: { scrollTop: 36 * 4000 } });
    expect(container.querySelectorAll(".gallery-row").length).toBeLessThan(200);
    expect(container.querySelector(".gallery-row .g-name")!.textContent).toMatch(/3997$/);
  });

  it("diffs two versions and rolls back to the prior tree", async () => {
    mount();
    const v2 = useWorkbench.getState().page;
    await press("Make the button yellow");
    open(/Publish gate/);
    fireEvent.click(screen.getByRole("button", { name: "Apply fix" }));
    fireEvent.click(screen.getByRole("button", { name: "Publish" }));
    open(/Apps and versions/);
    fireEvent.change(screen.getByLabelText(/Compare/), { target: { value: "2" } });
    expect(screen.getByTestId("diff").textContent).toMatch(/changed Button .*tone: "primary" to "caution"/);
    fireEvent.click(screen.getByRole("button", { name: "Roll back to v2" }));
    expect(useWorkbench.getState().page).toEqual(v2);
    expect(screen.getByTestId("rollback-note").textContent).toMatch(/Rolled back to v2/);
    expect(screen.queryByRole("button", { name: "Roll back to v2" })).toBeNull();
  });

  it("rolling back to v1 brings back a retired token that the gate flags", () => {
    mount();
    useWorkbench.getState().rollback(1);
    expect(audit(useWorkbench.getState().page).map((f) => f.rule)).toEqual(["token-drift"]);
    open(/Publish gate/);
    expect((screen.getByRole("button", { name: "Publish" }) as HTMLButtonElement).disabled).toBe(true);
    fireEvent.click(screen.getByRole("button", { name: "Apply fix" }));
    expect(audit(useWorkbench.getState().page)).toEqual([]);
  });
});

describe("page text", () => {
  it("states where AI is used and the affiliation line", () => {
    mount();
    const text = document.body.textContent ?? "";
    expect(text).toContain("Rules engine (no model)");
    expect(text).toContain("Independent portfolio demo built for Emergent; not affiliated with Emergent and not their product.");
    expect(text).toContain("synthetic");
    expect(text).not.toMatch(/fallback|qwen|small model/i);
  });
});
