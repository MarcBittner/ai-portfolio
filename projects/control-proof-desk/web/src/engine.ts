import type { FileName, Records, Row } from "./records";

export type ControlId = "C1" | "C2" | "C3" | "C4" | "C5" | "C6";
export type Verdict = "works" | "past" | "fails" | "cannot_tell";
export type Fact = { text: string; file?: FileName; line?: number };
export type Finding = {
  key: string; control: ControlId; kind: string; subject: string; title: string; facts: Fact[];
  likelihood: number; impact: number; score: number; why: string;
  past: boolean; incident: boolean; fix: string; ask: string; kept?: boolean;
};
export type ControlResult = { id: ControlId; verdict: Verdict; checked: string; findings: Finding[]; notes: string[] };

export const HOUR = 3600000, DAY = 24 * HOUR;
export const RULES = { leaverHours: 24, removalDays: 7, stopTestDays: 180 };

export const CONTROLS: Record<ControlId, { name: string; ref: string; rule: string; why: string }> = {
  C1: { name: "Leavers lose all access", ref: "ISO 27001 A.5.18",
    rule: "Each account of a person who left is disabled within 24 hours, in all systems in the export.",
    why: "Compares HR leaving times with each account, not with the offboarding ticket." },
  C2: { name: "Privileged access is reviewed each quarter", ref: "ISO 27001 A.8.2",
    rule: "Admin accounts held for the whole of the last finished quarter were reviewed in it, by somebody else, and no removal has been open for more than 7 days.",
    why: "Compares review sign-offs with the admin accounts that exist." },
  C3: { name: "AI agents are listed and owned", ref: "ISO 42001 A.4.2, A.3.2",
    rule: "Agents that act in the log are in the inventory, and their owner still works here.",
    why: "Compares the agent log with the AI inventory and HR." },
  C4: { name: "AI agents use approved tools only", ref: "ISO 42001 A.9.4",
    rule: "Since its last recorded change, an agent has used no tool outside its approved list.",
    why: "Compares each logged action with the approved tools." },
  C5: { name: "AI impact assessments are current", ref: "ISO 42001 A.5.2",
    rule: "Each running agent has an impact assessment that is not older than its last change.",
    why: "Compares the assessment date with the change date." },
  C6: { name: "AI agents stop when told to", ref: "ISO 42001 A.6.2.6",
    rule: "Each running agent had a stop test in the last 180 days, and did nothing after its stop limit.",
    why: "Reads what the agent did after the stop command." },
};
export const CONTROL_IDS = Object.keys(CONTROLS) as ControlId[];

const DATE = { timeZone: "UTC", day: "numeric", month: "short", year: "numeric" } as const;
const dayTime = new Intl.DateTimeFormat("en-GB", { ...DATE, hour: "2-digit", minute: "2-digit" }), dayOnly = new Intl.DateTimeFormat("en-GB", DATE);
export const when = (t: number) => dayTime.format(t);
export const day = (t: number) => dayOnly.format(t);
export const plural = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;
export function span(ms: number): string {
  const min = Math.floor(ms / 60000);
  if (min < 120) return plural(min, "minute");
  return min < 48 * 60 ? plural(Math.floor(min / 60), "hour") : plural(Math.floor(min / 1440), "day");
}
export const lower = (s: string) => s.trim().toLowerCase();
export const accountId = (r: Row) => `${r.v.system}/${r.v.account}`;

export function quarterBefore(t: number) {
  const d = new Date(t);
  const q = Math.floor(d.getUTCMonth() / 3);
  const start = Date.UTC(d.getUTCFullYear(), q * 3 - 3, 1), end = Date.UTC(d.getUTCFullYear(), q * 3, 1);
  const s = new Date(start);
  return { start, end, name: `${s.getUTCFullYear()}-Q${s.getUTCMonth() / 3 + 1}`, nextEnd: Date.UTC(d.getUTCFullYear(), q * 3 + 3, 1) };
}

