import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { axe, DEALS, json, mockFetch, renderApp } from "../test-utils";
import Deals, { sortDeals } from "./Deals";

const payload = { as_of: "2026-12-18", items: DEALS };
const ok = () => json(payload, 200, { ETag: '"a"' });

describe("Deals", () => {
  it("lists deals with health, sorted riskiest first, and shows the summary", async () => {
    mockFetch({ "GET /api/deals": ok });
    renderApp(<Deals />, { route: "/deals" });
    await screen.findByText("Northgate Freight");
    const rows = screen.getAllByRole("row");
    expect(within(rows[1]).getByText("Northgate Freight")).toBeInTheDocument();
    expect(screen.getByLabelText("Health 27 of 100, At risk")).toBeInTheDocument();
    expect(screen.getByText("$0.41M")).toBeInTheDocument();
    expect(screen.getByText("1 deals under 50")).toBeInTheDocument();
  });

  it("filters by health and by search text, and recovers from an empty result", async () => {
    mockFetch({ "GET /api/deals": ok });
    const user = userEvent.setup();
    renderApp(<Deals />, { route: "/deals" });
    await screen.findByText("Northgate Freight");
    await user.click(screen.getByRole("button", { name: "Healthy" }));
    expect(screen.queryByText("Northgate Freight")).not.toBeInTheDocument();
    expect(screen.getByText("Pinecrest Software")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "All" }));
    await user.type(screen.getByLabelText("Search deals"), "zzz");
    expect(screen.getByText(/No deals match/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Clear filters" }));
    expect(screen.getByText("Meridian Foods")).toBeInTheDocument();
  });

  it("sorts by amount when the header is pressed", async () => {
    mockFetch({ "GET /api/deals": ok });
    const user = userEvent.setup();
    renderApp(<Deals />, { route: "/deals" });
    await screen.findByText("Northgate Freight");
    await user.click(screen.getByRole("button", { name: "Amount" }));
    const first = screen.getAllByRole("row")[1];
    expect(within(first).getByText("Pinecrest Software")).toBeInTheDocument();
  });

  it("tells the user when the server cannot be reached and offers a retry", async () => {
    mockFetch({ "GET /api/deals": () => json({ detail: "boom" }, 500) });
    renderApp(<Deals />, { route: "/deals" });
    expect(await screen.findByText(/Could not load the deals/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Try again" })).toBeInTheDocument();
  });

  it("a11y: no axe violations", async () => {
    mockFetch({ "GET /api/deals": ok });
    const { container } = renderApp(<Deals />, { route: "/deals" });
    await screen.findByText("Northgate Freight");
    await waitFor(async () => expect(await axe(container)).toHaveNoViolations());
  });
});

describe("sortDeals", () => {
  it("is stable and does not mutate its input", () => {
    const copy = [...DEALS];
    const out = sortDeals(DEALS, "score", "desc");
    expect(out.map((d) => d.id)).toEqual(["D-110", "D-105", "D-104"]);
    expect(DEALS).toEqual(copy);
  });
});
