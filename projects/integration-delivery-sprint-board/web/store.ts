import { configureStore, createAsyncThunk, createSlice } from "@reduxjs/toolkit";

export interface Card { id: string; title: string; team: string; points: number; stage: string; contract: boolean; tests: boolean; alert: boolean; rollback: boolean; }
export interface BoardState { cards: Card[]; capacity: number; committed: number; done: number; overCapacity: boolean; }
export const STAGES = ["design", "build", "test", "staging", "deployed"];

async function call<T>(method: string, path: string, body?: unknown): Promise<{ status: number; data: T }> {
  const r = await fetch(path, { method, headers: { "content-type": "application/json" }, body: body === undefined ? undefined : JSON.stringify(body) });
  return { status: r.status, data: (await r.json()) as T };
}

export const loadBoard = createAsyncThunk("board/load", async () => (await call<BoardState>("GET", "/api/board")).data);
export const resetBoard = createAsyncThunk("board/reset", async () => (await call<BoardState>("POST", "/api/board/reset")).data);
export const moveCard = createAsyncThunk("board/move", async (a: { id: string; to: string }, { dispatch }) => {
  const r = await call<{ ok: boolean; reasons: string[] }>("POST", `/api/board/${a.id}/move`, { to: a.to });
  await dispatch(loadBoard());
  return { id: a.id, to: a.to, ok: r.status === 200, reasons: r.data.reasons ?? [] };
});
export const setFact = createAsyncThunk("board/fact", async (a: { id: string; fact: string; value: boolean }, { dispatch }) => {
  await call("POST", `/api/board/${a.id}/fact`, a);
  await dispatch(loadBoard());
});

const slice = createSlice({
  name: "board",
  initialState: { board: undefined as BoardState | undefined, loading: false, error: "", refusal: undefined as { id: string; to: string; reasons: string[] } | undefined },
  reducers: {},
  extraReducers: (b) => {
    b.addCase(loadBoard.pending, (s) => { s.loading = true; });
    b.addCase(loadBoard.fulfilled, (s, a) => { s.loading = false; s.error = ""; s.board = a.payload; });
    b.addCase(loadBoard.rejected, (s) => { s.loading = false; s.error = "Could not load the board."; });
    b.addCase(resetBoard.fulfilled, (s, a) => { s.board = a.payload; s.refusal = undefined; });
    b.addCase(moveCard.fulfilled, (s, a) => { s.refusal = a.payload.ok ? undefined : { id: a.payload.id, to: a.payload.to, reasons: a.payload.reasons }; });
  },
});

export const store = configureStore({ reducer: slice.reducer });
export type RootState = ReturnType<typeof store.getState>;
export type AppDispatch = typeof store.dispatch;
export { call };
