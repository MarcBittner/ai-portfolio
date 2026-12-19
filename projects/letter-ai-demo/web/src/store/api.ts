import { createApi, type BaseQueryFn } from "@reduxjs/toolkit/query/react";
import type { Asset, BuildInfo, DealDetail, DealRow, DealsPayload, LibraryPayload, PersonasPayload, PracticeResult } from "../types";
import { ledger, ui } from "./slices";

export interface ApiError {
  status: number;
  message: string;
  code?: string;
}

interface Arg {
  url: string;
  method?: "GET" | "POST" | "PATCH";
  body?: unknown;
}

const etags = new Map<string, { etag: string; data: unknown; size: number }>();

export function clearEtags() {
  etags.clear();
}

/** GETs carry If-None-Match; a 304 returns the stored body and the ledger records the bytes saved. */
export const baseQuery: BaseQueryFn<Arg, unknown, ApiError> = async (arg, { signal, dispatch }) => {
  const method = arg.method ?? "GET";
  const key = arg.url;
  const prior = method === "GET" ? etags.get(key) : undefined;
  const headers: Record<string, string> = {};
  if (arg.body !== undefined) headers["Content-Type"] = "application/json";
  if (prior) headers["If-None-Match"] = prior.etag;
  const t0 = performance.now();
  const log = (status: number, kind: "network" | "revalidated" | "error" | "aborted", bytes: number, saved = 0) =>
    dispatch(ledger.actions.requestDone({ method, url: key, status, ms: Math.round(performance.now() - t0), kind, bytes, saved }));
  let res: Response;
  try {
    res = await fetch(arg.url, { method, headers, body: arg.body === undefined ? undefined : JSON.stringify(arg.body), signal });
  } catch (e) {
    if (e instanceof DOMException && e.name === "AbortError") {
      log(0, "aborted", 0);
      return { error: { status: 0, message: "Request cancelled", code: "aborted" } };
    }
    log(0, "error", 0);
    return { error: { status: 0, message: "Cannot reach the server. Check your connection and try again." } };
  }
  if (res.status === 304 && prior) {
    log(304, "revalidated", 0, prior.size);
    return { data: prior.data };
  }
  const text = await res.text();
  let json: unknown = null;
  try {
    json = text ? JSON.parse(text) : null;
  } catch {
    /* non-JSON error body */
  }
  if (!res.ok) {
    log(res.status, "error", text.length);
    const j = json as { detail?: string; code?: string } | null;
    return { error: { status: res.status, message: j?.detail ?? `The server answered ${res.status}.`, code: j?.code } };
  }
  const etag = res.headers.get("etag");
  if (method === "GET" && etag) etags.set(key, { etag, data: json, size: text.length });
  log(res.status, "network", text.length);
  return { data: json };
};

export const api = createApi({
  reducerPath: "api",
  baseQuery,
  tagTypes: ["Deals", "Deal", "Personas"],
  keepUnusedDataFor: 120,
  refetchOnMountOrArgChange: 20,
  endpoints: (b) => ({
    deals: b.query<DealsPayload, void>({ query: () => ({ url: "/api/deals" }), providesTags: ["Deals"] }),
    deal: b.query<DealDetail, string>({ query: (id) => ({ url: `/api/deals/${id}` }), providesTags: (_r, _e, id) => [{ type: "Deal", id }] }),
    changeStage: b.mutation<DealRow, { id: string; stage: string }>({
      query: ({ id, stage }) => ({ url: `/api/deals/${id}`, method: "PATCH", body: { stage } }),
      async onQueryStarted({ id, stage }, { dispatch, queryFulfilled }) {
        const a = dispatch(
          api.util.updateQueryData("deals", undefined, (d) => {
            const row = d.items.find((x) => x.id === id);
            if (row) row.stage = stage;
          }),
        );
        const b2 = dispatch(
          api.util.updateQueryData("deal", id, (d) => {
            d.stage = stage;
          }),
        );
        try {
          await queryFulfilled;
        } catch (e) {
          a.undo();
          b2.undo();
          const message = (e as { error?: ApiError }).error?.message ?? "The change was refused.";
          dispatch(ui.actions.stageRolledBack({ id, message }));
          dispatch(ui.actions.toast({ severity: "warning", message: `Rolled back: ${message}` }));
        }
      },
    }),
    personas: b.query<PersonasPayload, void>({ query: () => ({ url: "/api/personas" }), providesTags: ["Personas"] }),
    finishCall: b.mutation<PracticeResult, string>({
      query: (id) => ({ url: `/api/personas/${id}/finish`, method: "POST" }),
      invalidatesTags: ["Personas"],
    }),
    restartCall: b.mutation<unknown, string>({
      query: (id) => ({ url: `/api/personas/${id}/restart`, method: "POST" }),
      invalidatesTags: ["Personas"],
    }),
    library: b.query<LibraryPayload, { q: string; type: string; status: string }>({
      query: ({ q, type, status }) => ({ url: `/api/library?${new URLSearchParams({ q, type, status })}` }),
    }),
    asset: b.query<Asset, string>({ query: (id) => ({ url: `/api/library/${id}` }) }),
    buildInfo: b.query<BuildInfo, void>({ query: () => ({ url: "/api/build-info" }) }),
    reset: b.mutation<unknown, void>({ query: () => ({ url: "/api/reset", method: "POST" }) }),
  }),
});

export const {
  useDealsQuery,
  useDealQuery,
  useChangeStageMutation,
  usePersonasQuery,
  useFinishCallMutation,
  useRestartCallMutation,
  useLibraryQuery,
  useAssetQuery,
  useBuildInfoQuery,
  useResetMutation,
} = api;
