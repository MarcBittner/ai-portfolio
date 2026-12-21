import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { ThemeProvider } from "@mui/material/styles";
import { afterEach, describe, expect, it, vi } from "vitest";

import App from "./App";
import { theme } from "./theme";

const META = {
  members: [
    {
      employee_id: "M-1001",
      name: "Dana Whitfield",
      plan_code: "GOLD",
      plan_name: "Gold Legal Plan",
      employer_group: "Northwind Logistics",
      group_code: "NWL-100",
      status: "active",
      coverage_start: "2025-01-15",
      state: "IL",
      last_feed_event: "",
      coverages: [
        {
          matter_type: "will_estate",
          label: "Will and estate planning",
          coverage_percent: 100,
          waiting_days: 0,
          requires_approval: false,
          line: "Will and estate planning: covered at 100% after no waiting period.",
        },
      ],
    },
  ],
  matter_types: [{ code: "will_estate", label: "Will and estate planning" }],
  systems: [{ system: "employer-hr-feed", role: "employment status" }],
  connector_ok: true,
  service: "legal-plan-matter-portal",
  api_version: "v1",
};

const ELIGIBILITY = {
  member_id: "M-1001",
  matter_type: "will_estate",
  matter_label: "Will and estate planning",
  eligible: true,
  reasons: [],
  coverage_percent: 100,
  waiting_days: 0,
  days_enrolled: 700,
  feed: { status: "active", plan_code: "GOLD" },
  feed_error: "",
  request_id: "req-1",
};

function stubFetch() {
  const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
    const url = String(input);
    let body: unknown = {};
    if (url.endsWith("/api/v1/meta")) body = META;
    else if (url.includes("/eligibility")) body = ELIGIBILITY;
    else if (url.includes("/api/v1/matters")) body = { matters: [] };
    else if (url.includes("/api/v1/integrations/events")) body = { events: [] };
    else if (url.includes("/api/v1/integrations/webhooks")) body = { webhooks: [] };
    else if (url.includes("/api/v1/standards"))
      body = { checks: [], build: { python: "3.11", django: "5.2", tests_passed: 31, ruff: "pass", built_at: "" }, api_version: "v1", docs: {} };
    return new Response(JSON.stringify(body), { status: 200, headers: { "content-type": "application/json" } });
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("portal shell", () => {
  it("renders the guided path and member screen from the API", async () => {
    stubFetch();
    render(
      <ThemeProvider theme={theme}>
        <App />
      </ThemeProvider>,
    );
    expect(screen.getByTestId("app-title")).toHaveTextContent("Legal plan matter portal");
    expect(screen.getByText(/Guided path/)).toBeInTheDocument();
    await waitFor(() => expect(screen.getByText(/Plan rules for Dana Whitfield/)).toBeInTheDocument());
    expect(screen.getByLabelText(/M-1001 Dana Whitfield/)).toBeInTheDocument();
  });

  it("sends an eligibility request and shows the result", async () => {
    const fetchMock = stubFetch();
    render(
      <ThemeProvider theme={theme}>
        <App />
      </ThemeProvider>,
    );
    await waitFor(() => expect(screen.getByTestId("eligibility-run")).toBeInTheDocument());
    await userEvent.click(screen.getByTestId("eligibility-run"));
    await waitFor(() => expect(screen.getByTestId("eligibility-result")).toHaveTextContent("Eligible"));
    expect(fetchMock).toHaveBeenCalledWith("/api/v1/members/M-1001/eligibility", expect.objectContaining({ method: "POST" }));
  });
});
