import { accountId, closedTicket, CONTROLS, CONTROL_IDS, DAY, day, lower, plural, runTests, when, type ControlId, type ControlResult, type Finding } from "./engine";
import { parseAll, type Records, type Texts } from "./records";
import { AUDIT_DATE } from "./sample";

export type Decision = { type: "fix" | "accept" | "escalate"; at: number; score: number; due?: number; until?: number; reason?: string };
export type Outcome = { kind: "proven" | "unproven"; at: number; lastSeen: number; why: string };
export type Desk = {
  texts: Texts; asOf: number; audit: number; limit: number; records: Records; controls: ControlResult[];
  decisions: Record<string, Decision>; causes: Record<string, string>;
  seen: Record<string, Finding>; outcomes: Record<string, Outcome>; returned: string[];
};
export type Tone = "bad" | "warn" | "ok" | "plain";
export const ACCEPT_DAYS = 90, PROOF_DAYS = 30, DEFAULT_LIMIT = 9;

const fault = (n: number) => `The records have ${plural(n, "fault")}. Correct the lines named below, then run again.`;

export function newDesk(texts: Texts, asOf: number, keep?: { audit: number; limit: number }): Desk {
  const { records, problems } = parseAll(texts, asOf);
  if (problems.length) throw new Error(fault(problems.length));
  const controls = runTests(records, asOf);
  return { texts, asOf, audit: keep?.audit ?? Date.parse(`${AUDIT_DATE}T00:00Z`), limit: keep?.limit ?? DEFAULT_LIMIT, records, controls,
    decisions: {}, causes: {}, seen: Object.fromEntries(controls.flatMap((c) => c.findings).map((f) => [f.key, f])), outcomes: {}, returned: [] };
}

/** A finding that is absent from a newer export is only proven fixed when the export still shows the thing it was about. */
function outcome(f: Finding, r: Records, before: number, at: number): Outcome {
  const no = (why: string): Outcome => ({ kind: "unproven", at, lastSeen: before, why });
  const yes = (why: string): Outcome => ({ kind: "proven", at, lastSeen: before, why });
  if (f.control === "C1" || f.control === "C2") {
    const a = r.accounts.find((x) => lower(accountId(x)) === lower(f.subject));
    if (!a) return no("The account is missing from this export. A missing line does not prove that access is closed. Ask for an export that shows it as disabled.");
    if (a.v.status === "disabled") return a.t.disabled_at! > before ? yes(`The export shows it disabled on ${when(a.t.disabled_at!)}.`)
      : no(`This export says it was disabled on ${when(a.t.disabled_at!)}, but the earlier export showed it active on ${when(before)}. Ask which one is right.`);
    if (f.control === "C2") return yes(a.v.privileged === "no" ? "The export shows it without admin rights." : "A later review decided to keep it.");
    return yes(`The export shows ${a.v.owner_email} as owner. Check that its password or key was changed too.`);
  }
  const agent = r.agents.find((x) => lower(x.v.agent) === lower(f.subject));
  if (!agent) return no("The agent is in neither the inventory nor a finding. Ask for proof that it is switched off.");
  if (agent.v.status === "off") return r.log.some((l) => lower(l.v.agent) === lower(f.subject) && l.v.event === "action" && l.t.at! >= agent.t.changed_at!)
    ? no("The inventory lists it as off, but the log shows it at work.") : yes("The inventory lists it as off, and the log shows no action since.");
  if (f.control === "C4" && !r.log.some((l) => lower(l.v.agent) === lower(f.subject) && l.v.event === "action" && l.t.at! > before && l.t.at! >= agent.t.changed_at!))
    return no("The agent has not worked since the last export, so the log proves nothing yet.");
  const why: Partial<Record<ControlId, string>> = { C3: `It is in the inventory, with ${agent.v.owner_email || "nobody"} as owner.`, C4: "It has worked since, with approved tools only.",
    C5: `Assessed on ${day(agent.t.impact_assessed_at!)}, after its last change.`, C6: "The latest stop test in the log held." };
  return yes(why[f.control]!);
}