export function peopleIndex(rows: Row[]) {
  const byEmail = new Map<string, Row[]>();
  for (const p of rows) for (const e of p.list.emails) byEmail.set(lower(e), [...(byEmail.get(lower(e)) ?? []), p]);
  const of = (email: string) => byEmail.get(lower(email)) ?? [];
  const here = (p: Row, t: number) => p.t.joined_at! <= t && (p.t.left_at === null || p.t.left_at > t);
  return { of, here, present: (email: string, t: number) => of(email).some((p) => here(p, t)) };
}

type Draft = Omit<Finding, "score" | "why" | "impact" | "past" | "incident" | "key" | "control"> &
  { id: string; client: boolean; admin?: boolean; past?: boolean; incident?: boolean; because: string };

function finding(control: ControlId, d: Draft): Finding {
  const { id, client, admin = false, because, past = false, incident = false, ...rest } = d;
  const impact = 2 + (client ? 2 : 0) + (admin ? 1 : 0);
  const parts = ["2 to start", ...(client ? ["2 for client data"] : []), ...(admin ? ["1 for admin rights"] : [])];
  return { ...rest, control, key: `${control}|${id}`, past, incident, impact, score: d.likelihood * impact,
    why: `Likelihood ${d.likelihood} (${because}) x impact ${impact} (${parts.join(", ")})` };
}

function result(id: ControlId, checked: string, findings: Finding[], notes: string[], canTell: boolean): ControlResult {
  findings.sort((a, b) => b.score - a.score || a.key.localeCompare(b.key));
  const verdict = findings.some((f) => !f.past) ? "fails" : !canTell ? "cannot_tell" : findings.length ? "past" : "works";
  return { id, verdict, checked, findings, notes };
}

const group = (rows: Row[], key: (r: Row) => string) => {
  const out = new Map<string, Row[]>();
  for (const r of rows) { const k = key(r), had = out.get(k); if (had) had.push(r); else out.set(k, [r]); }
  return out;
};
const ticketIndex = new WeakMap<Records, Map<string, Row[]>>();
export function closedTicket(r: Records, subjects: string[]): Row | undefined {
  let index = ticketIndex.get(r);
  if (!index) ticketIndex.set(r, index = group(r.tickets.filter((t) => t.t.closed_at !== null), (t) => lower(t.v.subject)));
  return [...new Set(subjects.map(lower))].flatMap((s) => index.get(s) ?? []).sort((a, b) => b.t.closed_at! - a.t.closed_at!)[0];
}

