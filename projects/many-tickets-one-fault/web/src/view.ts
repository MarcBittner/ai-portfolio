import type { Fault, Rehearsal, Report } from "./types";

export const count = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;

/** Devices that a fault stops and that nobody has reported yet. */
export const silent = (f: Fault) => f.devices.filter((d) => !d.ticket).length;

export function headline(r: Report): string {
  const waiting = r.tickets.filter((t) => t.state === "fault").length;
  const clean = r.tickets.filter((t) => t.state === "clean").length;
  if (!r.faults.length) return `No network fault left. ${clean ? `${count(clean, "ticket")} to work at the desk.` : ""}`.trim();
  const desk = clean ? ` ${count(clean, "ticket")} ${clean === 1 ? "has" : "have"} nothing to do with the network.` : "";
  return `${count(waiting, "ticket")} ${waiting === 1 ? "comes" : "come"} from ${count(r.faults.length, "network fault")}.${desk}`;
}

export function advice(f: Fault): string {
  const quiet = silent(f);
  const gain = [f.tickets.length ? `closes ${count(f.tickets.length, "ticket")}` : "",
    quiet ? `helps ${count(quiet, "device")} nobody has reported yet` : ""].filter(Boolean).join(" and ");
  const place = f.visit ? `You have to go there: ${f.where}.` : `You can do it from your desk, on ${f.fix?.target === "DHCP" ? "the DHCP server" : f.fix?.target ?? f.where}.`;
  return `Fixing it ${gain}. ${place}`;
}

export const VERDICTS: Record<Rehearsal["verdict"], string> = {
  safe: "Safe to type",
  step: "Breaks nothing, but closes no ticket by itself",
  refused: "Do not type this",
  no_effect: "This changes nothing",
  not_tested: "Not tested: a line was not understood",
};

/** Same phrases for many devices become one line. */
export function reasons(r: Rehearsal): { why: string; assets: string[] }[] {
  const by = new Map<string, string[]>();
  for (const b of r.broken) by.set(b.why, [...(by.get(b.why) ?? []), b.asset]);
  return [...by].map(([why, assets]) => ({ why, assets }));
}

/** Odd ports on top, even ports below, as on the front of a switch. */
export const portNumber = (name: string) => name.replace(/^.*\//, "");