const earlier = (f: Finding, more: Finding["facts"] = []): Finding["facts"] => {
  const texts = f.facts.map((x) => (x.text.startsWith("Earlier export: ") ? x.text : `Earlier export: ${x.text}`));
  return [...[...new Set(texts)].map((text) => ({ text })), ...more];
};
/** What happened stays: a past failure that a newer export no longer shows is kept, without line numbers that would point into the new file. */
const keep = (f: Finding, note: string): Finding => (f.kept ? f
  : { ...f, kept: true, past: true, facts: earlier(f, [{ text: note }]), fix: f.past ? f.fix : `Find the cause of the late closure of ${f.subject}.` });
/** Use after leaving stays a question for counsel, also when the newer export has lost the name or the date that showed it. */
const merge = (old: Finding | undefined, f: Finding): Finding => (!old?.incident || f.incident ? f
  : { ...f, kind: old.kind, title: old.title, ask: old.ask, incident: true, likelihood: old.likelihood, impact: old.impact, score: old.score, why: old.why, facts: earlier(old, f.facts) });

/** Puts kept failures back into their control. A control with an unproven fix cannot be called working. */
function settle(controls: ControlResult[], outcomes: Desk["outcomes"], seen: Desk["seen"]): ControlResult[] {
  const open = new Set(Object.entries(outcomes).filter(([, o]) => o.kind === "unproven").map(([k]) => seen[k].control));
  const kept = Object.values(seen).filter((f) => f.kept);
  return controls.map((c) => {
    const findings = [...c.findings.map((f) => seen[f.key]), ...kept.filter((f) => f.control === c.id)];
    const verdict = c.verdict === "fails" ? c.verdict : open.has(c.id) ? "cannot_tell" : c.verdict === "works" && findings.length ? "past" : c.verdict;
    return { ...c, findings, verdict };
  });
}

export type Saved = Omit<Desk, "records" | "controls">;
export function save(d: Desk): Saved {
  const { records: _r, controls: _c, ...rest } = d;
  return rest;
}
export function restore(s: Saved): Desk {
  const d = newDesk(s.texts, s.asOf);
  return { ...s, records: d.records, controls: settle(d.controls, s.outcomes, s.seen) };
}

export function takeExport(d: Desk, texts: Texts, asOf: number): Desk | string {
  if (asOf <= d.asOf) return `This export is not newer than the last one (${when(d.asOf)}). Give a later export time, or start over with these records.`;
  const { records, problems } = parseAll(texts, asOf);
  if (problems.length) return fault(problems.length);
  const controls = runTests(records, asOf);
  const now = new Map(controls.flatMap((c) => c.findings).map((f) => [f.key, f]));
  const outcomes: Desk["outcomes"] = {}, returned = new Set(d.returned), seen = { ...d.seen };
  for (const [key, f] of Object.entries(d.seen)) {
    if (now.has(key)) { if (d.outcomes[key]?.kind === "proven") returned.add(key); continue; }
    returned.delete(key);
    if (f.past) { seen[key] = keep(f, "The newer export no longer shows this. It stays on record."); continue; }
    const o = d.outcomes[key]?.kind === "proven" ? d.outcomes[key] : outcome(f, records, d.outcomes[key]?.lastSeen ?? d.asOf, asOf);
    if (f.incident && o.kind === "proven") seen[key] = keep(f, `Now: ${o.why}`); else outcomes[key] = o;
  }
  for (const [key, f] of now) seen[key] = merge(d.seen[key], f);
  return { ...d, texts, asOf, records, controls: settle(controls, outcomes, seen), outcomes, returned: [...returned], seen };
}

const cache = new WeakMap<ControlResult[], { list: Finding[]; byKey: Map<string, Finding> }>();
function index(d: Desk) {
  let x = cache.get(d.controls);
  if (!x) { const list = sorted(d); cache.set(d.controls, x = { list, byKey: new Map(list.map((f) => [f.key, f])) }); }
  return x;
}
export const current = (d: Desk): Finding[] => index(d).list;
const sorted = (d: Desk): Finding[] => d.controls.flatMap((c) => c.findings).sort((a, b) => b.score - a.score || Number(a.past) - Number(b.past) || a.key.localeCompare(b.key));
const find = (d: Desk, key: string) => index(d).byKey.get(key);
export const dueDays = (score: number) => (score >= 15 ? 1 : score >= 8 ? 7 : 30);

