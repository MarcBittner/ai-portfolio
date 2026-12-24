import {
  nameOf, partyById, type Application, type Consequences, type Fact, type Party, type Proof, type State,
} from "./model";
import { midSentence } from "./edits";
import { showBps, traceOwnership, type Trace } from "./ownership";
import type { Partner } from "./partners";

export type TaskKind = "identity" | "business" | "certificate" | "resolution" | "agreement";
export type Status = "done" | "todo" | "reopened" | "failed";

/** A check or signature the application needs, and the exact facts it is given over. */
interface Need {
  id: string;
  kind: TaskKind;
  title: string;
  /** Who is checked, or who signs. */
  who: string | null;
  because: string;
  facts: Fact[];
  missing: string[];
}
export interface Task extends Need {
  status: Status;
  proof: Proof | null;
  /** For a reopened task: what differs from the version that was checked or signed. */
  changes: string[];
  note: string;
}
export interface Issue {
  code: string;
  text: string;
  fix: { kind: "holdings" | "person"; id: string } | null;
}
export interface Plan {
  trace: Trace;
  tasks: Task[];
  issues: Issue[];
  unneeded: Proof[];
  ready: boolean;
}

const identityMissing = (p: Party) =>
  ([["date of birth", p.dob], ["last four of tax ID", p.tax4], ["home address", p.address]] as const).filter(([, v]) => !v).map(([l]) => l);

const personFacts = (p: Party, group?: Fact["group"]): Fact[] => {
  const k = group ? `${group.id}:` : "";
  return [
    { key: `${k}name`, label: "Full legal name", value: p.name, group },
    { key: `${k}dob`, label: "Date of birth", value: p.dob, group },
    { key: `${k}tax4`, label: "Last four of tax ID", value: p.tax4, group },
    { key: `${k}address`, label: "Home address", value: p.address, group },
  ];
};

function needs(app: Application, partner: Partner, trace: Trace): Need[] {
  const b = app.business;
  const fact = (key: string, label: string, value: string): Fact => ({ key, label, value });
  const control = partyById(app, app.controlPerson) ?? null;
  const signers = app.signers.map((s) => partyById(app, s)!);
  const ownersCount = b.type !== "Nonprofit";
  const owners = ownersCount ? trace.people.filter((p) => p.qualifies) : [];
  const out: Need[] = [
    {
      id: "business", kind: "business", title: `Verify ${b.legalName}`, who: null,
      because: "Every business is checked against the state register and the tax record.",
      facts: [fact("legalName", "Legal name", b.legalName), fact("type", "Business type", b.type), fact("ein", "Tax number (EIN)", b.ein), fact("state", "State", b.state)],
      missing: [...(b.ein ? [] : ["tax number"]), ...(b.state ? [] : ["state"])],
    },
  ];

  const reasons = new Map<string, string[]>();
  const add = (pid: string, why: string) => reasons.set(pid, [...(reasons.get(pid) ?? []), why]);
  for (const o of owners) add(o.id, `owns ${o.because}`);
  if (control) add(control.id, "is the control person");
  for (const s of signers) add(s.id, "is an authorized signer");
  for (const [pid, why] of reasons) {
    const p = partyById(app, pid)!;
    out.push({
      id: `identity:${pid}`, kind: "identity", title: `Check identity of ${p.name}`, who: pid,
      because: `${p.name} ${why.join(", and ")}.`, facts: personFacts(p), missing: identityMissing(p),
    });
  }

  const noControl = control ? [] : ["a control person"];
  const unnamed = ownersCount && trace.untracedTooHigh ? trace.untraced.map((u) => `the owners of ${nameOf(app, u.node)}`) : [];
  const listed = [...owners.map((o) => partyById(app, o.id)!)];
  out.push({
    id: "certificate", kind: "certificate", title: "Beneficial owner certificate", who: app.controlPerson,
    because: ownersCount
      ? `Names every person with ${showBps(partner.thresholdBps)} or more, and the control person. It does not state shares.`
      : "Names the control person. A nonprofit has no owners to list.",
    facts: [
      fact("legalName", "Legal name", b.legalName),
      ...listed.flatMap((p) => personFacts(p, { id: `owner:${p.id}`, label: `Owner ${p.name}` })),
      ...(control ? personFacts(control, { id: `control:${control.id}`, label: `Control person ${control.name}` }) : []),
    ],
    missing: [...noControl, ...unnamed, ...listed.flatMap((p) => identityMissing(p).map((m) => `${m} of ${p.name}`))],
  });
  out.push({
    id: "resolution", kind: "resolution", title: "Authorized signer list", who: app.controlPerson,
    because: "The control person confirms who may act for the business.",
    facts: [
      fact("legalName", "Legal name", b.legalName),
      ...signers.flatMap((p) => {
        const group = { id: `signer:${p.id}`, label: `Signer ${p.name}` };
        return [{ key: `${group.id}:name`, label: "Full legal name", value: p.name, group }, { key: `${group.id}:title`, label: "Title", value: p.title, group }];
      }),
      ...(control ? [{ key: `by:${control.id}`, label: "Confirmed by", value: control.name, group: { id: `by:${control.id}`, label: `Confirmation by ${control.name}` } }] : []),
    ],
    missing: [...noControl, ...(signers.length ? [] : ["an authorized signer"])],
  });
  for (const p of signers)
    out.push({
      id: `agreement:${p.id}`, kind: "agreement", title: `Account agreement, ${p.name}`, who: p.id,
      because: "Each authorized signer accepts the agreement for the business.",
      facts: [
        fact("agreement", "Agreement", `${partner.name}: ${partner.agreement}`), fact("legalName", "Legal name", b.legalName),
        fact("type", "Business type", b.type), fact("name", "Signer", p.name),
      ],
      missing: [],
    });
  return out;
}

