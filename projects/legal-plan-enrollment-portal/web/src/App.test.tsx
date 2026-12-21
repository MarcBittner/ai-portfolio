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
  service: "legal-plan-enrollment-portal",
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
    else if (url.endsWith("/api/v1/enrollment/elect"))
      body = { employee_id: "M-1001", plan_code: "SILVER", request_id: "req-2", accepted: true, reasons: [], election: { id: 1, employee_id: "M-1001", from_plan: "GOLD", to_plan: "SILVER", monthly_premium: "14.00", payroll_entry_id: "PR-1", effective_on: "2027-01-01", created_at: "" } };
    else if (url.endsWith("/api/v1/enrollment"))
      body = { today: "2026-12-20", windows: [{ group_code: "NWL-100", group_name: "Northwind Logistics", state: "open", opens_on: "2026-12-10", closes_on: "2027-01-09", days_left: 20 }], plans: [{ code: "GOLD", name: "Gold Legal Plan", monthly_premium: "21.50" }, { code: "SILVER", name: "Silver Legal Plan", monthly_premium: "14.00" }], elections: [] };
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
    expect(screen.getByTestId("app-title")).toHaveTextContent("Legal plan enrollment portal");
    expect(screen.getByText(/Guided path/)).toBeInTheDocument();
    await waitFor(() => expect(screen.getByTestId("election-submit")).toBeInTheDocument());
    await userEvent.click(screen.getByRole("tab", { name: /Members/ }));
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
    await waitFor(() => expect(screen.getByTestId("election-submit")).toBeInTheDocument());
    await userEvent.click(screen.getByRole("tab", { name: /Members/ }));
    await waitFor(() => expect(screen.getByTestId("eligibility-run")).toBeInTheDocument());
    await userEvent.click(screen.getByTestId("eligibility-run"));
    await waitFor(() => expect(screen.getByTestId("eligibility-result")).toHaveTextContent("Eligible"));
    expect(fetchMock).toHaveBeenCalledWith("/api/v1/members/M-1001/eligibility", expect.objectContaining({ method: "POST" }));
  });

  it("submits an election and shows the accepted payroll entry", async () => {
    const fetchMock = stubFetch();
    render(
      <ThemeProvider theme={theme}>
        <App />
      </ThemeProvider>,
    );
    await waitFor(() => expect(screen.getByTestId("windows-table")).toHaveTextContent("Northwind Logistics"));
    await waitFor(() => expect(screen.getByTestId("election-submit")).toBeEnabled());
    await userEvent.click(screen.getByTestId("election-submit"));
    await waitFor(() => expect(screen.getByTestId("election-result")).toHaveTextContent("Election accepted"));
    expect(screen.getByTestId("election-result")).toHaveTextContent("PR-1");
    expect(fetchMock).toHaveBeenCalledWith("/api/v1/enrollment/elect", expect.objectContaining({ method: "POST" }));
  });
});
