import type { RowState, SliceState } from "./types";

const dollars = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });
export const money = (v: number) => dollars.format(v);

/** Both answers for one part-time request, written out so that a reader can check them. */
export function workedOut(c: { annual: number; credits: number; old: number; new: number }): string {
  const cut = (Math.floor((c.credits * 1000) / 12) / 1000).toFixed(3);
  return `The first one worked out: half of ${money(c.annual)} is ${money(c.annual / 2)}. Old: times ${cut} is ${money(c.old)}. New: times ${c.credits} / 12 is ${money(c.new)}.`;
}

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
  "Match the old rule",
  "Switch writes to the new service",
  "Save a withdrawal, stop the relay",
  "Try to switch back",
  "Restart the relay",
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

export type Press = "match" | "to-new" | "withdraw" | "to-old" | "restart" | "replay" | null;

/** What to press now, on the guided path or back onto it. Step is null when the visitor has left the path or finished it. */
export function next(s: SliceState): { step: number | null; press: Press; text: string } {
  const step = currentStep(s);
  if (s.owner === "old") {
    if (!s.relay.up) return { step: null, press: "restart", text: "The relay has stopped, so the new database may miss a change. Start it again first." };
    if (s.evidence.differences.some((d) => d.cause === "arithmetic" && !d.accepted))
      return { step: 1, press: "match", text: "The two systems round part-time awards differently. Make the new service cut decimals like the old program, then compare again." };
    if (!s.gate.open) return { step: null, press: "replay", text: "The rule is settled, but the requests compared so far are not enough. Replay the full term." };
    if (step >= steps.length) return { step: null, press: null, text: "You are back on the old system and no saved record was lost. Reset the sample to walk the path again." };
    return { step: 2, press: "to-new", text: "Every check passes. Let the new service take the writes. DB2 gets a copy of each one, because the payment run still reads it." };
  }
  if (!s.relay.up)
    return step === 3
      ? { step: 4, press: "to-old", text: "The withdrawal is saved in the new service only. DB2 would still pay the student. Try to go back now." }
      : { step: 5, press: "restart", text: "Going back is refused while DB2 still holds the old award. Restart the relay so the change reaches DB2." };
  const stuck = s.rows.find((r) => r.state === "changed-behind") ?? s.rows.find((r) => r.state === "does-not-fit");
  if (stuck?.state === "changed-behind")
    return { step: null, press: null, text: `${stuck.studentId} was changed in DB2 directly. Choose which value to keep, in the table of students below.` };
  if (stuck) return { step: null, press: null, text: `DB2 cannot hold what was saved for ${stuck.studentId}. Save a value that fits, in the form below.` };
  if (step >= steps.length)
    return { step: null, press: null, text: "Path done: the change arrived and nothing was lost. Next, press Save certification below: DB2 cannot hold its 7.5 credits. Or run the old job by hand." };
  return { step: 3, press: "withdraw", text: "Now something goes wrong. A student withdraws, the new service saves it, and the relay stops before it tells DB2." };
}
