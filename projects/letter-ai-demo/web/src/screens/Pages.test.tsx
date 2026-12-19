import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { Provider } from "react-redux";
import { ThemeProvider } from "@mui/material/styles";
import { render } from "@testing-library/react";
import App from "../App";
import { makeStore } from "../store";
import { makeTheme } from "../theme";
import { axe, DEALS, json, mockFetch, renderApp } from "../test-utils";
import Engineering from "./Engineering";
import Home from "./Home";

const info = {
  available: true,
  chunks: [
    { file: "vendor-abc.js", kind: "js", bytes: 600000, gzip: 190000, initial: true },
    { file: "Library-abc.js", kind: "js", bytes: 9000, gzip: 3800, initial: false },
  ],
  tests: { available: true, total: 40, passed: 40, failed: 0, files: [{ name: "store/api.test.ts", passed: 3, total: 3 }], a11y: [{ name: "a11y: no axe violations", ok: true }] },
  backend_tests: 24,
};

describe("Home", () => {
  it("explains what it is and carries the affiliation line", () => {
    renderApp(<Home />);
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("A seller workspace where the front end is the product.");
    expect(screen.getByText(/Independent portfolio demo built for Letter AI; not affiliated with Letter AI and not their product\./)).toBeInTheDocument();
    expect(screen.getByRole("table", { name: /Posting requirements/ })).toBeInTheDocument();
  });

  it("a11y: no axe violations", async () => {
    const { container } = renderApp(<Home />);
    expect(await axe(container)).toHaveNoViolations();
  });
});

describe("Engineering", () => {
  it("reads sizes and test counts from the build report", async () => {
    mockFetch({ "GET /api/build-info": () => json(info, 200, { ETag: '"b"' }) });
    renderApp(<Engineering />);
    expect(await screen.findByTestId("initial-kb")).toHaveTextContent("First load: 186 KB gzip");
    expect(screen.getByTestId("stat-fe-tests")).toHaveTextContent("40/40");
    expect(screen.getByTestId("stat-be-tests")).toHaveTextContent("24");
  });

  it("says plainly when there is no build report", async () => {
    mockFetch({ "GET /api/build-info": () => json({ available: false }) });
    renderApp(<Engineering />);
    expect(await screen.findAllByText(/no build report/)).toHaveLength(2);
  });

  it("marks the guided-walk step as done and shows live request counts", async () => {
    mockFetch({ "GET /api/build-info": () => json(info) });
    const { store } = renderApp(<Engineering />);
    await screen.findByTestId("initial-kb");
    expect(store.getState().walk.done.engineering).toBe(true);
    expect(Number(screen.getByTestId("stat-requests").textContent)).toBeGreaterThanOrEqual(1);
  });

  it("a11y: no axe violations", async () => {
    mockFetch({ "GET /api/build-info": () => json(info) });
    const { container } = renderApp(<Engineering />);
    await screen.findByTestId("initial-kb");
    await waitFor(async () => expect(await axe(container)).toHaveNoViolations());
  });
});

describe("App shell", () => {
  it("navigates between screens, toggles the theme and resets the demo", async () => {
    const m = mockFetch({
      "GET /api/deals": () => json({ as_of: "2026-12-18", items: DEALS }, 200, { ETag: '"d"' }),
      "POST /api/reset": () => json({ ok: true }),
    });
    const user = userEvent.setup();
    const store = makeStore();
    render(
      <Provider store={store}>
        <MemoryRouter initialEntries={["/"]}>
          <App />
        </MemoryRouter>
      </Provider>,
    );
    expect(screen.getByRole("link", { name: "Skip to content" })).toBeInTheDocument();
    const before = store.getState().ui.mode;
    await user.click(screen.getByTestId("theme"));
    expect(store.getState().ui.mode).not.toBe(before);
    await user.click(screen.getAllByRole("link", { name: /Deals/ })[0]);
    expect(await screen.findByRole("heading", { name: "Deals", level: 1 })).toBeInTheDocument();
    await user.click(screen.getByTestId("reset"));
    await waitFor(() => expect(m.calls.some((c) => c.url === "/api/reset")).toBe(true));
    await waitFor(() => expect(store.getState().ui.toasts[store.getState().ui.toasts.length - 1]?.message).toMatch(/Demo reset/));
    void makeTheme;
    void ThemeProvider;
  });
});
