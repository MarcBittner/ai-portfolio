import { type Call, type Cause, type Decision, type Keys, type Level, type Policy, type PolicyDoc, decide, list } from "./iam";
import { applyDraft, type Exception } from "./exception";
import { parseTrail } from "./trail";

export const MAX_ATTACHED = 10;
export const MAX_POLICY_SIZE = 10_240;

export interface RecoveryStep { step: string; action: string; region: string; role: string }
export interface OrgNode {
  id: string;
  name: string;
  kind: "root" | "ou" | "account";
  parent: string | null;
  policies: string[];
  about?: string;
  logDays?: number;
  /** Services whose data events the loaded log covers, with the number of records or "on". */
  dataEvents?: Record<string, number | "on">;
  recoveryPlan?: RecoveryStep[];
}
export interface Control { id: string; name: string; action: string; region: string; as?: "root"; under?: string }
export interface Org {
  id: string;
  managementAccount: string;
  nodes: OrgNode[];
  policies: Policy[];
  /** "policyId/Sid" of rules that allow no exceptions. */
  noExceptions: string[];
  controls: Control[];
}

export interface Workspace {
  org: Org;
  calls: Call[];
  /** Time the policies are evaluated at. */
  date: string;
  moves: Record<string, string>;
  edits: Record<string, PolicyDoc>;
  attachments: { nodeId: string; policyId: string }[];
  exceptions: Exception[];
  held: Record<string, string>;
  answers: Record<string, string | null>;
  accepted: Record<string, string>;
  stepRegions: Record<string, string>;
  /** "account|eventID" of the records the reader loaded. */
  seen: Set<string>;
}

export interface Finding { call: Call; before: Decision; after: Decision }
export interface Question { id: string; key: string | null; principal: string; why: string; cause: Cause; calls: Call[] }
export interface BlindSpot { id: string; service: string; sid: string; policyName: string; nodeName: string; loaded: number }
export interface ControlResult { control: Control; before: boolean; after: boolean; state: "kept" | "gained" | "lost" | "open" }
export type Verdict = "go" | "stop" | "unknown" | "held" | "stays";
export interface AccountResult {
  account: OrgNode; moving: boolean; from: OrgNode; to: OrgNode; touched: boolean; verdict: Verdict;
  breaks: Finding[]; already: Finding[]; mismatches: Finding[]; opened: Finding[]; questions: Question[]; blindSpots: BlindSpot[]; controls: ControlResult[];
  worked: number; levelsBefore: Level[]; levelsAfter: Level[];
}

export const byId = (org: Org, id: string) => org.nodes.find((n) => n.id === id);

export function levels(org: Org, accountId: string, parent?: string): Level[] {
  const policies = new Map(org.policies.map((p) => [p.id, p]));
  const out: Level[] = [];
  let node = byId(org, accountId);
  let first = true;
  while (node) {
    out.unshift({ id: node.id, name: node.name, policies: node.policies.map((p) => policies.get(p)!) });
    const up: string | null = first && parent ? parent : node.parent;
    first = false;
    node = up ? byId(org, up) : undefined;
  }
  return out;
}

/** The organization with every drafted policy change, before any account moves. */
export function draftOrg(w: Workspace): { org: Org; stale: { exception: Exception; why: string }[] } {
  const org = structuredClone(w.org);
  for (const p of org.policies) if (w.edits[p.id]) p.doc = structuredClone(w.edits[p.id]);
  for (const a of w.attachments) {
    const node = byId(org, a.nodeId);
    if (node && !node.policies.includes(a.policyId)) node.policies.push(a.policyId);
  }
  const stale: { exception: Exception; why: string }[] = [];
  for (const exception of w.exceptions) {
    if (exception.account in w.held) continue;
    const i = org.policies.findIndex((p) => p.id === exception.policyId);
    try { org.policies[i] = applyDraft(org.policies[i], exception); } catch (e) { stale.push({ exception, why: (e as Error).message }); }
  }
  return { org, stale };
}

const principalScoped = (key: string) => key.toLowerCase().startsWith("aws:principaltag/");
export const answerId = (call: Call, key: string) => `${call.account}|${principalScoped(key) ? call.principal : call.id}|${key.toLowerCase()}`;

export function recoveryCalls(w: Workspace, account: OrgNode): Call[] {
  return (account.recoveryPlan ?? []).map((s, i) => {
    const id = `${account.id}|step|${i}`;
    const region = w.stepRegions[id] ?? s.region;
    return checkCall(account.id, s.action, region, `arn:aws:iam::${account.id}:role/${s.role}`, { id, source: "recovery plan", eventName: s.step });
  });
}

