import type { Counts, Note, Outcome, Replay, Sent } from "./api";

export const OUTCOME: Record<Outcome, string> = {
  wrong_patient: "Wrong patient", wrong_visit: "Wrong visit", refused: "Refused by the EHR", held: "Held for a person",
  unchecked: "Not checked", right: "Right visit",
};
export const ORDER = Object.keys(OUTCOME) as Outcome[];

export const notes = (n: number) => (n === 1 ? "1 note" : `${n} notes`);
export const wrong = (c: Counts) => c.wrong_patient + c.wrong_visit;

export function sortNotes(list: Note[]): Note[] {
  return [...list].sort((a, b) => ORDER.indexOf(a.outcome) - ORDER.indexOf(b.outcome) || a.id.localeCompare(b.id, "en", { numeric: true }));
}

export function headline(r: Replay): string {
  const { run } = r;
  const bad = wrong(run.counts);
  const accepted = `The EHR accepted ${run.accepted} of ${notes(run.total)}.`;
  if (run.counts.unchecked === run.accepted && run.accepted > 0) return `${accepted} Nobody has checked where they landed.`;
  if (!bad) return `${accepted} None is misfiled.`;
  const p = run.counts.wrong_patient;
  if (p === bad) return `${accepted} ${bad} of them ${bad === 1 ? "is" : "are"} in another patient's chart.`;
  return `${accepted} ${bad} of them ${bad === 1 ? "is" : "are"} on the wrong visit${p ? `, ${p} in another patient's chart` : ""}.`;
}

export function repairLine(sent: Sent | null, total: number): string {
  if (!total) return "No message to send.";
  if (!sent) return `${total} messages are ready. Nothing is sent yet.`;
  const c = sent.counts;
  if (sent.stopped) {
    const at = sent.messages.findIndex((m) => m.status === "unknown") + 1;
    return `The line was lost. ${c.confirmed} confirmed, message ${at} got no answer, ${c.waiting} not sent.`;
  }
  return c.confirmed === total ? `All ${total} messages are confirmed.` : `${c.confirmed} confirmed, ${c.refused} refused, ${c.waiting} not sent.`;
}