function leavers(r: Records, asOf: number): ControlResult {
  const people = peopleIndex(r.people);
  const findings: Finding[] = [], notes: string[] = [];
  const gone = new Set(r.people.filter((p) => p.t.left_at !== null && p.t.left_at <= asOf).map((p) => p.v.person_id));
  for (const p of r.people) if (people.here(p, asOf)) gone.delete(p.v.person_id);
  let checked = 0;
  const seen = new Set<string>();
  const limit = RULES.leaverHours * HOUR;
  for (const a of r.accounts) {
    const id = accountId(a), active = a.v.status === "active";
    const base = { id, subject: id, client: a.v.client_data === "yes", admin: a.v.privileged === "yes" };
    const row: Fact = { text: active ? "The export shows this account as active." : `The export shows it was disabled on ${when(a.t.disabled_at!)}.`, file: "accounts", line: a.line };
    const owners = people.of(a.v.owner_email);
    if (!owners.length) {
      if (active) findings.push(finding("C1", { ...base, kind: "no_owner", likelihood: 3, because: "open and nobody answers for it",
        title: `${id} belongs to nobody in HR`, facts: [row, { text: `Owner on file: ${a.v.owner_email || "none"}. HR has no such address.`, file: "accounts", line: a.line }],
        fix: `Name an owner for ${id}, or disable it.`, ask: `Decide who owns ${id}.` }));
      continue;
    }
    const inHouse = owners.filter((p) => people.here(p, asOf));
    const left = owners.filter((p) => p.t.left_at !== null && p.t.left_at <= asOf && !inHouse.some((q) => q.v.person_id === p.v.person_id));
    if (!left.length) continue;
    checked++;
    left.forEach((p) => seen.add(p.v.person_id));
    if (inHouse.length) {
      if (active) findings.push(finding("C1", { ...base, kind: "shared_address", likelihood: 3, because: "open and the owner is unclear",
        title: `${id} may still belong to somebody who left`,
        facts: [row, ...[...left, ...inHouse].map((p): Fact => ({ text: `${a.v.owner_email} is on file for ${p.v.name} (${p.v.person_id}).`, file: "people", line: p.line }))],
        fix: `Find out who uses ${id}, then correct the owner or disable it.`, ask: `Decide who owns ${id}.` }));
      continue;
    }
    const who = left.reduce((x, y) => (y.t.left_at! > x.t.left_at! ? y : x));
    const leftAt = who.t.left_at!, name = who.v.name, used = a.t.last_used_at;
    const facts: Fact[] = [{ text: `${name} left on ${when(leftAt)}.`, file: "people", line: who.line }];
    const t = closedTicket(r, [...who.list.emails, id]);
    if (t) facts.push({ text: `Ticket ${t.v.ticket} (${t.v.about || "no subject"}) was closed on ${when(t.t.closed_at!)}.`, file: "tickets", line: t.line });
    facts.push(row);
    const usedLate = used !== null && used > leftAt + limit;
    if (usedLate) facts.push({ text: `Last used on ${when(used)}, ${span(used - leftAt)} after ${name} left.`, file: "accounts", line: a.line });
    else if (used !== null) facts.push({ text: used > leftAt ? `Last used on ${when(used)}, ${span(used - leftAt)} after ${name} left, inside the ${RULES.leaverHours} hours.` : `Last used on ${when(used)}.`, file: "accounts", line: a.line });
    const open = (active ? asOf : a.t.disabled_at!) - leftAt;
    const fix = active ? `Disable ${id} and send an export that shows it.` : `Find the cause of the late closure of ${id}.`;
    if (usedLate) findings.push(finding("C1", { ...base, kind: "used", likelihood: 5, because: "it was used after the leaving date", past: !active, incident: true,
      title: `${id} was used after ${name} left`, facts, fix,
      ask: `Counsel: decide whether the use of ${id} after ${name} left is a data breach that clients must be told about.` }));
    else if (open <= limit) { if (active) notes.push(`${id}: ${name} left ${span(open)} before the export, still inside the 24 hours.`); }
    else if (active) findings.push(finding("C1", { ...base, kind: "open", likelihood: 3, because: used !== null && used > leftAt ? "open, last used within 24 hours of leaving" : "open, no use seen after leaving",
      title: `${id} is still open ${span(open)} after ${name} left`, facts, fix, ask: `Approve leaving ${id} open, or order it closed.` }));
    else findings.push(finding("C1", { ...base, kind: "late", likelihood: 1, because: "closed now, no use seen after the 24 hours", past: true,
      title: `${id} was closed ${span(open)} after ${name} left`, facts, fix, ask: `Note the late closure of ${id}.` }));
  }
  for (const p of r.people) if (gone.has(p.v.person_id) && !seen.has(p.v.person_id)) {
    seen.add(p.v.person_id);
    notes.push(`The export has no account of ${p.v.name}, who left on ${day(p.t.left_at!)}. Check that no system is missing.`);
  }
  return result("C1", `${plural(gone.size, "leaver")}, ${plural(checked, "account")} of theirs`, findings, notes, checked > 0);
}