export function checkCall(account: string, action: string, region: string, principal: string, over: Partial<Call> = {}): Call {
  return {
    id: `check|${action}`, account, source: "check", service: action.split(":")[0], action, eventName: action.split(":")[1], region, principal, exempt: null, count: 1, lastSeen: "", outcome: "ok", raw: null, targets: [{ arn: null }],
    keys: { "aws:requestedregion": [region], "aws:principalarn": [principal], "aws:principalaccount": [account], "aws:principalisawsservice": ["false"], "aws:viaawsservice": ["false"] },
    ...over,
  };
}

function withKnown(w: Workspace, call: Call): Call {
  const keys: Keys = { ...call.keys, "aws:principalorgid": [w.org.id] };
  const prefix = [`${call.account}|${call.principal}|`, `${call.account}|${call.id}|`];
  for (const [id, value] of Object.entries(w.answers)) for (const p of prefix) if (id.startsWith(p)) keys[id.slice(p.length)] = value === null ? null : [value];
  return { ...call, keys, exempt: call.account === w.org.managementAccount ? "the management account, which service control policies do not reach" : call.exempt };
}

const evaluate = (w: Workspace, ls: Level[], call: Call) => decide(ls, withKnown(w, call), w.date);

export function controlHolds(w: Workspace, ls: Level[], account: string, c: Control, principal?: string): boolean {
  const who = c.as === "root" ? `arn:aws:iam::${account}:root` : principal ?? `arn:aws:iam::${account}:role/workload-admin`;
  const probe = checkCall(account, c.action, c.region, who);
  return evaluate(w, ls, probe).result === "blocked";
}
export const controlsFor = (org: Org, ls: Level[]) => org.controls.filter((c) => !c.under || ls.some((l) => l.id === c.under));

// S3, Lambda, DynamoDB, SQS and SNS data calls are only in the log when data events are switched on.
const DATA_ACTIONS: Record<string, string[]> = {
  s3: ["s3:GetObject", "s3:PutObject", "s3:DeleteObject", "s3:ListBucket"], lambda: ["lambda:InvokeFunction"],
  dynamodb: ["dynamodb:GetItem", "dynamodb:PutItem", "dynamodb:Query"], sqs: ["sqs:SendMessage", "sqs:ReceiveMessage"], sns: ["sns:Publish"],
};
const ruleKey = (c: Cause) => [c.kind, c.nodeId, c.policyId, c.sid].join("|");

function blindSpots(w: Workspace, account: OrgNode, calls: Call[], before: Level[], after: Level[]): BlindSpot[] {
  const perRegion = new Map<string, number>();
  for (const c of calls) perRegion.set(c.region, (perRegion.get(c.region) ?? 0) + c.count);
  const home = [...perRegion].sort((a, b) => b[1] - a[1])[0]?.[0];
  const spots = new Map<string, BlindSpot>();
  if (!home) return [];
  for (const [service, actions] of Object.entries(DATA_ACTIONS)) {
    const covered = account.dataEvents?.[service];
    if (covered === "on" || !calls.some((c) => c.service === service)) continue;
    for (const action of actions) {
      const probe = checkCall(account.id, action, home, "any caller");
      delete probe.keys["aws:principalarn"];
      const old = new Set(evaluate(w, before, probe).causes.map(ruleKey));
      for (const c of evaluate(w, after, probe).causes) {
        if (old.has(ruleKey(c))) continue;
        const id = ["blind", account.id, service, ruleKey(c)].join("|");
        spots.set(id, { id, service, sid: c.sid ?? "no Allow", policyName: c.policyName ?? "allow list", nodeName: c.nodeName, loaded: covered ?? 0 });
      }
    }
  }
  return [...spots.values()].filter((s) => !w.accepted[s.id]);
}

