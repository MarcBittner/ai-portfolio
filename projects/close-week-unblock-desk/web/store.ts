import { configureStore, createAsyncThunk, createSlice, type PayloadAction } from "@reduxjs/toolkit";
import { useDispatch, useSelector } from "react-redux";
import type { Blocker, State, Strategy, Trial } from "../src/types";

async function call<T>(path: string, body?: unknown): Promise<T> {
  const res = await fetch(path, body === undefined ? undefined : { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error ?? `Request failed (${res.status}).`);
  return data as T;
}

export const load = createAsyncThunk("desk/load", async () => ({
  blockers: await call<Blocker[]>("/api/blockers"),
  state: await call<State>("/api/state"),
}));
export const decide = createAsyncThunk("desk/decide", (body: { blockerId: string; optionId: string; reason: string }) => call<State>("/api/decisions", body));
export const reset = createAsyncThunk("desk/reset", () => call<State>("/api/reset", {}));
export const trial = createAsyncThunk("desk/trial", (strategy: Strategy) => call<Trial>("/api/import-trial", { strategy }));

interface Desk {
  blockers: Blocker[];
  state: State | null;
  selected: string;
  trials: Partial<Record<Strategy, Trial>>;
  testing: Strategy | null;
  error: string;
}

const initialState: Desk = { blockers: [], state: null, selected: "double-post", trials: {}, testing: null, error: "" };

const desk = createSlice({
  name: "desk",
  initialState,
  reducers: {
    select(s, a: PayloadAction<string>) {
      s.selected = a.payload;
      s.error = "";
    },
  },
  extraReducers: (b) => {
    b.addCase(load.fulfilled, (s, a) => {
      s.blockers = a.payload.blockers;
      s.state = a.payload.state;
    });
    b.addCase(decide.fulfilled, (s, a) => {
      s.state = a.payload;
      s.error = "";
    });
    b.addCase(reset.fulfilled, (s, a) => {
      s.state = a.payload;
      s.trials = {};
      s.selected = initialState.selected;
      s.error = "";
    });
    b.addCase(trial.pending, (s, a) => {
      s.testing = a.meta.arg;
      s.error = "";
    });
    b.addCase(trial.fulfilled, (s, a) => {
      s.testing = null;
      s.trials[a.payload.strategy] = a.payload;
    });
    for (const thunk of [load, decide, reset, trial]) {
      b.addCase(thunk.rejected, (s, a) => {
        s.testing = null;
        s.error = a.error.message ?? "Request failed.";
      });
    }
  },
});

export const { select } = desk.actions;
export const store = configureStore({ reducer: desk.reducer });
export type AppDispatch = typeof store.dispatch;
export const useAppDispatch = useDispatch.withTypes<AppDispatch>();
export const useDesk = useSelector.withTypes<Desk>();