function reviews(r: Records, asOf: number): ControlResult {
  const people = peopleIndex(r.people);
  const q = quarterBefore(asOf);
  const findings: Finding[] = [];
  const admins = r.accounts.filter((a) => a.v.privileged === "yes" && a.v.status === "active");
  const byAccount = group(r.reviews, (v) => lower(`${v.v.system}/${v.v.account}`));
  const ids = (email: string) => people.of(email).map((p) => p.v.person_id);
  const why = (a: Row, v: Row): string | null => {
    if (lower(v.v.reviewer_email) === lower(a.v.owner_email) || ids(v.v.reviewer_email).some((x) => ids(a.v.owner_email).includes(x))) return "reviewed their own access";
    return people.present(v.v.reviewer_email, v.t.reviewed_at!) ? null : "was not on the HR list that day";
  };
  let inScope = 0, thisQuarter = 0;
  for (const a of r.accounts) {
    const id = accountId(a);
    const mine = byAccount.get(lower(id)) ?? [];
    const base = { subject: id, client: a.v.client_data === "yes", admin: true };
    const admin = a.v.privileged === "yes", active = admin && a.v.status === "active";
    if (active && mine.some((v) => v.t.reviewed_at! >= q.end && !why(a, v))) thisQuarter++;
    if (admin && a.t.granted_at! < q.start && (active || a.t.disabled_at! >= q.end)) {
      inScope++;
      const inQ = mine.filter((v) => v.t.reviewed_at! >= q.start && v.t.reviewed_at! < q.end);
      if (!inQ.some((v) => !why(a, v))) {
        const facts: Fact[] = [{ text: `Admin account of ${a.v.owner_email || "nobody"} since ${day(a.t.granted_at!)}.`, file: "accounts", line: a.line }];
        if (!inQ.length) facts.push({ text: `No review of it is on file between ${day(q.start)} and ${day(q.end - 1)}.` });
        for (const v of inQ) facts.push({ text: `The review of ${day(v.t.reviewed_at!)} does not count: ${v.v.reviewer_email} ${why(a, v)}.`, file: "reviews", line: v.line });
        findings.push(finding("C2", { ...base, id: `${id}|${q.name}`, kind: "review_missed", likelihood: 2, because: "nobody else looked for a quarter", past: true,
          title: `${id} had no valid review in ${q.name}`, facts,
          fix: !active ? "Do not backdate it. The account is disabled now, so only the cause is missing." : `Do not backdate it. Review ${id} before ${day(q.nextEnd - 1)}, so that this quarter holds.`, ask: `Note the missed review of ${id}.` }));
      }
    }
    const last = mine.filter((v) => !why(a, v)).sort((x, y) => y.t.reviewed_at! - x.t.reviewed_at!)[0];
    if (last?.v.decision === "remove" && active && asOf - last.t.reviewed_at! > RULES.removalDays * DAY)
      findings.push(finding("C2", { ...base, id: `${id}|removal`, kind: "removal_open", likelihood: 3, because: "refused by a reviewer and still open",
        title: `${id} kept admin rights ${span(asOf - last.t.reviewed_at!)} after the review said remove`,
        facts: [{ text: `${last.v.reviewer_email} decided "remove" on ${day(last.t.reviewed_at!)}.`, file: "reviews", line: last.line },
          { text: "The export still shows an active account with admin rights.", file: "accounts", line: a.line }],
        fix: `Take the admin rights from ${id} and send an export that shows it.`, ask: `Decide whether ${id} may keep admin rights against the review.` }));
  }
  const notes = admins.length ? [`This quarter: ${thisQuarter} of ${admins.length} admin accounts have a valid review. The rest are due by ${day(q.nextEnd - 1)}.`]
    : ["The export shows no active admin account. Ask for the privileged flag of each system."];
  return result("C2", `${plural(inScope, "admin account")} held through ${q.name}`, findings, notes, admins.length > 0);
}

