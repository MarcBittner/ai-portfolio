import type { Agenda, Brief, Decision, Desk, Plan, Resource, Row } from "./types";

export const usd = (n: number) => (Math.round(n) < 0 ? "-$" : "$") + Math.abs(Math.round(n)).toLocaleString("en-US");
export const short = (n: number) => {
  const a = Math.abs(n);
  const s = a >= 999_500 ? `$${(a / 1e6).toFixed(2)}M` : a >= 1000 ? `$${Math.round(a / 1000)}k` : `$${Math.round(a)}`;
  return n < 0 && s !== "$0" ? `-${s}` : s;
};
export const amount = (r: Resource, n: number) => (r === "funds" ? usd(n) : `${n} ${n === 1 ? "day" : "days"}`);
export const list = (xs: string[]) => (xs.length < 2 ? (xs[0] ?? "") : `${xs.slice(0, -1).join(", ")} and ${xs[xs.length - 1]}`);

const MOST: Record<string, number> = { days: 5000, "%": 100, $: 1e9, h: 1e8 };
/** Why a typed number cannot be used, or an empty string. The server checks the same limits again. */
export function wrongNumber(text: string, unit: string, max = MOST[unit] ?? 1e9): string {
  const plain = text.replace(/[$,%\s]/g, "");
  if (!/^\d+(\.\d+)?$/.test(plain)) return "Type a number of zero or more.";
  if (unit === "days" && !Number.isInteger(Number(plain))) return "Type whole days.";
  return Number(plain) > max ? `The most this field takes is ${max.toLocaleString("en-US")}.` : "";
}

export const INCIDENT_DAYS = 12;
export const WORD: Record<Decision, string> = { fund: "Fund", hold: "Hold", merge: "Merge", stop: "Stop", none: "No plan" };
const ORDER: Decision[] = ["fund", "hold", "merge", "stop", "none"];
export const inOrder = (rows: Row[]) =>
  [...rows].sort((a, b) => ORDER.indexOf(a.decision) - ORDER.indexOf(b.decision) || b.value.claimed - a.value.claimed);

const withAgenda = (d: Desk, change: Partial<Agenda>): Desk => ({ ...d, agenda: { ...d.agenda, ...change } });
const room = (d: Desk, r: Resource, n: number) => withAgenda(d, { capacity: { ...d.agenda.capacity, [r]: n } });

export const setRoom = room;
export const addRoom = (d: Desk, r: Resource, n: number) => room(d, r, d.agenda.capacity[r] + n);

export function startIncident(d: Desk): Desk {
  if (d.incident) return d;
  const taken = Math.min(INCIDENT_DAYS, d.agenda.capacity.security);
  return { ...addRoom(d, "security", -taken), incident: taken };
}
export const endIncident = (d: Desk): Desk => ({ ...addRoom(d, "security", d.incident), incident: 0 });

export const putIn = (d: Desk, ids: string[]) => withAgenda(d, {
  force: [...new Set([...d.agenda.force, ...ids])], out: d.agenda.out.filter((x) => !ids.includes(x)),
});
export const keepOut = (d: Desk, id: string) => withAgenda(d, {
  out: [...new Set([...d.agenda.out, id])], force: d.agenda.force.filter((x) => x !== id),
});
export const letDecide = (d: Desk, id: string) => withAgenda(d, {
  force: d.agenda.force.filter((x) => x !== id), out: d.agenda.out.filter((x) => x !== id),
});
export const clearChoices = (d: Desk) => withAgenda(d, { force: [], out: [] });

export const record = (d: Desk, p: Plan): Desk => ({
  ...d, recorded: { inputs: d.agenda, decisions: Object.fromEntries(p.asks.map((r) => [r.id, r.decision])) },
});

export function steps(p: Plan) {
  const t = p.totals;
  const rows = [
    { label: "Claimed by sponsors", note: "All asks added up, a year", total: true, value: t.claimed },
    { label: "Not backed by hours or cash", note: "Hours, saving, adoption and rate give less", value: -t.not_in_hours },
    { label: "Time freed, but no cash lever", note: "Nobody named a contractor, a role or a contract that goes", value: -t.no_lever },
    { label: "Not proven yet", note: "Estimates, and results with no baseline", value: -t.unproven },
    { label: "Stands on its own evidence", note: "Before anything competes for a team", total: true, value: t.alone },
  ];
  if (p.status === "ok") rows.push(
    { label: "Not in this plan", note: "Held, merged or stopped", value: -t.not_funded },
    { label: "Same saving counted twice", note: "Funded asks that share hours or a contract", value: -t.twice },
    { label: "Stands up in this plan", note: "What the committee can put its name to, a year", total: true, value: t.stands_funded });
  let at = 0;
  return rows.map((r) => {
    const from = r.total ? 0 : at;
    at = r.total ? r.value : at + r.value;
    return { ...r, total: !!r.total, left: Math.min(from, at), width: Math.abs(at - from) };
  });
}

export const briefText = (b: Brief) =>
  [b.opening, ...(b.promises ? [b.promises] : []), ...b.lines.map((x) => `${WORD[x.decision].toUpperCase()}: ${x.name}. ${x.text} Next: ${x.next}`)].join("\n\n");
