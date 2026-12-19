import { configureStore, createListenerMiddleware, isAnyOf } from "@reduxjs/toolkit";
import { useDispatch, useSelector, type TypedUseSelectorHook } from "react-redux";
import { api } from "./api";
import { brief, draft, ledger, practiceLive, ui, walk } from "./slices";

const listener = createListenerMiddleware();

listener.startListening({ actionCreator: brief.actions.finished, effect: (_a, { dispatch }) => void dispatch(walk.actions.complete("brief")) });
listener.startListening({ actionCreator: ui.actions.stageRolledBack, effect: (_a, { dispatch }) => void dispatch(walk.actions.complete("rollback")) });
listener.startListening({ actionCreator: draft.actions.finished, effect: (_a, { dispatch }) => void dispatch(walk.actions.complete("draft")) });
listener.startListening({
  matcher: isAnyOf(api.endpoints.finishCall.matchFulfilled),
  effect: (_a, { dispatch }) => void dispatch(walk.actions.complete("practice")),
});

const KEY = "revfloor.walk";

function loadWalk() {
  try {
    const raw = sessionStorage.getItem(KEY);
    if (raw) return { done: JSON.parse(raw) as Record<string, boolean> };
  } catch {
    /* storage unavailable */
  }
  return { done: {} };
}

export function makeStore() {
  const store = configureStore({
    reducer: {
      api: api.reducer,
      ledger: ledger.reducer,
      brief: brief.reducer,
      draft: draft.reducer,
      practiceLive: practiceLive.reducer,
      ui: ui.reducer,
      walk: walk.reducer,
    },
    preloadedState: { walk: loadWalk() },
    middleware: (gdm) => gdm().prepend(listener.middleware).concat(api.middleware),
  });
  store.subscribe(() => {
    try {
      sessionStorage.setItem(KEY, JSON.stringify(store.getState().walk.done));
      localStorage.setItem("revfloor.mode", store.getState().ui.mode);
    } catch {
      /* storage unavailable */
    }
  });
  return store;
}

export type AppStore = ReturnType<typeof makeStore>;
export type RootState = ReturnType<AppStore["getState"]>;
export type AppDispatch = AppStore["dispatch"];
export const useAppDispatch: () => AppDispatch = useDispatch;
export const useAppSelector: TypedUseSelectorHook<RootState> = useSelector;
