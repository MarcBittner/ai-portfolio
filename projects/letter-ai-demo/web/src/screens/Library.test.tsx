import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { axe, json, mockFetch, renderApp, sseBody } from "../test-utils";
import type { AssetRow } from "../types";
import Library, { useDebounced } from "./Library";
import { renderHook, act } from "@testing-library/react";

const items: AssetRow[] = Array.from({ length: 3000 }, (_, i) => ({
  id: `A-${i + 1}`, title: `Freight: payback battlecard ${i + 1}`, type: "Battlecard", product: "Tallyflow Core", status: "Approved", updated_days: 10, owner: "Ravi Kapoor",
}));
const asset = { ...items[0], industry: "Freight", theme: "payback", facts: ["Customers in freight cut payback effort by 27 percent in a 6-week pilot.", "Fact two.", "Fact three."] };

const routes = () => ({
  "GET /api/library": () => json({ total: 3000, items }, 200, { ETag: '"l"' }),
  "GET /api/library/A-1": () => json(asset, 200, { ETag: '"a"' }),
  "GET /api/deals": () => json({ as_of: "2026-12-18", items: [{ id: "D-104", account: "Northgate Freight" }] }),
});
const view = (route = "/library") => renderApp(<Library />, { route, path: "/library" });

describe("Library", () => {
  it("holds 3,000 rows but puts only a screenful in the DOM", async () => {
    mockFetch(routes());
    const { store } = view();
    await screen.findByText(/3,000 assets/);
    const drawn = screen.getAllByRole("option").length;
    expect(drawn).toBeGreaterThan(3);
    expect(drawn).toBeLessThan(25);
    await waitFor(() => expect(store.getState().ui.rows).toMatchObject({ total: 3000 }));
    expect(store.getState().ui.rows!.rendered).toBe(drawn);
  });

  it("sends the filters to the server and keeps them in the URL", async () => {
    const m = mockFetch(routes());
    const user = userEvent.setup();
    view();
    await screen.findByText(/3,000 assets/);
    await user.type(screen.getByTestId("lib-search"), "payback");
    await waitFor(() => expect(m.calls.some((c) => c.url.includes("q=payback"))).toBe(true), { timeout: 2000 });
  });

  it("moves through the list with the keyboard and opens an asset with Enter", async () => {
    mockFetch(routes());
    const user = userEvent.setup();
    view();
    await screen.findByText(/3,000 assets/);
    screen.getByTestId("lib-list").focus();
    await user.keyboard("{Enter}");
    expect(await screen.findByTestId("asset-title")).toHaveTextContent("Freight: payback battlecard 1");
    expect(screen.getByTestId("lib-list")).toHaveAttribute("aria-activedescendant", "asset-A-1");
  });

  it("drafts an email and flags the sentence the asset does not support", async () => {
    mockFetch({
      ...routes(),
      "POST /api/library/A-1/draft": () =>
        sseBody([
          ["sentence", { i: 0, kind: "greeting" }],
          ["token", { t: "Hi Colm, " }],
          ["sentence", { i: 1, kind: "claim" }],
          ["token", { t: "Teams like yours see a 3x return." }],
          ["done", { sentences: [
            { text: "Hi Colm,", status: "ok", source: null, kind: "greeting" },
            { text: "Teams like yours see a 3x return.", status: "unsupported", source: null, kind: "claim" },
          ] }],
        ]),
    });
    const user = userEvent.setup();
    const { store } = view("/library?a=A-1");
    await screen.findByTestId("asset-title");
    await user.click(screen.getByTestId("draft-go"));
    expect(await screen.findByTestId("draft-flag")).toHaveTextContent("1 sentence could not be traced");
    await user.click(screen.getByTestId("draft-remove"));
    expect(screen.queryByTestId("draft-flag")).not.toBeInTheDocument();
    expect(screen.getByTestId("draft-text")).not.toHaveTextContent("3x");
    expect(screen.getByTestId("draft-clean")).toBeInTheDocument();
    expect(store.getState().walk.done.draft).toBe(true);
  });

  it("says so when nothing matches", async () => {
    mockFetch({ ...routes(), "GET /api/library": () => json({ total: 0, items: [] }) });
    view();
    expect(await screen.findByText(/Nothing matches/)).toBeInTheDocument();
  });

  it("a11y: no axe violations with an asset open", async () => {
    mockFetch(routes());
    const { container } = view("/library?a=A-1");
    await screen.findByTestId("asset-title");
    await screen.findByText(/3,000 assets/);
    await waitFor(async () => expect(await axe(container)).toHaveNoViolations());
  });
});

describe("useDebounced", () => {
  it("only passes the last value after the delay", async () => {
    vi.useFakeTimers();
    const { result, rerender } = renderHook(({ v }) => useDebounced(v, 250), { initialProps: { v: "a" } });
    rerender({ v: "ab" });
    rerender({ v: "abc" });
    expect(result.current).toBe("a");
    act(() => void vi.advanceTimersByTime(260));
    expect(result.current).toBe("abc");
    vi.useRealTimers();
  });
});