export const sameFacts = (a: Fact[], b: Fact[]) => {
  if (a.length !== b.length) return false;
  const values = new Map(a.map((f) => [f.key, f.value]));
  return b.every((f) => values.get(f.key) === f.value);
};

/** The differences between two versions of a document, one sentence each. */
export function diffFacts(old: Fact[], now: Fact[]): string[] {
  const out: string[] = [];
  const quote = (v: string) => (v ? `"${v}"` : "empty");
  const groups = (l: Fact[]) => new Map(l.filter((f) => f.group).map((f) => [f.group!.id, f.group!.label]));
  const [was, is] = [groups(old), groups(now)];
  for (const [gid, label] of was) if (!is.has(gid)) out.push(`${label} removed`);
  for (const [gid, label] of is) if (!was.has(gid)) out.push(`${label} added`);
  const before = new Map(old.map((f) => [f.key, f]));
  for (const f of now) {
    const o = before.get(f.key);
    if (o && o.value !== f.value) out.push(`${f.group ? `${was.get(f.group.id)}, ${midSentence(f.label)}` : f.label}: ${quote(o.value)} is now ${quote(f.value)}`);
  }
  return out;
}

function issuesOf(app: Application, partner: Partner, trace: Trace): Issue[] {
  const out: Issue[] = [];
  if (!app.controlPerson) out.push({ code: "no-control", text: "No control person is named. Open a person and tick Control person.", fix: null });
  if (!app.signers.length) out.push({ code: "no-signer", text: "Nobody may sign for the business. Open a person and tick Authorized signer.", fix: null });
  if (app.business.type !== "Nonprofit" && trace.untracedTooHigh)
    for (const u of trace.untraced)
      out.push({
        code: "untraced",
        text: `${u.percent} of the business sits with owners of ${nameOf(app, u.node)} who are not named. Someone there could hold ${showBps(partner.thresholdBps)} or more.`,
        fix: { kind: "holdings", id: u.node },
      });
  const adult = new Date();
  adult.setUTCFullYear(adult.getUTCFullYear() - 18);
  for (const pid of new Set([...app.signers, ...(app.controlPerson ? [app.controlPerson] : [])])) {
    const p = partyById(app, pid)!;
    if (p.dob && p.dob > adult.toISOString().slice(0, 10))
      out.push({ code: "under-age", text: `${p.name} is under 18 and cannot act for the business.`, fix: { kind: "person", id: pid } });
  }
  return out;
}

export function planFor(state: Pick<State, "app" | "proofs" | "attempts">, partner: Partner): Plan {
  const trace = traceOwnership(state.app, partner.thresholdBps);
  const list = needs(state.app, partner, trace);
  const tasks = list.map((n): Task => {
    const proofs = state.proofs.filter((p) => p.taskId === n.id);
    const match = proofs.findLast((p) => sameFacts(p.facts, n.facts));
    if (match) return { ...n, missing: [], status: "done", proof: match, changes: [], note: "" };
    const last = proofs.at(-1) ?? null;
    const attempt = state.attempts[n.id];
    const live = attempt && sameFacts(attempt.facts, n.facts) ? attempt : null;
    return {
      ...n,
      status: live ? "failed" : last ? "reopened" : "todo",
      proof: last,
      changes: last ? diffFacts(last.facts, n.facts) : [],
      note: live?.note ?? "",
    };
  });
  const issues = issuesOf(state.app, partner, trace);
  const wanted = new Set(tasks.map((t) => t.id));
  const unneeded = [...new Map(state.proofs.filter((p) => !wanted.has(p.taskId)).map((p) => [p.taskId, p])).values()];
  return { trace, tasks, issues, unneeded, ready: issues.length === 0 && tasks.every((t) => t.status === "done") };
}

/** What moving from the current application to `next` would ask of people. */
export function consequences(state: State, next: Application, partner: Partner): Consequences {
  const old = planFor(state, partner);
  const now = planFor({ ...state, app: next }, partner);
  const before = new Map(old.tasks.map((t) => [t.id, t]));
  const same = (a: Issue, b: Issue) => a.code === b.code && a.fix?.id === b.fix?.id;
  const blocks = now.issues.filter((i) => !old.issues.some((o) => same(o, i))).map((i) => i.text);
  const out: Consequences = { added: [], reopened: [], restored: [], dropped: [], kept: [], blocks };
  for (const t of now.tasks) {
    const was = before.get(t.id);
    const row = (reason: string) => ({ id: t.id, title: t.title, reason });
    if (t.status === "done") {
      if (was?.status === "done") out.kept.push(row("None of its facts changed."));
      else out.restored.push(row("Matches the version already checked or signed."));
    } else if (was?.status === "done") out.reopened.push(row(t.changes.join(". ").slice(0, 1400)));
    else if (!was) out.added.push(row(t.because));
  }
  const wanted = new Set(now.tasks.map((t) => t.id));
  for (const t of before.values()) if (!wanted.has(t.id)) out.dropped.push({ id: t.id, title: t.title, reason: "Kept on file." });
  return out;
}

export const proofOf = (t: Pick<Need, "id" | "title" | "facts">, at: string, ref: string): Proof => ({ taskId: t.id, title: t.title, facts: t.facts, at, ref });