export function assess(w: Workspace, account: OrgNode, org: Org, parent: string): AccountResult {
  const moving = parent !== account.parent;
  const before = levels(w.org, account.id);
  const after = levels(org, account.id, parent);
  const touched = JSON.stringify(before) !== JSON.stringify(after);
  const mine = w.calls.filter((c) => c.account === account.id);
  const worked = mine.filter((c) => c.outcome === "ok");
  const r: AccountResult = {
    account, moving, from: byId(w.org, account.parent!)!, to: byId(org, parent)!, touched, verdict: "stays", breaks: [], already: [], mismatches: [], opened: [], questions: [], blindSpots: [], controls: [],
    worked: worked.reduce((n, c) => n + c.count, 0), levelsBefore: before, levelsAfter: after,
  };
  const questions = new Map<string, Question>();
  for (const call of [...mine, ...recoveryCalls(w, account)]) {
    const f: Finding = { call, before: evaluate(w, before, call), after: evaluate(w, after, call) };
    if (call.outcome !== "ok") {
      if (f.before.result === "blocked" && f.after.result !== "blocked") r.opened.push(f);
      continue;
    }
    if (f.before.result === "blocked") { (call.source === "log" ? r.mismatches : r.already).push(f); continue; }
    if (f.after.result === "blocked") { r.breaks.push(f); continue; }
    const old = new Set(f.before.causes.map(ruleKey));
    for (const cause of f.after.causes) {
      // The call works today under the same open rule, so the move does not change its answer.
      if (old.has(ruleKey(cause))) continue;
      for (const key of cause.missing.length ? cause.missing : [null]) {
        const id = key ? answerId(call, key) : ["open", call.id, ruleKey(cause)].join("|");
        if (w.accepted[id]) continue;
        const q = questions.get(id);
        if (q) { if (!q.calls.includes(call)) q.calls.push(call); } else questions.set(id, { id, key, principal: call.principal, why: cause.why, cause, calls: [call] });
      }
    }
  }
  r.questions = [...questions.values()];
  if (touched) r.blindSpots = blindSpots(w, account, worked, before, after);
  r.controls = controlsFor(org, after).map((control) => {
    const [b, a] = [controlHolds(w, before, account.id, control), controlHolds(w, after, account.id, control)];
    return { control, before: b, after: a, state: b && a ? "kept" : a ? "gained" : b ? "lost" : "open" };
  });
  const stop = r.breaks.length > 0 || r.controls.some((c) => c.state === "lost");
  const open = r.questions.length > 0 || r.blindSpots.length > 0 || r.mismatches.length > 0 || worked.length === 0;
  if (moving || touched) r.verdict = account.id in w.held ? "held" : stop ? "stop" : open ? "unknown" : moving ? "go" : "stays";
  return r;
}

export function rehearse(w: Workspace) {
  const { org, stale } = draftOrg(w);
  const accounts = org.nodes.filter((n) => n.kind === "account").map((n) => {
    const own = byId(w.org, n.id)!;
    return assess(w, own, org, w.moves[n.id] ?? own.parent!);
  });
  return { org, stale, accounts };
}

export interface Suggestion { nodeId: string; nodeName: string; policy: Policy; newlyBlocked: number }
/** The attached-nowhere-on-this-path policy that restores a lost control at the target OU and breaks the fewest calls. */
export function suggestAttachment(w: Workspace, accountId: string, controlId: string): Suggestion | null {
  const now = rehearse(w);
  const me = now.accounts.find((a) => a.account.id === accountId)!;
  const control = w.org.controls.find((c) => c.id === controlId)!;
  if (me.to.policies.length >= MAX_ATTACHED) return null;
  const count = (accounts: AccountResult[]) => accounts.reduce((n, a) => n + a.breaks.length + a.questions.length, 0);
  const options = now.org.policies
    .filter((p) => !p.awsManaged && !me.levelsAfter.some((l) => l.policies.some((q) => q.id === p.id)))
    .flatMap((policy) => {
      const next = rehearse({ ...w, attachments: [...w.attachments, { nodeId: me.to.id, policyId: policy.id }] });
      const then = next.accounts.find((a) => a.account.id === accountId)!;
      return controlHolds(w, then.levelsAfter, accountId, control) ? [{ nodeId: me.to.id, nodeName: me.to.name, policy, newlyBlocked: count(next.accounts) - count(now.accounts) }] : [];
    });
  const onlyWhereItLeaves = (p: Policy) => +w.org.nodes.every((n) => !n.policies.includes(p.id) || n.id === me.from.id);
  return options.sort((a, b) => a.newlyBlocked - b.newlyBlocked || onlyWhereItLeaves(a.policy) - onlyWhereItLeaves(b.policy))[0] ?? null;
}

