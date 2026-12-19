import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { axe, detail, json, mockFetch, renderApp, sseBody } from "../test-utils";
import DealDetail from "./DealDetail";

const view = (route = "/deals/D-105") => renderApp(<DealDetail />, { route, path: "/deals/:id" });

describe("DealDetail", () => {
  it("shows why the score is what it is, with the arithmetic", async () => {
    mockFetch({ "GET /api/deals/D-105": () => json(detail(), 200, { ETag: '"1"' }) });
    view();
    expect(await screen.findByRole("heading", { name: "Meridian Foods" })).toBeInTheDocument();
    expect(screen.getByText("Buyer says they are ready or excited")).toBeInTheDocument();
    expect(screen.getByText("62 + 7 = 69")).toBeInTheDocument();
  });

  it("moves the stage at once, then rolls back and says why when the server refuses", async () => {
    let release: () => void = () => {};
    const gate = new Promise<void>((r) => (release = r));
    mockFetch({
      "GET /api/deals/D-105": () => json(detail(), 200, { ETag: '"1"' }),
      "PATCH /api/deals/D-105": async () => {
        await gate;
        return json({ detail: "Contract is in legal review; the stage is frozen.", code: "locked" }, 409);
      },
    });
    const user = userEvent.setup();
    const { store } = view();
    await user.click(await screen.findByTestId("stage-forward"));
    const current = () => screen.getByTestId("stages").querySelector("[aria-current=step]")?.textContent;
    await waitFor(() => expect(current()).toBe("Negotiation"));
    release();
    await waitFor(() => expect(current()).toBe("Proposal"));
    expect(store.getState().ui.toasts[0].message).toContain("Rolled back: Contract is in legal review");
    expect(store.getState().walk.done.rollback).toBe(true);
  });

  it("streams a brief, then lets a citation jump to its quote", async () => {
    const d = detail({ id: "D-104", account: "Northgate Freight", locked: false });
    mockFetch({
      "GET /api/deals/D-104": () => json(d, 200, { ETag: '"1"' }),
      "POST /api/deals/D-104/brief": () =>
        sseBody([
          ["start", { lines: 2 }],
          ["line", { i: 0, kind: "header", cites: [] }],
          ["token", { t: "Northgate is in " }],
          ["token", { t: "Proposal." }],
          ["line", { i: 1, kind: "risk", cites: ["D-105.c1"] }],
          ["token", { t: "Champion has gone quiet." }],
          ["done", { removed: [{ text: "Win probability is 91 percent.", reason: "no source cited" }] }],
        ]),
    });
    const user = userEvent.setup();
    view("/deals/D-104");
    await user.click(await screen.findByTestId("brief-go"));
    await screen.findByTestId("brief-done");
    expect(screen.getByTestId("brief-text")).toHaveTextContent("Northgate is in Proposal.");
    expect(screen.getByTestId("guardrail-alert")).toHaveTextContent("1 claims were removed");
    await user.click(screen.getByLabelText(/Source: Hana Sato/));
    expect(document.getElementById("snip-D-105.c1")).toHaveAttribute("data-focused", "true");
  });

  it("shows a retry when the stream fails instead of leaving a spinner", async () => {
    mockFetch({
      "GET /api/deals/D-105": () => json(detail(), 200, { ETag: '"1"' }),
      "POST /api/deals/D-105/brief": () => json({ detail: "Writer unavailable." }, 503),
    });
    const user = userEvent.setup();
    view();
    await user.click(await screen.findByTestId("brief-go"));
    expect(await screen.findByText("Writer unavailable.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Try again" })).toBeInTheDocument();
  });

  it("a11y: no axe violations", async () => {
    mockFetch({ "GET /api/deals/D-105": () => json(detail(), 200, { ETag: '"1"' }) });
    const { container } = view();
    await screen.findByRole("heading", { name: "Meridian Foods" });
    await waitFor(async () => expect(await axe(container)).toHaveNoViolations());
  });
});
