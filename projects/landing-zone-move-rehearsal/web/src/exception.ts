import { type Cause, type Conditions, type Policy, type Statement, causeKey, list } from "./iam";
import { type Finding, type Workspace, byId, controlHolds, controlsFor, draftOrg, recoveryCalls, rehearse } from "./rehearse";
import { decide } from "./iam";

export interface Exception {
  id: string; account: string; policyId: string; nodeId: string; kind: "deny" | "no-allow"; sid: string | null;
  actions: string[]; principal: string; regions: string[]; until: string; reason: string;
}

const has = (items: string[], x: string) => items.some((i) => i.toLowerCase() === x.toLowerCase());
const endOf = (day: string) => `${day}T23:59:59Z`;

function plus(condition: Conditions | undefined, operator: string, key: string, value: string): Conditions {
  const out: Conditions = structuredClone(condition ?? {});
  const keys = (out[operator] ??= {});
  const known = Object.keys(keys).find((k) => k.toLowerCase() === key.toLowerCase());
  // Values of a negated operator exclude one another, so a second one can join. For any other operator it would widen the rule.
  if (known && operator !== "ArnNotLike") throw new Error(`The rule already has ${operator} on ${key}. Edit the policy by hand.`);
  keys[known ?? key] = known ? [...list(keys[known]), value] : operator.startsWith("Date") ? value : [value];
  return out;
}

function plusRegions(condition: Conditions | undefined, regions: string[]): Conditions | null {
  const out: Conditions = structuredClone(condition ?? {});
  for (const op of ["StringNotEquals", "StringNotLike", "StringNotEqualsIfExists"]) {
    const key = Object.keys(out[op] ?? {}).find((k) => k.toLowerCase() === "aws:requestedregion");
    if (key) { out[op][key] = [...new Set([...list(out[op][key]), ...regions])]; return out; }
  }
  return null;
}

/** True when the rule names these actions so that they can be taken out one by one. */
export function canSplit(s: Statement, actions: string[]): boolean {
  return s.NotAction !== undefined || actions.every((a) => has(list(s.Action), a));
}

export function applyDraft(policy: Policy, ex: Exception): Policy {
  const statements = policy.doc.Statement;
  const free = (base: string) => { let n = 1; while (statements.some((s) => s.Sid === `${base}Ex${n}`)) n++; return `${base}Ex${n}`; };
  const done = (Statement: Statement[]): Policy => ({ ...policy, doc: { ...policy.doc, Statement } });
  if (ex.kind === "no-allow") {
    const Condition = plus(plus({ StringEquals: { "aws:RequestedRegion": ex.regions } }, "ArnLike", "aws:PrincipalArn", ex.principal), "DateLessThan", "aws:CurrentTime", endOf(ex.until));
    return done([...statements, { Sid: free("Allow"), Effect: "Allow", Action: ex.actions, Resource: "*", Condition }]);
  }
  const at = statements.findIndex((s) => s.Sid === ex.sid);
  if (at < 0) throw new Error(`The rule ${ex.sid} is no longer in ${policy.name}.`);
  const rule = statements[at];
  const split = canSplit(rule, ex.actions);
  const sid = free(rule.Sid!);
  const { Action: _a, NotAction: _n, Condition, ...rest } = rule;
  const what: Partial<Statement> = split ? { Action: ex.actions } : { Action: rule.Action };
  const build = (Sid: string, condition: Conditions): Statement => ({ ...rest, Sid, ...what, Condition: condition }) as Statement;
  const ends = Condition?.ArnLike ? "ArnEquals" : "ArnLike"; // the same comparison under a free operator name

  const added = [
    build(sid, plus(Condition, "ArnNotLike", "aws:PrincipalArn", ex.principal)),
    build(`${sid}Ends`, plus(plus(Condition, ends, "aws:PrincipalArn", ex.principal), "DateGreaterThan", "aws:CurrentTime", endOf(ex.until))),
  ];
  const regions = plusRegions(Condition, ex.regions);
  if (regions) added.push(build(`${sid}Region`, regions));
  let kept: Statement[] = [];
  if (split && rule.NotAction !== undefined) kept = [{ ...rule, NotAction: [...list(rule.NotAction), ...ex.actions] }];
  else if (split) {
    const left = list(rule.Action).filter((a) => !has(ex.actions, a));
    if (left.length) kept = [{ ...rule, Action: left }];
  }
  return done([...statements.slice(0, at), ...kept, ...added, ...statements.slice(at + 1)]);
}

export function draftException(w: Workspace, account: string, breaks: Finding[], cause: Cause, until: string, reason = ""): Exception {
  const same = breaks.filter((b) => b.after.causes.some((c) => causeKey(c) === causeKey(cause)));
  if (!same.length) throw new Error("No call is stopped by this rule any more.");
  const principal = same[0].call.principal;
  const calls = same.filter((b) => b.call.principal === principal).map((b) => b.call);
  const actions = [...new Set(calls.map((c) => c.action))];
  if (actions.includes(null)) throw new Error("The log does not name the IAM action of one of these calls. Edit the policy by hand.");
  const { org } = draftOrg(w);
  let policyId = cause.policyId;
  if (cause.kind === "no-allow") {
    const own = byId(org, cause.nodeId)!.policies.map((id) => org.policies.find((p) => p.id === id)!);
    policyId = own.find((p) => !p.awsManaged && p.doc.Statement.some((s) => s.Effect === "Allow"))?.id ?? null;
    if (!policyId) throw new Error(`${cause.nodeName} has no allow list of its own to extend.`);
  } else {
    if (cause.sid === null) throw new Error("The rule has no Sid. Give it one before you draft an exception.");
    const root = cause.sid.replace(/(Ex\d+(Ends|Region)?)+$/, "");
    if (w.org.noExceptions.includes(`${policyId}/${root}`)) throw new Error(`${root} allows no exceptions. The workload has to change.`);
    if (org.policies.find((p) => p.id === policyId)?.awsManaged) throw new Error("AWS manages this policy. It cannot be edited.");
  }
  return {
    id: `${account}|${policyId}|${cause.sid}|${principal}|${until}`, account, policyId: policyId!, nodeId: cause.nodeId, kind: cause.kind, sid: cause.sid,
    actions: actions as string[], principal, regions: [...new Set(calls.map((c) => c.region))], until, reason,
  };
}