export function paper(d: Desk) {
  return { effective: d.records.register.filter((r) => r.v.status === "effective").length, proven: d.controls.filter((c) => c.verdict === "works").length };
}

export function whyNotAccept(d: Desk, f: Finding): string | null {
  if (f.incident) return "This may be an incident, not a risk to accept. Counsel has to see it.";
  if (f.past) return "This already happened, so it cannot be accepted. Record the cause.";
  if (f.score > d.limit) return `Score ${f.score} is above your limit of ${d.limit}. Leadership has to decide.`;
  return null;
}
const decide = (d: Desk, f: Finding, x: Omit<Decision, "at" | "score">): Desk => ({ ...d, decisions: { ...d.decisions, [f.key]: { ...x, at: d.asOf, score: f.score } } });
const gone = "This finding is not in the current export.";

export function accept(d: Desk, key: string, until: number | null, reason: string): Desk | string {
  const f = find(d, key);
  if (!f) return gone;
  const no = whyNotAccept(d, f);
  if (no) return no;
  if (until === null || Number.isNaN(until)) return "Give an end date.";
  if (until <= d.asOf) return "The end date must lie after the export time.";
  if (until > d.asOf + ACCEPT_DAYS * DAY) return `The end date may be at most ${ACCEPT_DAYS} days after the export.`;
  if (reason.trim().length < 10) return "Write the reason in at least 10 letters. The auditor will read it.";
  return decide(d, f, { type: "accept", until, reason: reason.trim() });
}
export function orderFix(d: Desk, key: string): Desk | string {
  const f = find(d, key);
  if (!f) return gone;
  if (f.past) return "This already happened, so there is nothing left to fix. Record the cause.";
  return decide(d, f, { type: "fix", due: d.asOf + dueDays(f.score) * DAY });
}
export function escalate(d: Desk, key: string): Desk | string {
  const f = find(d, key);
  if (!f) return gone;
  if (f.past && !f.incident) return "This already happened. Record the cause.";
  return decide(d, f, { type: "escalate", due: f.past ? undefined : d.asOf + dueDays(f.score) * DAY });
}
export function recordCause(d: Desk, key: string, cause: string): Desk | string {
  const f = find(d, key);
  if (!f) return gone;
  if (!f.past) return "This is still open. Order the fix first.";
  if (cause.trim().length < 15) return "Write the cause in at least 15 letters: what let this happen?";
  return { ...d, causes: { ...d.causes, [key]: cause.trim() } };
}
export function undecide(d: Desk, key: string): Desk {
  const decisions = { ...d.decisions }, causes = { ...d.causes };
  delete decisions[key];
  delete causes[key];
  return { ...d, decisions, causes };
}

