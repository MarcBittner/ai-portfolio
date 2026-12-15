import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { App } from "./App";
import { baseState, proposal } from "./fixture";
import { selectGhost } from "./model";
import type { State } from "./types";

let server: State;

beforeEach(() => {
  server = structuredClone(baseState);
  vi.stubGlobal(
    "fetch",
    vi.fn(async (path: string, init?: RequestInit) => {
      const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status });
      if (path === "/api/state") return json(server);
      if (path === "/api/proposals") {
        server.proposals = [structuredClone(proposal)];
        return json(server.proposals[0], 201);
      }
      if (path === "/api/proposals/p1/decision") {
        const { decision } = JSON.parse(String(init?.body));
        server.proposals[0].status = decision === "reject" ? "rejected" : "approved";
        server.proposals[0].ghost = null;
        return json(server);
      }
      return json({ detail: "unexpected " + path }, 500);
    }),
  );
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("ghost edit", () => {
  it("selectGhost follows the proposal status", () => {
    expect(selectGhost(proposal)).not.toBeNull();
    expect(selectGhost({ ...proposal, status: "rejected", ghost: null })).toBeNull();
    expect(selectGhost(null)).toBeNull();
  });

  it("shows before approval and is gone after a reject", async () => {
    const { container } = render(<App />);
    fireEvent.click(await screen.findByText("U1 has no decoupling capacitor"));
    fireEvent.click(await screen.findByText("Propose a fix"));
    await waitFor(() => expect(container.querySelector('[data-ghost="added"]')).not.toBeNull());
    expect(container.textContent).toContain("Rules engine (no model)");

    fireEvent.click(screen.getByText(/3 Review and release/));
    fireEvent.click(await screen.findByText("Sign as Tomas Weiss"));
    fireEvent.click(screen.getByText("Reject"));
    await waitFor(() => expect(container.querySelector("[data-ghost]")).toBeNull());
    expect(container.textContent).toContain("Rejected");
  });

  it("keeps Approve disabled until a reviewer is chosen", async () => {
    render(<App />);
    fireEvent.click(await screen.findByText("U1 has no decoupling capacitor"));
    fireEvent.click(await screen.findByText("Propose a fix"));
    fireEvent.click(await screen.findByText(/3 Review and release/));
    const approve = (await screen.findByText("Approve")) as HTMLButtonElement;
    expect(approve.disabled).toBe(true);
    fireEvent.click(screen.getByText("Sign as Tomas Weiss"));
    expect(approve.disabled).toBe(false);
  });
});