export function addLogs(w: Workspace, text: string): { workspace: Workspace; message: string } {
  const got = parseTrail(text, w.seen);
  const known = new Set(w.org.nodes.filter((n) => n.kind === "account").map((n) => n.id));
  const strangers = [...new Set(got.calls.filter((c) => !known.has(c.account)).map((c) => c.account))];
  const calls = got.calls.filter((c) => known.has(c.account));
  if (!calls.length && !strangers.length && got.skipped["already loaded"]) throw new Error("These records are already loaded. Nothing was added.");
  if (!calls.length) throw new Error(strangers.length ? `No account of this organization is in the log. It holds: ${strangers.slice(0, 5).join(", ")}.` : "The file holds no usable CloudTrail record.");
  const merged = new Map(w.calls.map((c) => [c.id, c]));
  for (const c of calls) {
    const old = merged.get(c.id);
    merged.set(c.id, old ? { ...old, count: old.count + c.count, lastSeen: c.lastSeen > old.lastSeen ? c.lastSeen : old.lastSeen } : c);
  }
  const org = { ...w.org, nodes: w.org.nodes.map((n) => {
    const seen = got.dataEvents[n.id];
    if (!seen) return n;
    const dataEvents = { ...n.dataEvents };
    for (const [service, count] of Object.entries(seen)) if (dataEvents[service] !== "on") dataEvents[service] = ((dataEvents[service] as number) ?? 0) + count;
    return { ...n, dataEvents };
  }) };
  const who = new Set(calls.map((c) => c.account)).size;
  const read = calls.reduce((n, c) => n + c.count, 0);
  const left = [...Object.entries(got.skipped).map(([why, n]) => `${n} left out: ${why}`), ...(strangers.length ? [`left out: accounts not in this organization (${strangers.slice(0, 5).join(", ")})`] : [])];
  return { workspace: { ...w, org, calls: [...merged.values()], seen: got.seen }, message: [`${read} record${read === 1 ? "" : "s"} added for ${who} account${who === 1 ? "" : "s"}`, ...left].join("; ") + "." };
}

/** A calendar day between 2000 and 2100, else null: a half-typed year is not a date to evaluate at. */
export function readDay(text: string): string | null {
  const at = /^20\d\d-\d\d-\d\d$/.test(text) ? Date.parse(`${text}T12:00:00Z`) : NaN;
  return Number.isNaN(at) ? null : new Date(at).toISOString().slice(0, 10) === text ? text : null;
}

const isObject = (v: unknown): v is Record<string, unknown> => typeof v === "object" && v !== null && !Array.isArray(v);
const isText = (v: unknown): boolean => typeof v === "string" || (Array.isArray(v) && v.length > 0 && v.every((x) => typeof x === "string"));

export function checkPolicy(doc: unknown): PolicyDoc {
  if (!isObject(doc) || doc.Version !== "2012-10-17") throw new Error('A policy is an object with "Version": "2012-10-17".');
  const statements = list(doc.Statement as object | object[]);
  if (!statements.length) throw new Error("The policy has no Statement.");
  const sids = new Set<string>();
  statements.forEach((s: unknown, i) => {
    if (!isObject(s)) throw new Error(`Statement ${i + 1} is not an object.`);
    const at = typeof s.Sid === "string" ? `Statement ${s.Sid}` : `Statement ${i + 1}`;
    if (s.Sid !== undefined && !(typeof s.Sid === "string" && /^[A-Za-z0-9]+$/.test(s.Sid))) throw new Error(`${at}: Sid takes letters and digits only.`);
    if (s.Sid && sids.has(s.Sid as string)) throw new Error(`${at}: the Sid is used twice.`);
    if (s.Sid) sids.add(s.Sid as string);
    if (s.Effect !== "Allow" && s.Effect !== "Deny") throw new Error(`${at}: Effect must be Allow or Deny.`);
    if (s.Principal !== undefined || s.NotPrincipal !== undefined) throw new Error(`${at}: a service control policy has no Principal. Use a condition on aws:PrincipalArn.`);
    for (const [a, b] of [["Action", "NotAction"], ["Resource", "NotResource"]]) {
      if ((s[a] === undefined) === (s[b] === undefined)) throw new Error(`${at}: give either ${a} or ${b}.`);
      if (!isText(s[a] ?? s[b])) throw new Error(`${at}: ${s[a] === undefined ? b : a} must be text or a list of texts.`);
    }
    if (s.Condition !== undefined) {
      const ok = isObject(s.Condition) && Object.values(s.Condition).every((keys) => isObject(keys) && Object.values(keys).every((v) => isText(v) || typeof v === "boolean" || typeof v === "number"));
      if (!ok) throw new Error(`${at}: Condition must be operator, then key, then value.`);
    }
  });
  const out = { ...doc, Statement: statements } as unknown as PolicyDoc;
  const size = JSON.stringify(out).length;
  if (size > MAX_POLICY_SIZE) throw new Error(`The policy has ${size.toLocaleString("en-US")} characters without spaces. The limit is 10,240.`);
  return out;
}

export function validatePolicy(text: string): PolicyDoc {
  let doc: unknown;
  try { doc = JSON.parse(text); } catch (e) { throw new Error(`Not valid JSON: ${(e as Error).message}`); }
  return checkPolicy(doc);
}

