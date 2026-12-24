import type { RowState, SliceState } from "./types";

const dollars = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });
export const money = (v: number) => dollars.format(v);

export const campuses: Record<string, string> = {
  EAST: "Eastmere College",
  HARP: "Harrow Point Community College",
  TAMS: "Tamsin Valley College",
};

export const stateNames: Record<RowState, string> = {
  "in-step": "In step",
  "not-arrived": "Not arrived",
  "does-not-fit": "Does not fit",
  "changed-behind": "Changed behind the facade",
};

export function verdict(s: SliceState): { stamp: string; good: boolean; text: string } {
  const failed = s.gate.checks.filter((c) => !c.pass).length;
  const open = failed === 1 ? "One check fails" : `${failed} checks fail`;
  if (s.owner === "old")
    return s.gate.open
      ? { stamp: "Ready to switch", good: true, text: "Every check passes. Writes can move to the new service." }
      : { stamp: "Not yet", good: false, text: `${open}. The writes stay on the old system.` };
  return s.gate.open
    ? { stamp: "Way back is open", good: true, text: "DB2 holds everything the new service has saved. Switching back would lose nothing." }
    : { stamp: "Way back is closed", good: false, text: `${open}. Switching back now would lose or damage a saved record.` };
}

export const steps = [
  { do: "Press Match the old rule", see: "The traffic is replayed and the answers agree" },
  { do: "Press Switch writes to the new service", see: "The new service owns the writes" },
  { do: "Press Save certification", see: "A withdrawal is saved, then the relay stops" },
  { do: "Press Switch back to the old system", see: "Refused, with the student and the amount" },
  { do: "Press Restart the relay", see: "The change arrives and the way back opens" },
];

/** The step the visitor is at, 0 to 4, or 5 when the path is done. */
export function currentStep(s: SliceState): number {
  if (s.owner === "old") {
    if (s.epoch > 1) return steps.length;
    return s.gate.open ? 1 : 0;
  }
  const since = s.journal.slice(0, s.journal.findIndex((j) => j.kind === "switch") >>> 0);
  if (!s.relay.up) return since[0]?.kind === "refused" ? 4 : 3;
  return since.some((j) => j.kind === "stopped") ? steps.length : 2;
}
