import type { Badge, Plan, Reg } from "./types";

export interface LookupError {
  name: string;
  what: "no badge" | "two badges" | "badge for someone not coming";
}

/**
 * What VLOOKUP between the two sheets does, on the email or on the confirmation number: each registered row takes the
 * first badge with its key, prints if there is none, reprints if the name differs; a badge whose key is no longer registered is pulled.
 * People still in question are left out, and so are those only on the client's list.
 */
export function lookupBy(key: "email" | "conf", regs: Reg[], badges: Badge[], plan: Plan): LookupError[] {
  if (plan.incomplete || !badges.some((b) => b[key])) return [];
  const ownerOfRow = new Map<number, string>(), ownerOfBadge = new Map<number, string>();
  for (const p of plan.people) {
    p.regRows.forEach((r) => ownerOfRow.set(r, p.key));
    [p.keep, ...p.pull].forEach((b) => b && ownerOfBadge.set(b.row, p.key));
  }
  const keyOf = (x: Reg | Badge) => x[key].trim().toLowerCase();
  const firstWith = new Map<string, Badge>();
  for (const b of badges) if (!firstWith.has(keyOf(b))) firstWith.set(keyOf(b), b);
  const live = regs.filter((r) => r.state === "live");
  const onTable = new Set(badges.map((b) => b.row));
  const tally = new Map<string, number>();
  const add = (who: string | undefined) => who && tally.set(who, (tally.get(who) ?? 0) + 1);
  for (const r of live) {
    const found = keyOf(r) ? firstWith.get(keyOf(r)) : undefined;
    if (found && found.name.toLowerCase().trim() === `${r.shown || r.first} ${r.last}`.toLowerCase()) continue;
    if (found) onTable.delete(found.row);
    add(ownerOfRow.get(r.row));
  }
  const registered = new Set(live.map(keyOf));
  for (const b of badges) if (onTable.has(b.row) && registered.has(keyOf(b))) add(ownerOfBadge.get(b.row));

  const out: LookupError[] = [];
  for (const p of plan.people) {
    if (p.action === "ask" || !p.regRows.length) continue;
    const n = tally.get(p.key) ?? 0, want = p.next ? 1 : 0;
    if (n < want) out.push({ name: p.name, what: "no badge" });
    else if (n > 0 && !want) out.push({ name: p.name, what: "badge for someone not coming" });
    else if (n > want) out.push({ name: p.name, what: "two badges" });
  }
  return out;
}
