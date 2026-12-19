import { ThemeProvider } from "@mui/material/styles";
import { render } from "@testing-library/react";
import type { ReactElement } from "react";
import { Provider } from "react-redux";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { vi } from "vitest";
import { makeStore } from "./store";
import { clearEtags } from "./store/api";
import { makeTheme } from "./theme";
import type { DealDetail, DealRow, Persona, ScoreItem } from "./types";

export function renderApp(ui: ReactElement, opts: { route?: string; path?: string } = {}) {
  const store = makeStore();
  const route = opts.route ?? "/";
  const utils = render(
    <Provider store={store}>
      <ThemeProvider theme={makeTheme("light")}>
        <MemoryRouter initialEntries={[route]}>
          <Routes>
            <Route path={opts.path ?? "*"} element={ui} />
          </Routes>
        </MemoryRouter>
      </ThemeProvider>
    </Provider>,
  );
  return { store, ...utils };
}

export const row = (o: Partial<DealRow> = {}): DealRow => ({
  id: "D-1", account: "Acme", amount_k: 100, stage: "Evaluation", close_date: "2026-12-30", next_step: null, industry: "Retail", locked: false, score: 60, label: "Watch", top_risk: "No next step on the calendar", ...o,
});

export const DEALS: DealRow[] = [
  row({ id: "D-104", account: "Northgate Freight", amount_k: 268, score: 27, label: "At risk", stage: "Proposal" }),
  row({ id: "D-105", account: "Meridian Foods", amount_k: 98, score: 66, label: "Watch", stage: "Proposal", locked: true }),
  row({ id: "D-110", account: "Pinecrest Software", amount_k: 41, score: 76, label: "Healthy", stage: "Proposal", top_risk: null }),
];

export const detail = (o: Partial<DealDetail> = {}): DealDetail => ({
  ...row({ id: "D-105", account: "Meridian Foods", stage: "Proposal", locked: true, score: 66, label: "Watch" }),
  locked_reason: "Contract is in legal review; the stage is frozen until redlines are agreed.",
  signals: [{ kind: "positive", tone: "good", label: "Buyer says they are ready or excited", points: 7, detail: "A buyer said so.", cites: ["D-105.c1"] }],
  contacts: [{ name: "Hana Sato", role: "Economic buyer", engaged: true, last_touch_days: 5 }],
  snippets: [{ id: "D-105.c1", call: "Proposal walkthrough", day: "2026-12-06", speaker: "Hana Sato", side: "buyer", text: "Budget is approved." }],
  base: 62, ...o,
});

export const card = (o: Partial<ScoreItem> = {}): ScoreItem => ({ id: "discovery", label: "Ask open questions", target: "3 or more", value: 0, max: 3, ok: false, weight: 25, ...o });

export const persona = (o: Partial<Persona> = {}): Persona => ({
  id: "cfo", name: "Priya Raman", title: "CFO", company: "Northgate Freight", difficulty: "Hard", goal: "Find the payback.", suggestions: ["What does a late shipment cost you today?"],
  opener: "I have ten minutes.", result: null, turns: [], mood: 40, scorecard: [card()], ...o,
});

export function sseBody(parts: [string, unknown][], chunk = 17): Response {
  const text = parts.map(([e, d]) => `event: ${e}\ndata: ${JSON.stringify(d)}\n\n`).join("");
  const enc = new TextEncoder();
  const stream = new ReadableStream({
    start(c) {
      for (let i = 0; i < text.length; i += chunk) c.enqueue(enc.encode(text.slice(i, i + chunk)));
      c.close();
    },
  });
  return new Response(stream, { status: 200, headers: { "Content-Type": "text/event-stream" } });
}

export const json = (body: unknown, status = 200, headers: Record<string, string> = {}) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json", ...headers } });

type Handler = (url: string, init: RequestInit) => Response | Promise<Response>;

export function mockFetch(routes: Record<string, Handler>) {
  clearEtags();
  const calls: { url: string; method: string; headers: Record<string, string> }[] = [];
  const f = vi.fn(async (input: RequestInfo | URL, init: RequestInit = {}) => {
    const url = String(input);
    const method = init.method ?? "GET";
    calls.push({ url, method, headers: (init.headers as Record<string, string>) ?? {} });
    const key = `${method} ${url.split("?")[0]}`;
    const h = routes[key] ?? routes[`${method} *`];
    if (!h) return json({ detail: `no mock for ${key}` }, 500);
    return h(url, init);
  });
  vi.stubGlobal("fetch", f);
  return { calls, fn: f };
}

import { configureAxe } from "vitest-axe";

/** axe in jsdom cannot compute colour contrast (no canvas, no layout); the rule is off here and the palette is chosen against it. */
export const axe = configureAxe({ rules: { "color-contrast": { enabled: false } } });
