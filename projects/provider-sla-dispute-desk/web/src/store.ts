import type { Inputs } from "./engine/load";
import { SAMPLE_CONTRACT, SAMPLE_HISTORY, SAMPLE_REPORT, SAMPLE_TODAY } from "./engine/sample";
import type { RuleId } from "./engine/types";

export interface GivenUp {
  dropped: RuleId[];
  conceded: string[];
}
export interface Desk {
  inputs: Inputs;
  own: boolean;
  today: string;
  selected: string | null;
  givenUp: Record<string, GivenUp>;
}

export const sampleInputs: Inputs = { contract: SAMPLE_CONTRACT, history: SAMPLE_HISTORY, report: SAMPLE_REPORT };
export const sampleDesk = (): Desk => ({ inputs: sampleInputs, own: false, today: SAMPLE_TODAY, selected: null, givenUp: {} });

const KEY = "sla-desk-1";

export function restore(): Desk {
  try {
    const saved = JSON.parse(sessionStorage.getItem(KEY) ?? "null") as Desk | null;
    if (saved) return { ...sampleDesk(), ...saved, inputs: saved.own ? saved.inputs : sampleInputs };
  } catch {
    // Storage may be blocked or hold something older; the sample is always a valid start.
  }
  return sampleDesk();
}

export function save(desk: Desk): void {
  try {
    sessionStorage.setItem(KEY, JSON.stringify(desk.own ? desk : { ...desk, inputs: null }));
  } catch {
    // A full or blocked store only means a reload starts from the sample.
  }
}