export type Status = { label: string; tone: Tone; detail: string; open: boolean };
export function status(d: Desk, key: string): Status {
  const f = find(d, key), x = d.decisions[key];
  if (!f) {
    const o = d.outcomes[key];
    if (!o) return { label: "Unknown", tone: "plain", detail: gone, open: false };
    if (o.kind === "unproven") return { label: "Not proven", tone: "warn", detail: o.why, open: true };
    return { label: "Fixed and proven", tone: "ok", detail: o.why, open: false };
  }
  const told = x?.type === "escalate";
  if (f.past) {
    if (f.incident && !told) return { label: "Closed, counsel must see it", tone: "bad", detail: "This export shows no open access of the leaver, but it was used after the leaving date.", open: true };
    if (!d.causes[key]) return { label: f.control === "C2" ? "Missed, cause missing" : "Closed, cause missing", tone: "warn", detail: "It cannot be undone or backdated. The auditor will ask for the cause.", open: true };
    return { label: f.incident ? "With counsel, cause known" : "On record, cause known", tone: "ok", detail: d.causes[key], open: false };
  }
  if (!x) return d.returned.includes(key) ? { label: "Came back", tone: "bad", detail: "It was proven fixed in an earlier export and is open again.", open: true }
    : { label: "Needs a decision", tone: "bad", detail: "Nobody has decided on this yet.", open: true };
  if (x.type === "accept") {
    const why = f.score > x.score ? `The risk grew from ${x.score} to ${f.score} since it was accepted.`
      : f.incident ? "It may now be an incident." : f.score > d.limit ? `Score ${f.score} is above your limit of ${d.limit}.` : d.asOf >= x.until! + DAY ? `The acceptance ended on ${day(x.until!)}.` : "";
    return why ? { label: "Acceptance no longer holds", tone: "bad", detail: why, open: true } : { label: `Accepted until ${day(x.until!)}`, tone: "ok", detail: x.reason!, open: false };
  }
  const t = closedTicket(d.records, [f.subject]);
  const claim = t && t.t.closed_at! > x.at ? `Ticket ${t.v.ticket} was closed on ${day(t.t.closed_at!)}, but the export still shows the fault.` : "";
  const by = `Due by ${when(x.due!)}.`;
  if (d.asOf > x.due!) return { label: "Overdue, still failing", tone: "bad", detail: `${claim || "The newer export still shows the fault."} ${by}`, open: true };
  if (d.asOf > x.at) return { label: "Still failing", tone: "warn", detail: `${claim || "The newer export still shows the fault."} ${by}`, open: true };
  return { label: told ? "With leadership, fix ordered" : "Fix ordered", tone: "plain", detail: `${by} It counts as fixed when a newer export shows it.`, open: true };
}

/** What the auditor will find for one control, given the audit date. */
export function audit(d: Desk, id: ControlId): string {
  const c = d.controls.find((x) => x.id === id)!;
  if (c.verdict === "cannot_tell") return "Nothing to show yet. The export does not prove it.";
  if (c.verdict === "works") return "Ready to show.";
  const open = c.findings.filter((f) => !f.past), past = c.findings.filter((f) => f.past);
  const noCause = past.filter((f) => status(d, f.key).open).length;
  if (!open.length) return noCause ? `Works now. ${plural(noCause, "past failure")} still to explain.` : "Works now. Show the past failure with its cause.";
  let last = 0, ends = Infinity;
  for (const f of open) {
    const x = d.decisions[f.key];
    if (!x || status(d, f.key).tone === "bad") return x ? "Overdue or no longer valid. Act on it first." : "No decision yet.";
    if (x.type === "accept") ends = Math.min(ends, x.until!); else last = Math.max(last, x.due!);
  }
  if (last) {
    const days = Math.floor((d.audit - last) / DAY);
    if (days < 0) return "The fix is due after the audit. The auditor will find it open.";
    if (days < PROOF_DAYS) return `Only ${plural(days, "day")} of proof before the audit. Fix it sooner, or say so at the opening meeting.`;
    return ends < d.audit ? "An acceptance ends before the audit. Renew it or fix it by then." : `${days} days of proof before the audit, if the fix is on time.`;
  }
  return ends < d.audit ? "The acceptance ends before the audit. Renew it or fix it by then." : "The auditor will see an accepted risk with your reason.";
}