export interface Proof { id: string; ok: boolean; text: string; blocks: boolean }

/** Checks a drafted exception from both sides: what it repairs, and what it must not open. */
export function exceptionProof(w: Workspace, ex: Exception): Proof[] {
  const next: Workspace = { ...w, exceptions: [...w.exceptions, ex] };
  const now = rehearse(w);
  const then = rehearse(next);
  const failed = then.stale.find((s) => s.exception === ex);
  if (failed) return [{ id: "applies", ok: false, text: failed.why, blocks: true }];
  const mine = now.accounts.find((a) => a.account.id === ex.account)!;
  const after = then.accounts.find((a) => a.account.id === ex.account)!;
  const pool = [...w.calls.filter((c) => c.account === ex.account && c.outcome === "ok"), ...recoveryCalls(w, mine.account)];
  const calls = pool.filter((c) => c.principal === ex.principal && ex.actions.includes(c.action!) && mine.breaks.some((b) => b.call.id === c.id));
  const as = (over: { principal?: string; region?: string }, date = w.date) => calls.map((c) => {
    const keys = { ...c.keys };
    if (over.principal) keys["aws:principalarn"] = [over.principal];
    if (over.region) keys["aws:requestedregion"] = [over.region];
    return decide(after.levelsAfter, { ...c, ...over, keys }, date).result;
  });
  const every = (r: string[], want: string) => r.length > 0 && r.every((x) => x === want);
  const role = ex.principal.split("/").pop();
  const proof: Proof[] = [];
  const works = calls.filter((c) => !after.breaks.some((b) => b.call.id === c.id)).length;
  proof.push({ id: "fixes", ok: works === calls.length && works > 0, blocks: false, text: works === calls.length ? `${works} of ${calls.length} kinds of call by ${role} work after the move.` : `${works} of ${calls.length} kinds of call work. Another rule still stops the rest and needs its own answer.` });
  const others = as({ principal: `arn:aws:iam::${ex.account}:role/any-other-role` });
  const closed = every(others, "blocked");
  proof.push({ id: "others", ok: closed, blocks: true, text: closed ? "The same calls by any other role stay blocked." : "Another role could make the same calls." });
  const rule = draftOrg(w).org.policies.find((p) => p.id === ex.policyId)!.doc.Statement.find((s) => s.Sid === ex.sid);
  if (ex.kind === "no-allow" || plusRegions(rule?.Condition, [])) {
    const elsewhere = ["eu-west-1", "ap-south-1", "sa-east-1", "ca-central-1"].find((x) => !ex.regions.includes(x)) ?? "af-south-1";
    const shut = every(as({ region: elsewhere }), "blocked");
    proof.push({ id: "regions", ok: shut, blocks: true, text: shut ? `It works in ${ex.regions.join(", ")} only. Tried in ${elsewhere}: blocked.` : `Tried in ${elsewhere}: the calls would get through there too.` });
  }
  const dayAfter = new Date(Date.parse(endOf(ex.until)) + 60_000).toISOString();
  const [later, ends] = [ex.until > w.date.slice(0, 10), every(as({}, dayAfter), "blocked")];
  proof.push({ id: "expires", ok: later && ends, blocks: true, text: !later ? `The end date ${ex.until} is not after ${w.date.slice(0, 10)}, the move date.` : ends ? `It ends by itself: one minute after ${ex.until} the calls are blocked again.` : `The calls would still work after ${ex.until}.` });
  if (ex.kind === "deny" && rule && !canSplit(rule, ex.actions))
    proof.push({ id: "wide", ok: false, blocks: false, text: `The rule uses a wildcard, so ${role} is let off everything it denies (${list(rule.Action).slice(0, 4).join(", ")}), not only these calls. List the actions in the rule to narrow this.` });
  const opened = controlsFor(then.org, after.levelsAfter).filter((c) => controlHolds(w, mine.levelsAfter, ex.account, c, ex.principal) && !controlHolds(next, after.levelsAfter, ex.account, c, ex.principal));
  proof.push({ id: "controls", ok: !opened.length, blocks: true, text: opened.length ? `It would let ${role} past: ${opened.map((c) => c.name).join(", ")}.` : `${role} still cannot pass any of the ${after.controls.length} standard guardrails.` });
  const rest = then.accounts.filter((a) => a.account.id !== ex.account && a.levelsAfter.some((l) => l.policies.some((p) => p.id === ex.policyId)));
  const worse = rest.filter((a) => { const old = now.accounts.find((x) => x.account.id === a.account.id)!; return a.breaks.length > old.breaks.length || a.controls.some((c, i) => c.after !== old.controls[i]?.after); });
  proof.push({ id: "neighbours", ok: !worse.length, blocks: true, text: worse.length ? `It changes the result for ${worse.map((a) => a.account.name).join(", ")}.` : `${rest.reduce((n, a) => n + a.worked, 0).toLocaleString("en-US")} logged calls in ${rest.length} other account${rest.length === 1 ? "" : "s"} under this policy: no change.` });
  return proof;
}
