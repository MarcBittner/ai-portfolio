import type { Pod } from "./importer";
import { openValue, type Data } from "./parse";
import type { Deal, Plan } from "./plan";

export type ProofRow = {
  id: string; title: string; room: number; podRoom: number; open: number; podOpen: number;
  result: "ties" | "differs" | "missing" | "held" | "archive"; missing: string[];
};
export type Proof = {
  rows: ProofRow[]; ties: boolean; gate: "go" | "exceptions" | "no-go"; blockers: string[]; exceptions: { id: string; text: string }[];
  totals: { room: number; podRoom: number; open: number; podOpen: number };
};

const sum = (ns: number[]) => ns.reduce((a, b) => a + b, 0);

/** Works out the expected figures from the old records and the decisions, not from the load files, so a mistake in the files shows. */
export function prove(plan: Plan, data: Data, pod: Pod): Proof {
  const released = new Map(data.agreements.map((a) => [a.no, a.released]));
  const openBy = new Map<string, number>();
  for (const o of data.orders) openBy.set(o.order, (openBy.get(o.order) ?? 0) + openValue(o));

  const row = (d: Deal): ProofRow => {
    const agreements = d.agreements.length ? d.agreements.map((a) => a.no) : [d.id];
    const orders = [...new Set(d.orders.map((o) => o.order))];
    const room = d.kind === "agreement" ? d.cap - sum(d.agreements.map((a) => released.get(a.no)!)) : 0;
    const moves = plan.choices.orders === "move" && (d.kind === "agreement" || d.kind === "orders");
    const open = moves ? sum(orders.map((o) => openBy.get(o)!)) : 0;
    const podRoom = sum(agreements.map((n) => (pod.agreements[n] ? pod.agreements[n].limit - pod.agreements[n].released : 0)));
    const podOpen = sum(orders.map((o) => pod.orders[o]?.value ?? 0));
    const missing = [
      ...d.legs.filter((l) => !pod.agreements[l.number]).map((l) => `agreement ${l.number}`),
      ...(moves ? orders.filter((o) => openBy.get(o)! > 0 && !pod.orders[o]).map((o) => `order ${o}`) : []),
      ...(d.loadsContract && !pod.contracts[d.id] ? [`contract ${d.id}`] : []),
    ];
    const equal = room === podRoom && open === podOpen;
    return { id: d.id, title: d.title, room, podRoom, open, podOpen, missing,
      result: missing.length ? "missing" : !equal ? "differs" : d.kind === "held" ? "held" : d.kind === "skip" ? "archive" : "ties" };
  };

  const rows = plan.deals.map(row);
  const wrong = rows.filter((r) => r.result === "differs"), missing = rows.filter((r) => r.result === "missing");
  const ties = rows.length > 0 && !wrong.length && !missing.length;
  const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;
  const blockers = [
    ...(rows.length ? [] : ["There is nothing to load"]),
    ...(plan.undecided ? [`${plural(plan.undecided, "decision is", "decisions are")} still open`] : []),
    ...(missing.length ? [`${plural(missing.length, "deal is", "deals are")} not fully in the test environment`] : []),
    ...(wrong.length ? [`${plural(wrong.length, "deal does", "deals do")} not tie to the old records`] : []),
  ];
  const exceptions = plan.deals.flatMap((d) => [
    ...(d.kind === "held" ? [{ id: d.id, text: "Held back. Buyers keep using the old system for it" }] : []),
    ...(d.aboveSigned ? [{ id: d.id, text: "Loads more than was signed. The contract owner must approve it" }] : []),
    ...(d.kind === "agreement" && !d.contract ? [{ id: d.id, text: "No signed contract on file. Find it or approve the agreement without one" }] : []),
  ]);
  return {
    rows, ties, blockers, exceptions, gate: blockers.length ? "no-go" : exceptions.length ? "exceptions" : "go",
    totals: { room: sum(rows.map((r) => r.room)), podRoom: sum(rows.map((r) => r.podRoom)), open: sum(rows.map((r) => r.open)), podOpen: sum(rows.map((r) => r.podOpen)) },
  };
}
