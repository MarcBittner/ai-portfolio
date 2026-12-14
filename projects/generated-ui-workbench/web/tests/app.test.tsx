import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { App } from "../App";
import { useNet } from "../api";
import { useWorkbench } from "../store";

const ROWS = [{ sku: "SKU-1", name: "Trail shell S", price: 18, stock: 3 }];

beforeEach(() => {
  useWorkbench.getState().reset();
  useNet.setState({ fetches: 0, cacheHits: 0, ms: 0 });
  vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify({ rows: ROWS }), { status: 200 })));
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

describe("App", () => {
  it("gates publishing on the accessibility audit and lets the fix unblock it", () => {
    mount();
    fireEvent.click(screen.getByText(/^Add a delete icon button/));
    const publish = screen.getByRole("button", { name: "Publish" }) as HTMLButtonElement;
    expect(publish.disabled).toBe(true);
    expect(screen.getByRole("status").textContent).toContain("blocked");
    fireEvent.click(screen.getByRole("button", { name: "Apply fix" }));
    expect(publish.disabled).toBe(false);
    fireEvent.click(publish);
    expect(screen.getByRole("status").textContent).toContain("Published");
    expect(screen.getByRole("button", { name: "Delete" })).toBeTruthy();
  });

  it("shows a blocked step with the design-system reason and keeps the page unchanged", () => {
    mount();
    fireEvent.click(screen.getByText(/^Add a sign-up form/));
    fireEvent.click(screen.getByText("Make the button red"));
    expect(screen.getByText(/not a design-system value/)).toBeTruthy();
    expect(screen.getByRole("button", { name: "Create account" })).toBeTruthy();
  });

  it("undo restores the previous page", () => {
    mount();
    fireEvent.click(screen.getByText(/^Add a sign-up form/));
    expect(screen.getByLabelText("Email")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Undo" }));
    expect(screen.queryByLabelText("Email")).toBeNull();
  });

  it("serves a second table from the React Query cache", async () => {
    mount();
    fireEvent.click(screen.getByText("Add a products table"));
    await waitFor(() => expect(screen.getByText("Trail shell S")).toBeTruthy());
    fireEvent.click(screen.getByRole("button", { name: "Undo" }));
    fireEvent.click(screen.getByText("Add a products table"));
    await waitFor(() => expect(screen.getByText("Trail shell S")).toBeTruthy());
    expect(useNet.getState().fetches).toBe(1);
    expect(useNet.getState().cacheHits).toBe(1);
  });
});
