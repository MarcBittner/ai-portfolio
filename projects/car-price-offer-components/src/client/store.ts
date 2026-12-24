import { combineReducers, configureStore, createSlice, type PayloadAction } from "@reduxjs/toolkit";
import { useDispatch, useSelector, type TypedUseSelectorHook } from "react-redux";

export interface Selection { vehicleId: string; areaId: string; programId: string; saved: string[] }
export const initialSelection: Selection = { vehicleId: "ridgeline-suv", areaId: "coast", programId: "public", saved: [] };

const selection = createSlice({
  name: "selection",
  initialState: initialSelection,
  reducers: {
    choose: (s, a: PayloadAction<Partial<Omit<Selection, "saved">>>) => { Object.assign(s, a.payload); },
    toggleSaved: (s, a: PayloadAction<string>) => {
      s.saved = s.saved.includes(a.payload) ? s.saved.filter((k) => k !== a.payload) : [...s.saved, a.payload];
    },
  },
});
export const { choose, toggleSaved } = selection.actions;

export interface Reply { areaId: string; median: number }
export interface Lane { wanted: string; shown: Reply | null; log: string[] }
const emptyLane = (): Lane => ({ wanted: "", shown: null, log: [] });

const lab = createSlice({
  name: "lab",
  initialState: { naive: emptyLane(), guarded: emptyLane() },
  reducers: {
    reset: () => ({ naive: emptyLane(), guarded: emptyLane() }),
    asked: (s, a: PayloadAction<string>) => { s.naive.wanted = a.payload; s.guarded.wanted = a.payload; },
    arrived: (s, a: PayloadAction<Reply>) => {
      const { areaId } = a.payload;
      s.naive.shown = a.payload;
      s.naive.log.push(`${areaId}: shown`);
      if (areaId === s.guarded.wanted) {
        s.guarded.shown = a.payload;
        s.guarded.log.push(`${areaId}: shown`);
      } else s.guarded.log.push(`${areaId}: dropped as stale`);
    },
  },
});
export const { reset, asked, arrived } = lab.actions;

const reducer = combineReducers({ selection: selection.reducer, lab: lab.reducer });

export function makeStore(preloaded?: { selection: Selection }) {
  return configureStore({ reducer, preloadedState: preloaded });
}
export type Store = ReturnType<typeof makeStore>;
export type State = ReturnType<Store["getState"]>;
export const useAppDispatch: () => Store["dispatch"] = useDispatch;
export const useAppSelector: TypedUseSelectorHook<State> = useSelector;

export async function raceTwoAreas(
  dispatch: Store["dispatch"],
  fetchMedian: (areaId: string, delayMs: number) => Promise<number>,
  first = "mountain",
  second = "coast",
) {
  dispatch(reset());
  const ask = async (areaId: string, delayMs: number) => {
    dispatch(asked(areaId));
    dispatch(arrived({ areaId, median: await fetchMedian(areaId, delayMs) }));
  };
  await Promise.all([ask(first, 1200), ask(second, 100)]);
}
