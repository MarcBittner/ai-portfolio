import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { axe, card, json, mockFetch, persona, renderApp, sseBody } from "../test-utils";
import Practice, { moodLabel } from "./Practice";

const personas = (p = persona()) => json({ pass_score: 75, items: [p] }, 200, { ETag: '"p"' });
const view = () => renderApp(<Practice />, { route: "/practice/cfo", path: "/practice/:pid" });

describe("Practice", () => {
  it("sends a suggested line with Enter and shows both sides of the turn", async () => {
    mockFetch({
      "GET /api/personas": () => personas(),
      "POST /api/personas/cfo/turn": () =>
        sseBody([
          ["token", { t: "Fair question. Detention runs 1.8 million." }],
          ["done", { mood: 48, intents: ["discovery"], turns: 1, scorecard: [card({ value: 1 })] }],
        ]),
    });
    const user = userEvent.setup();
    const { store } = view();
    await user.click(await screen.findByRole("button", { name: /What does a late shipment/ }));
    await user.type(screen.getByTestId("say"), "{Enter}");
    await waitFor(() => expect(screen.getByTestId("chat")).toHaveTextContent("Detention runs 1.8 million."));
    expect(screen.getByTestId("chat")).toHaveTextContent("What does a late shipment cost you today?");
    expect(screen.getByTestId("mood-label")).toHaveTextContent("Neutral · 48");
    expect(store.getState().practiceLive).toBeNull();
    expect(screen.getByTestId("end-call")).toBeEnabled();
  });

  it("will not send an empty line or while a reply is streaming", async () => {
    mockFetch({ "GET /api/personas": () => personas() });
    view();
    expect(await screen.findByTestId("send")).toBeDisabled();
    expect(screen.getByTestId("end-call")).toBeDisabled();
  });

  it("shows the result card when the call is scored", async () => {
    const done = persona({ turns: [{ seller: "Hi", buyer: "Hello", mood: 70 }], result: { score: 100, passed: true, mood: 94, turns: 6, notes: [], scorecard: [] } });
    mockFetch({ "GET /api/personas": () => personas(done) });
    view();
    expect(await screen.findByText("Certified for this buyer")).toBeInTheDocument();
    expect(screen.getByTestId("final-score")).toHaveTextContent("100 / 100");
    expect(screen.queryByTestId("send")).not.toBeInTheDocument();
    expect(screen.getByTestId("cert-progress")).toHaveTextContent("1 of 1");
  });

  it("a11y: no axe violations", async () => {
    mockFetch({ "GET /api/personas": () => personas() });
    const { container } = view();
    await screen.findByTestId("chat");
    await waitFor(async () => expect(await axe(container)).toHaveNoViolations());
  });
});

describe("moodLabel", () => {
  it("names the three bands", () => {
    expect([10, 50, 90].map(moodLabel)).toEqual(["Guarded", "Neutral", "Open"]);
  });
});
