import { isDate, loadDb, type Csvs } from "./engine/data";
import { SAMPLE_CSVS, SAMPLE_DATE, SCENARIOS, type Case, type Trigger } from "./engine/samples";

export type Work = { ask: string; query: string; cases: Case[]; trigger: Trigger };
export type State = { tab: string; date: string; csvs: Csvs; work: Record<string, Work> };

const KEY = "poc-query-proof-desk";

export const fresh = (): State => ({
  tab: SCENARIOS[0].id,
  date: SAMPLE_DATE,
  csvs: SAMPLE_CSVS,
  work: Object.fromEntries(SCENARIOS.map((s) => [s.id, { ask: s.ask, query: s.query, cases: s.cases, trigger: s.trigger }])),
});

const text = (v: unknown): v is string => typeof v === "string";

/** Accepts only a complete state, so an old or damaged copy falls back to the sample. */
export function revive(raw: string | null): State {
  try {
    const s = JSON.parse(raw ?? "") as State;
    const ok =
      SCENARIOS.some((x) => x.id === s.tab) && text(s.date) && isDate(s.date) &&
      Object.keys(SAMPLE_CSVS).every((k) => text(s.csvs[k as keyof Csvs])) && loadDb(s.csvs).db !== null &&
      SCENARIOS.every(({ id }) => {
        const w = s.work[id];
        return text(w.query) && text(w.ask) && ["every-day", "on-join", "on-join-undo"].includes(w.trigger) &&
          Array.isArray(w.cases) && w.cases.every((c) => text(c.personId) && text(c.why) && typeof c.expect === "boolean");
      });
    return ok ? s : fresh();
  } catch {
    return fresh();
  }
}

export const load = (): State => {
  try { return revive(sessionStorage.getItem(KEY)); } catch { return fresh(); }
};
export const save = (s: State) => {
  // Private windows and full storage refuse the write. The page still works, it only forgets on reload.
  try { sessionStorage.setItem(KEY, JSON.stringify(s)); } catch { /* see above */ }
};
