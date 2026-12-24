import { clock } from "./actions";
import type { Analysis, Cause } from "./engine";
import { STEP_NAME, type Dataset, type Settings } from "./types";

export const pct = (x: number) => `${(x * 100).toFixed(1)}%`;

export function byCustomer(a: Analysis): [string, string[]][] {
  const out = new Map<string, string[]>();
  for (const b of a.blades) if (b.status === "notify") out.set(b.customer, [...(out.get(b.customer) ?? []), b.serial]);
  return [...out].sort(([x], [y]) => x.localeCompare(y));
}

export function verdictOn(c: Cause, set: Settings): string {
  const where = c.step === "furnace" ? "in the failed run" : "in it";
  if (c.byHand) return "Taken off by hand. This is a judgement, not evidence.";
  if (c.cleared) return `Ruled out: ${c.clean} clean blades ${where}. A bad batch would look this clean ${pct(c.chance)} of the time.`;
  if (c.step === "furnace") return `Open: drift cannot be excluded for runs ${c.runs.join(", ")}.`;
  if (c.defects.length > 1) return `Open: ${c.defects.length} blades ${where} have the defect, so clean blades cannot rule it out.`;
  return `Open: ${c.clean} clean blades leave a ${pct(c.chance)} chance. The limit is ${set.wrongCallPct}%.`;
}

export function containmentRecord(ds: Dataset, set: Settings, a: Analysis): string {
  const defects = a.blades.filter((b) => b.status === "defect").map((b) => b.serial);
  const held = a.blades.filter((b) => b.status === "hold").map((b) => b.serial);
  const line = (xs: string[]) => (xs.length ? xs.join(", ") : "none");
  const notices = byCustomer(a);
  return [
    "CONTAINMENT RECORD",
    `Records up to: ${clock(ds)}`,
    `Defect: ${set.mode}`,
    `Blades with the defect: ${line(defects)}`,
    "",
    "CAUSES",
    ...a.causes.map((c) => `- ${STEP_NAME[c.step]} ${c.value}. ${verdictOn(c, set)}`),
    "",
    "INSPECTION STATIONS",
    ...a.stations.map((s) =>
      `- ${s.station}: found ${s.hits} of ${s.trials}, shows at least ${pct(s.bound)} detection. `
      + `${s.qualified ? "Enough to clear a suspect blade." : "Not enough to clear a suspect blade."}`
      + `${s.misses.length ? ` Missed ${s.misses.join(", ")}.` : ""}${s.voided ? ` ${s.voided} accepts void after a failed check.` : ""}`
      + `${s.inService ? "" : " Out of service until it passes a check."}`),
    "",
    `HOLD IN HOUSE (${held.length})`,
    line(held),
    "",
    "CUSTOMER NOTICES",
    ...(notices.length ? notices : [["none", []] as [string, string[]]]).flatMap(([customer, serials]) => serials.length ? [
      `To: ${customer}`,
      `We have found ${set.mode.toLowerCase()} in a blade from related production. ${serials.length} blades we shipped to you`,
      "cannot yet be shown to be free of it. Please set these aside and do not install them:",
      serials.join(", "),
      "",
    ] : ["none", ""]),
    "ORDERS RELEASED",
    line(ds.orders.filter((o) => o.released).map((o) => `${o.id} (${o.qty} x ${o.part}, ${o.customer})`)),
    "",
    "ASSUMPTIONS",
    `- A bad batch shows the defect in at least 1 blade in ${set.oneIn}.`,
    `- A cause is ruled out when a bad batch would look this clean at most ${set.wrongCallPct}% of the time.`,
    "- A suspect blade is cleared only by a station with 90% detection shown at 95% confidence.",
    "",
    "Approved by: ____________________   Date: ____________",
    "",
  ].join("\n");
}