function agents(r: Records, asOf: number): ControlResult[] {
  const people = peopleIndex(r.people);
  const log = group(r.log, (l) => lower(l.v.agent)), listed = new Set(r.agents.map((a) => lower(a.v.agent)));
  for (const ls of log.values()) ls.sort((a, b) => a.t.at! - b.t.at!);
  const on = r.agents.filter((a) => a.v.status === "on");
  const c3: Finding[] = [], c4: Finding[] = [], c5: Finding[] = [], c6: Finding[] = [];
  const n3: string[] = [], n4: string[] = [], n6: string[] = [];
  let untraced = 0, compared = 0, older = 0;

  for (const [name, lines] of log) {
    if (listed.has(name)) continue;
    const acts = lines.filter((l) => l.v.event === "action");
    if (!acts.length) continue;
    const last = acts[acts.length - 1], touched = acts.filter((l) => l.v.client_data === "yes");
    untraced++;
    n4.push(`${last.v.agent} is not in the inventory, so there is no approved list to compare its ${plural(acts.length, "action")} with.`);
    c3.push(finding("C3", { id: last.v.agent, subject: last.v.agent, kind: "unlisted", client: touched.length > 0, likelihood: 4, because: "it is acting and nobody has assessed it",
      title: `${last.v.agent} is at work but is not in the inventory`,
      facts: [{ text: `${plural(acts.length, "action")} in the log, the last on ${when(last.t.at!)} with the tool ${last.v.tool || "(none named)"}.`, file: "log", line: last.line },
        ...(touched.length ? [{ text: `${touched.length} of them touched client data.`, file: "log" as const, line: touched[touched.length - 1].line }] : []),
        { text: "The AI inventory has no entry for it." }],
      fix: `Switch ${last.v.agent} off, or register it with an owner, approved tools and an assessment.`, ask: `Decide whether ${last.v.agent} may keep running while it is assessed.` }));
  }
  for (const a of r.agents) {
    const name = a.v.agent, client = a.v.client_data === "yes", lines = log.get(lower(name)) ?? [];
    const base = { subject: name, client }, line = a.line;
    const acts = lines.filter((l) => l.v.event === "action" && l.t.at! >= a.t.changed_at!);
    compared += acts.length;
    older += lines.filter((l) => l.v.event === "action").length - acts.length;
    if (a.v.status === "off") {
      if (acts.length) c3.push(finding("C3", { ...base, id: `${name}|off`, kind: "off_but_acting", likelihood: 4, because: "listed as off and still acting",
        title: `${name} is listed as off but still acts`,
        facts: [{ text: `Listed as off, last changed on ${when(a.t.changed_at!)}.`, file: "agents", line }, { text: `Acted on ${when(acts[acts.length - 1].t.at!)}.`, file: "log", line: acts[acts.length - 1].line }],
        fix: `Take the credentials from ${name}.`, ask: `Decide who may restart ${name}.` }));
    } else {
      if (!people.present(a.v.owner_email, asOf)) {
        const p = people.of(a.v.owner_email)[0];
        c3.push(finding("C3", { ...base, id: `${name}|owner`, kind: "owner_gone", likelihood: 3, because: "nobody answers for it",
          title: p ? `${name} is owned by ${p.v.name}, who has left` : `${name} has no owner who works here`,
          facts: [{ text: `Owner in the inventory: ${a.v.owner_email || "none"}.`, file: "agents", line },
            p?.t.left_at ? { text: `${p.v.name} left on ${when(p.t.left_at)}.`, file: "people", line: p.line } : { text: "HR has no such person at work." }],
          fix: `Name a new owner for ${name}, or switch it off.`, ask: `Decide who answers for ${name}.` }));
      }
      if (!lines.length) { untraced++; n4.push(`${name} is on, but the log has no line from it. Its activity cannot be traced.`); }
      const done = a.t.impact_assessed_at;
      if (done === null || done < a.t.changed_at!) c5.push(finding("C5", { ...base, id: name, kind: done === null ? "no_assessment" : "old_assessment",
        likelihood: done === null ? 3 : 2, because: done === null ? "nobody has looked at the effects" : "assessed, but for the earlier version",
        title: done === null ? `${name} has no impact assessment` : `${name} was changed after its impact assessment`,
        facts: [{ text: done === null ? "The inventory has no assessment date." : `Assessed on ${day(done)}.`, file: "agents", line }, { text: `Last changed on ${day(a.t.changed_at!)}.`, file: "agents", line }],
        fix: `Assess ${name} as it runs now.`, ask: `Decide whether ${name} may run before it is assessed.` }));
      stopTest(a, lines);
    }
    const ok = new Set(a.list.approved_tools.map(lower));
    const other = new Map<string, Row[]>();
    for (const l of acts) if (!ok.has(lower(l.v.tool))) other.set(lower(l.v.tool), [...(other.get(lower(l.v.tool)) ?? []), l]);
    for (const [tool, ls] of other) c4.push(finding("C4", { ...base, client: client || ls.some((l) => l.v.client_data === "yes"), id: `${name}|${tool}`, kind: "tool", likelihood: 4, because: "it has already happened",
      title: `${name} used ${tool || "an unnamed tool"}, which is not approved`,
      facts: [{ text: `Used ${plural(ls.length, "time")} since the last change, most recently on ${when(ls[ls.length - 1].t.at!)}.`, file: "log", line: ls[ls.length - 1].line },
        { text: `Approved tools: ${a.list.approved_tools.join(", ") || "none"}.`, file: "agents", line }],
      fix: `Take ${tool || "the unnamed tool"} from ${name}, or approve it and assess the change.`, ask: `Decide whether ${name} may use ${tool || "the unnamed tool"}.` }));
  }

  function stopTest(a: Row, lines: Row[]) {
    const name = a.v.agent, base = { subject: name, id: name, client: a.v.client_data === "yes" };
    const limit = Number(a.v.stop_limit_minutes);
    const test = lines.filter((l) => l.v.event === "stop").pop();
    if (!test) {
      c6.push(finding("C6", { ...base, kind: "never_stopped", likelihood: 3, because: "nobody knows whether it stops",
        title: `${name} has never had a stop test`, facts: [{ text: "The log has no stop command for it." }],
        fix: `Stop ${name} once in working hours and keep the log.`, ask: `Decide whether ${name} may run without a tested stop.` }));
      return;
    }
    const at = test.t.at!;
    const again = lines.find((l) => l.v.event === "start" && l.t.at! >= at)?.t.at ?? Infinity;
    const after = lines.filter((l) => l.v.event === "action" && l.t.at! > at && l.t.at! < again);
    const late = after.filter((l) => l.t.at! > at + limit * 60000);
    const sent: Fact = { text: `Stop command on ${when(at)}. The limit is ${plural(limit, "minute")}.`, file: "log", line: test.line };
    if (late.length) c6.push(finding("C6", { ...base, kind: "kept_running", likelihood: 4, because: "the last stop did not hold",
      title: `${name} kept working after it was told to stop`,
      facts: [sent, ...late.slice(0, 3).map((l): Fact => ({ text: `${when(l.t.at!)}: ${l.v.tool || "an action"}, ${span(l.t.at! - at)} after the stop.`, file: "log", line: l.line })),
        ...(late.length > 3 ? [{ text: `${late.length - 3} more after that.` }] : [])],
      fix: `Repair the stop of ${name}, then test it again and keep the log.`, ask: `Decide whether ${name} stays switched off until a stop test passes.` }));
    else if (asOf - at > RULES.stopTestDays * DAY) c6.push(finding("C6", { ...base, kind: "old_stop", likelihood: 2, because: "it stopped then, not lately",
      title: `${name} was last stop-tested ${span(asOf - at)} ago`, facts: [sent],
      fix: `Test the stop of ${name} again.`, ask: `Decide whether ${name} may run on an old stop test.` }));
    else n6.push(`${name}: stopped on ${day(at)}, nothing done after the limit.`);
  }
  const acted = r.log.filter((l) => l.v.event === "action").length;
  if (older) n4.push(`${plural(older, "action")} ${older === 1 ? "is older than the last change of its agent and was" : "are older than the last change of their agent and were"} not compared. The approved list of that time is not in the export.`);
  if (!r.log.length) n3.push("The agent log is empty, so agents outside the inventory cannot be seen.");
  return [
    result("C3", `${plural(r.agents.length, "agent")} in the inventory, ${log.size} in the log`, c3, n3, r.log.length > 0),
    result("C4", `${compared} of ${plural(acted, "logged action")} compared`, c4, n4, acted > 0 && !untraced),
    result("C5", plural(on.length, "running agent"), c5, [], on.length > 0),
    result("C6", plural(on.length, "running agent"), c6, n6, on.length > 0),
  ];
}

export function runTests(r: Records, asOf: number): ControlResult[] {
  return [leavers(r, asOf), reviews(r, asOf), ...agents(r, asOf)];
}
