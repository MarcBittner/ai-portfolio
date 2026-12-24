import { useCallback, useEffect, useState } from "react";
import { day } from "./domain/dates";
import { type Decisions, NO_DECISIONS } from "./domain/reconcile";
import { DEFAULT_RULES, type Rules } from "./domain/rules";
import { type FileKind, SAMPLE_DATE, sampleFiles } from "./domain/sample";

export interface State {
  today: number;
  files: Record<FileKind, string>;
  mine: FileKind[];
  rules: Rules;
  decisions: Decisions;
  pins: Record<string, number>;
}
const KEY = "terminal-wave-release-desk/1";

export const fresh = (): State => ({
  today: day(SAMPLE_DATE)!, files: sampleFiles(), mine: [], rules: DEFAULT_RULES, decisions: NO_DECISIONS, pins: {},
});

function restore(): State {
  try {
    const saved = sessionStorage.getItem(KEY);
    if (saved) return { ...fresh(), ...(JSON.parse(saved) as State) };
  } catch {
    // Storage can be switched off or hold text from an older version: the sample is always a good start.
  }
  return fresh();
}

export function useDesk() {
  const [state, setState] = useState(restore);
  const [kept, setKept] = useState(true);
  useEffect(() => {
    try {
      sessionStorage.setItem(KEY, JSON.stringify(state));
      setKept(true);
    } catch {
      try { sessionStorage.removeItem(KEY); } catch { /* Storage is switched off, so there is nothing to remove. */ }
      setKept(false);
    }
  }, [state]);
  const patch = useCallback((p: Partial<State>) => setState((s) => ({ ...s, ...p })), []);
  const decide = useCallback((p: Partial<Decisions>) => setState((s) => ({ ...s, decisions: { ...s.decisions, ...p } })), []);
  return { state, kept, patch, decide, reset: () => setState(fresh()) };
}