export function validateOrg(text: string): Org {
  let o: unknown;
  try { o = JSON.parse(text); } catch (e) { throw new Error(`Not valid JSON: ${(e as Error).message}`); }
  if (!isObject(o) || !Array.isArray(o.nodes) || !Array.isArray(o.policies)) throw new Error('The organization needs the lists "nodes" and "policies". The sample shows the form.');
  const policies = o.policies.map((p: unknown) => {
    if (!isObject(p) || !/^p-[A-Za-z0-9]+$/.test(String(p.id)) || typeof p.name !== "string") throw new Error('Each policy needs an "id" such as p-abcd1234, a "name" and a "doc".');
    try { return { id: String(p.id), name: p.name, awsManaged: p.awsManaged === true, doc: checkPolicy(p.doc) }; } catch (e) { throw new Error(`Policy ${p.name}: ${(e as Error).message}`); }
  });
  if (new Set(policies.map((p) => p.id)).size !== policies.length) throw new Error("A policy id is used twice.");
  const nodes = o.nodes as OrgNode[];
  const ids = new Map<string, OrgNode>();
  for (const n of nodes) {
    if (!isObject(n) || typeof n.name !== "string" || !n.name || !["root", "ou", "account"].includes(n.kind)) throw new Error('Each node needs an "id", a "name" and the kind root, ou or account.');
    if (!(n.kind === "account" ? /^\d{12}$/ : /^(r|ou)-[a-z0-9-]+$/).test(n.id)) throw new Error(`${n.name}: "${n.id}" is not an AWS ${n.kind} id.`);
    if (ids.has(n.id)) throw new Error(`The id ${n.id} is used twice.`);
    ids.set(n.id, n);
    if (!Array.isArray(n.policies) || !n.policies.length) throw new Error(`${n.name} has no policy attached. AWS keeps at least one on every root, OU and account.`);
    if (n.policies.length > MAX_ATTACHED) throw new Error(`${n.name} has ${n.policies.length} policies attached. The limit is ${MAX_ATTACHED}.`);
    for (const p of n.policies) if (!policies.some((q) => q.id === p)) throw new Error(`${n.name} refers to policy ${p}, which is not in the file.`);
    if (n.kind === "root") n.parent = null;
    if (n.about !== undefined && typeof n.about !== "string") throw new Error(`${n.name}: about must be text.`);
    if (n.logDays !== undefined && typeof n.logDays !== "number") throw new Error(`${n.name}: logDays must be a number.`);
    if (n.dataEvents !== undefined && !(isObject(n.dataEvents) && Object.values(n.dataEvents).every((v) => v === "on" || typeof v === "number"))) throw new Error(`${n.name}: dataEvents takes a service name with "on" or a number of records.`);
    if (n.recoveryPlan !== undefined && !Array.isArray(n.recoveryPlan)) throw new Error(`${n.name}: recoveryPlan must be a list of steps.`);
    for (const s of n.recoveryPlan ?? []) if (![s?.step, s?.action, s?.region, s?.role].every((x) => typeof x === "string") || !/^[a-z0-9-]+:\w+$/i.test(s.action)) throw new Error(`${n.name}: a recovery step needs step, action, region and role.`);
  }
  if (nodes.filter((n) => n.kind === "root").length !== 1) throw new Error("The organization needs exactly one root.");
  for (const n of nodes) {
    const seen = new Set<string>();
    let at: OrgNode | undefined = n;
    while (at && at.kind !== "root") {
      if (seen.has(at.id)) throw new Error(`${n.name} is in a loop of parents.`);
      seen.add(at.id);
      const up: OrgNode | undefined = ids.get(at.parent ?? "");
      if (!up || up.kind === "account") throw new Error(`${at.name} has no valid parent.`);
      at = up;
    }
    if (n.kind === "ou" && seen.size > 5) throw new Error(`${n.name} is more than five OUs deep.`);
  }
  if (!nodes.some((n) => n.kind === "account")) throw new Error("The organization has no account.");
  const controls = (Array.isArray(o.controls) ? o.controls : []) as Control[];
  for (const c of controls) if (![c?.id, c?.name, c?.action, c?.region].every((x) => typeof x === "string") || !c.action.includes(":")) throw new Error("Each control needs id, name, action and region.");
  if (new Set(controls.map((c) => c.id)).size !== controls.length) throw new Error("A guardrail id is used twice.");
  return { id: String(o.id ?? "o-unknown"), managementAccount: String(o.managementAccount ?? ""), nodes, policies, noExceptions: list(o.noExceptions as string[]).map(String), controls };
}