export type Section = { heading: string; lines: string[] };
export function headline(d: Desk): string {
  const p = paper(d);
  return `The register calls ${p.effective} of ${CONTROL_IDS.length} controls effective. The records prove ${p.proven}.`;
}
export function brief(d: Desk): Section[] {
  const all = current(d), out: Section[] = [];
  const st = (f: Finding) => status(d, f.key);
  const add = (heading: string, lines: string[]) => { if (lines.length) out.push({ heading, lines }); };
  const lost = Object.entries(d.outcomes);
  const told = [...all, ...lost.filter(([, o]) => o.kind === "unproven").map(([k]) => d.seen[k])].filter((f) => d.decisions[f.key]?.type === "escalate");
  add("Decisions we need from you", told.map((f) => `${f.ask} (${f.title}. Risk score ${f.score} of 25.)`));
  add("Overdue or still failing", all.filter((f) => !f.past && d.decisions[f.key] && /failing|no longer/.test(st(f).label)).map((f) => `${f.title}. ${st(f).detail}`));
  add("Not decided yet", all.filter((f) => !f.past && !d.decisions[f.key]).map((f) => `${f.title}. Risk score ${f.score}.${d.returned.includes(f.key) ? " It was fixed before and came back." : ""}${whyNotAccept(d, f) && !f.incident ? " Above what the security lead may accept." : ""}`));
  add("Being fixed", all.filter((f) => /ordered$/.test(st(f).label)).map((f) => `${f.title}. Due by ${day(d.decisions[f.key].due!)}.`));
  add("Risks accepted", all.filter((f) => /^Accepted/.test(st(f).label)).map((f) => `${f.title}. ${st(f).label}. Reason: ${d.decisions[f.key].reason}`));
  add("Gone from the finding list, but not proven fixed", lost.filter(([, o]) => o.kind === "unproven").map(([k, o]) => `Before: ${d.seen[k].title}. Now: ${o.why}`));
  add("Fixed and proven", lost.filter(([, o]) => o.kind === "proven").map(([k, o]) => `Before: ${d.seen[k].title}. Now: ${o.why}`));
  add("Past failures that stay on record", all.filter((f) => f.past).map((f) => `${f.title}. ${d.causes[f.key] ? `Cause: ${d.causes[f.key]}` : "Cause not known yet."}${f.incident && d.decisions[f.key]?.type !== "escalate" ? " Counsel has not been told yet." : ""}`));
  add("For the audit", d.controls.map((c) => `${CONTROLS[c.id].name}: ${audit(d, c.id)}`));
  return out;
}
export function auditLine(d: Desk): string {
  const n = Math.floor((d.audit - d.asOf) / DAY);
  return n < 0 ? `The audit date ${day(d.audit)} lies before this export.` : `Audit on ${day(d.audit)}, ${plural(n, "day")} after this export.`;
}
export function briefText(d: Desk): string {
  return [`Security and AI controls, records of ${when(d.asOf)} UTC`, headline(d), auditLine(d),
    ...brief(d).flatMap((s) => ["", s.heading, ...s.lines.map((l) => `- ${l}`)])].join("\n");
}

export function evidenceText(d: Desk, id: ControlId, hashes: Record<string, string>): string {
  const c = d.controls.find((x) => x.id === id)!, k = CONTROLS[id];
  return [`Evidence record: ${k.name} (${k.ref})`, `Records exported: ${when(d.asOf)} UTC`, `Rule tested: ${k.rule}`, `Method: ${k.why}`, `Looked at: ${c.checked}`,
    `Result: ${VERDICTS[c.verdict].label}`, "", "Exceptions", ...(c.findings.length ? c.findings.map((f) =>
      `- ${f.title}. Status: ${status(d, f.key).label}.\n${f.facts.map((x) => `    ${x.text}${x.line ? ` [${x.file}.csv line ${x.line}]` : ""}`).join("\n")}`) : ["- none"]),
    ...Object.entries(d.outcomes).filter(([x]) => d.seen[x].control === id).map(([x, o]) => `- Earlier: ${d.seen[x].title}. ${status(d, x).label}. ${o.why}`),
    ...(c.notes.length ? ["", "Notes", ...c.notes.map((n) => `- ${n}`)] : []), "", "SHA-256 of the files used",
    ...Object.entries(hashes).map(([f, h]) => `- ${f}.csv ${h}`)].join("\n");
}
export const VERDICTS: Record<ControlResult["verdict"], { label: string; tone: Tone }> = {
  works: { label: "Works", tone: "ok" }, past: { label: "Works now, failed before", tone: "warn" },
  fails: { label: "Fails", tone: "bad" }, cannot_tell: { label: "Cannot tell", tone: "warn" },
};
