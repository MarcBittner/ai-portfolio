import { compute, fresh, type State } from "./core/desk";

const KEY = "first-hris-load-desk:1";

/** The work lives in this tab only, so a server restart loses nothing and no visitor sees another's. */
export function restore(): State {
  try {
    const raw = sessionStorage.getItem(KEY);
    if (raw) {
      const state = JSON.parse(raw) as State;
      compute(state);
      return state;
    }
  } catch { /* A damaged or older save is not worth an error page: start from the sample. */ }
  return fresh();
}
export function save(state: State): boolean {
  try { sessionStorage.setItem(KEY, JSON.stringify(state)); return true; } catch { return false; }
}
