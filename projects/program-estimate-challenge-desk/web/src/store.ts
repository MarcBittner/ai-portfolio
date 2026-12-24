import { useEffect, useState } from 'react';
import { parse, toCsv } from './csv';
import type { Decisions, Program } from './rules';
import { SAMPLE_CSV, SAMPLE_DATE } from './sample';

export interface State {
  date: string;
  programs: Program[];
  decisions: Decisions;
  sure: Record<string, number>;
  /** The visitor loaded these figures; they are not the invented sample. */
  own: boolean;
}

const KEY = 'estimate-desk-1';

export function fresh(): State {
  const r = parse(SAMPLE_CSV);
  if (!r.ok) throw new Error(r.errors.join(' '));
  return { date: SAMPLE_DATE, programs: r.programs, decisions: {}, sure: {}, own: false };
}

/** Saved figures go through the same reader as a pasted table, so a damaged save falls back to the sample. */
export function restore(raw: string | null): State {
  try {
    const s = JSON.parse(raw ?? '');
    const r = parse(s.csv);
    if (r.ok && /^\d{4}-\d\d-\d\d$/.test(s.date) && !Number.isNaN(Date.parse(s.date))) {
      const known = Object.entries(s.decisions ?? {}).filter(([, d]) => d && typeof d === 'object' && 'on' in d && 'kind' in d);
      return { date: s.date, programs: r.programs, decisions: Object.fromEntries(known) as Decisions, sure: s.sure ?? {}, own: s.own === true };
    }
  } catch {
    // fall through to the sample
  }
  return fresh();
}

export const save = (s: State) => JSON.stringify({ date: s.date, csv: toCsv(s.programs), decisions: s.decisions, sure: s.sure, own: s.own });

export function useDesk() {
  const [state, set] = useState<State>(() => {
    try { return restore(localStorage.getItem(KEY)); } catch { return fresh(); }
  });
  useEffect(() => {
    try { localStorage.setItem(KEY, save(state)); } catch { /* private window: the desk still works until it is closed */ }
  }, [state]);
  return [state, set] as const;
}
