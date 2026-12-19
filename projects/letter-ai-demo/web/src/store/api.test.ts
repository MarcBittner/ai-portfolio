import { json, mockFetch, DEALS } from "../test-utils";
import { makeStore } from "./index";
import { api } from "./api";

describe("cached reads", () => {
  it("sends If-None-Match on the second read and serves the stored body on 304", async () => {
    const m = mockFetch({
      "GET /api/deals": (_u, init) => {
        const inm = (init.headers as Record<string, string>)["If-None-Match"];
        return inm === '"v1"' ? new Response(null, { status: 304, headers: { ETag: '"v1"' } }) : json({ as_of: "2026-12-18", items: DEALS }, 200, { ETag: '"v1"' });
      },
    });
    const store = makeStore();
    const first = await store.dispatch(api.endpoints.deals.initiate(undefined, { forceRefetch: true }));
    expect(first.data?.items).toHaveLength(3);
    const second = await store.dispatch(api.endpoints.deals.initiate(undefined, { forceRefetch: true }));
    expect(second.data?.items).toHaveLength(3);
    expect(m.calls[0].headers["If-None-Match"]).toBeUndefined();
    expect(m.calls[1].headers["If-None-Match"]).toBe('"v1"');
    const l = store.getState().ledger;
    expect(l.requests).toBe(2);
    expect(l.revalidated).toBe(1);
    expect(l.bytesSaved).toBeGreaterThan(100);
    expect(l.log[0]).toMatchObject({ kind: "revalidated", status: 304 });
  });

  it("surfaces the server's reason on a refused write", async () => {
    mockFetch({ "PATCH /api/deals/D-105": () => json({ detail: "Contract is in legal review.", code: "locked" }, 409) });
    const store = makeStore();
    const r = await store.dispatch(api.endpoints.changeStage.initiate({ id: "D-105", stage: "Negotiation" }));
    expect(r).toMatchObject({ error: { status: 409, message: "Contract is in legal review.", code: "locked" } });
  });

  it("reports an aborted request without calling it an error", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => { throw new DOMException("aborted", "AbortError"); }));
    const store = makeStore();
    await store.dispatch(api.endpoints.deals.initiate(undefined, { forceRefetch: true }));
    expect(store.getState().ledger.aborted).toBe(1);
  });
});
