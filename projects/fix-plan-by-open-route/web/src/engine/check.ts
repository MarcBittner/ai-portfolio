import { buildModel } from "./graph";
import { wideV4, wideV6 } from "./net";
import type { Ticket, World } from "./parse";
import { exposure, showDay, type Exposure, type Plan, type Planned } from "./plan";

export interface Checked { ticket: Ticket; state: "proven" | "open" | "unproven"; evidence: string }
export interface Report { items: Checked[]; after: Exposure }
/** Planned tickets that the Friday files do not call done. */
export const notReported = (p: Plan, r: Report): Planned[] => p.chosen.filter((t) => !r.items.some((x) => x.ticket.id === t.id));

type Finding = Omit<Checked, "ticket">;

/** Holds each ticket that says done against the files. `before` tells which host a vanished finding was on. */
export function checkWork(now: World, before: World): Report {
  const items = now.tickets.filter((t) => t.status === "done").map((ticket): Checked => {
    const all = ticket.targets.flatMap((x) => (ticket.kind === "patch" ? patched(now, before, ticket, x) : [one(now, before, ticket, x)]));
    if (!all.length) return { ticket, state: "unproven", evidence: "The ticket names nothing that could be checked." };
    const worst = all.find((x) => x.state === "open") ?? all.find((x) => x.state === "unproven");
    return { ticket, ...(worst ?? { state: "proven", evidence: [...new Set(all.map((x) => x.evidence))].join(" ") }) };
  });
  return { items, after: exposure(buildModel(now), []) };
}

/** One finding number can be on several machines; each of them needs its own proof. */
function patched(now: World, before: World, t: Ticket, target: string): Finding[] {
  const hosts = [...new Set([...now.findings, ...before.findings].filter((f) => f.id === target).map((f) => f.host))];
  if (!hosts.length) return [{ state: "unproven", evidence: `${target} is in neither scan, so nothing shows where it was or that it is gone.` }];
  return hosts.map((host): Finding => {
    const still = now.findings.some((f) => f.id === target && f.host === host);
    const name = now.hosts.find((h) => h.id === host)?.name ?? before.hosts.find((h) => h.id === host)?.name ?? host;
    if (!now.hosts.some((h) => h.id === host)) return { state: "proven", evidence: `${name} no longer exists in instances.json.` };
    const at = now.scanned.get(host);
    if (!at) return { state: "unproven", evidence: `scan.csv has no row for ${name}.` };
    if (at.slice(0, 10) <= t.doneAt.slice(0, 10)) return { state: "unproven", evidence: `scan.csv: ${name} was last scanned ${showDay(at)}. The ticket was closed ${showDay(t.doneAt)}, so no scan has seen the fix.` };
    return still ? { state: "open", evidence: `scan.csv: ${target} is still on ${name} in the scan of ${showDay(at)}.` }
      : { state: "proven", evidence: `scan.csv: ${name} was scanned ${showDay(at)}, after the fix, and ${target} is gone.` };
  });
}

function one(now: World, before: World, t: Ticket, target: string): Finding {
  if (t.kind === "close-port") {
    const cut = target.lastIndexOf(":");
    const group = target.slice(0, cut), port = Number(target.slice(cut + 1));
    const rules = now.rules.get(group);
    if (!rules) return { state: "unproven", evidence: `${group} is not in security-groups.json.` };
    const open = rules.filter((r) => port >= r.from && port <= r.to).flatMap((r) => [...r.v4.filter(wideV4), ...r.v6.filter(wideV6)]);
    if (!open.length) return { state: "proven", evidence: `security-groups.json: ${group} no longer lets the internet in on port ${port}.` };
    const half = open.every((x) => x.includes(":")) ? " The IPv4 rule is gone, the IPv6 rule is not." : "";
    return { state: "open", evidence: `security-groups.json: ${group} still admits ${[...new Set(open)].join(", ")} on port ${port}.${half}` };
  }
  if (t.kind === "require-mfa") {
    const u = now.users.find((x) => x.name === target);
    if (!u) return before.users.some((x) => x.name === target)
      ? { state: "proven", evidence: `iam.json: the account ${target} no longer exists.` } : { state: "unproven", evidence: `${target} is not in iam.json.` };
    if (now.notes.some((n) => n.startsWith(`The account ${target} is not in credential-report.csv`))) return { state: "unproven", evidence: `credential-report.csv has no row for ${target}.` };
    return u.noMfa ? { state: "open", evidence: `credential-report.csv: mfa_active is still not true for ${target}.` }
      : { state: "proven", evidence: `credential-report.csv: ${target} can no longer sign in with a password alone.` };
  }
  const has = (w: World) => [...w.roles, ...w.users].some((p) => p.policies.some((x) => x.item === target));
  if (has(now)) return { state: "open", evidence: `iam.json: the policy ${target} is still attached.` };
  return has(before) ? { state: "proven", evidence: `iam.json: the policy ${target} is no longer attached.` }
    : { state: "unproven", evidence: `${target} is in neither set of files.` };
}
