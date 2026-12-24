import { type AccountResult, MAX_ATTACHED, MAX_POLICY_SIZE, type Org, type Workspace, assess, byId, rehearse } from "./rehearse";

export interface Step { title: string; command: string; undo: string; replayed: number; newlyBlocked: number }
export interface Plan { steps: Step[]; refused: string[]; leftOut: { name: string; why: string }[]; script: string }

const safe = (s: string) => s.replace(/[^A-Za-z0-9._-]+/g, "-");
const plain = (s: string) => s.replace(/[^\x20-\x7e]+/g, " ");

export function whyNot(a: AccountResult, w: Workspace): string {
  if (a.verdict === "held") return `held back: ${w.held[a.account.id] || "no reason given"}`;
  const lost = a.controls.filter((c) => c.state === "lost").length;
  const open = a.questions.length + a.blindSpots.length;
  return [
    a.breaks.length && `${a.breaks.length} kind${a.breaks.length === 1 ? "" : "s"} of call would stop`, lost && `${lost} guardrail${lost === 1 ? "" : "s"} would be lost`,
    open && `${open} open question${open === 1 ? "" : "s"}`, a.mismatches.length && "the log contradicts the policies", !a.worked && "no log to replay",
  ].filter(Boolean).join(", ") || "nothing it needs is stopped";
}

/** Steps in the order they are safe to run. The whole organization is replayed after each one, not only at the end. */
export function buildPlan(w: Workspace): Plan {
  const r = rehearse(w);
  const moving = r.accounts.filter((a) => a.moving);
  const ready = moving.filter((a) => a.verdict === "go");
  const leftOut = moving.filter((a) => a.verdict !== "go").map((a) => ({ name: a.account.name, why: whyNot(a, w) }));
  const refused: string[] = [];
  if (!ready.length) refused.push("No account may move yet.");
  for (const a of r.accounts) if (!a.moving && (a.verdict === "stop" || a.verdict === "unknown")) refused.push(`${a.account.name} stays where it is, but your policy edits touch it: ${whyNot(a, w)}.`);
  for (const s of r.stale) refused.push(`The exception for ${s.exception.principal.split("/").pop()} no longer applies: ${s.why}`);

  const now: Org = structuredClone(w.org);
  const parents: Record<string, string> = {};
  const replay = () => {
    let replayed = 0;
    let newlyBlocked = 0;
    const who: string[] = [];
    for (const n of now.nodes) {
      if (n.kind !== "account") continue;
      const own = byId(w.org, n.id)!;
      const a = assess(w, own, now, parents[n.id] ?? own.parent!);
      replayed += a.worked;
      const bad = a.breaks.length + a.controls.filter((c) => c.state === "lost").length;
      if (bad) who.push(n.name);
      newlyBlocked += bad;
    }
    return { replayed, newlyBlocked, who };
  };
  const steps: Step[] = [];
  const files: string[] = [];
  const add = (title: string, command: string, undo: string) => {
    const { who, ...result } = replay();
    if (who.length) refused.push(`After "${title}", calls or guardrails would fail in ${who.join(", ")}.`);
    steps.push({ title, command, undo, ...result });
  };
  for (const a of w.attachments) {
    const [node, policy] = [byId(now, a.nodeId)!, now.policies.find((p) => p.id === a.policyId)!];
    node.policies.push(a.policyId);
    if (node.policies.length > MAX_ATTACHED) refused.push(`${node.name} would have ${node.policies.length} policies attached. The limit is ${MAX_ATTACHED}.`);
    const args = `--policy-id ${a.policyId} --target-id ${a.nodeId}`;
    add(`Attach ${policy.name} to ${node.name}`, `aws organizations attach-policy ${args}`, `aws organizations detach-policy ${args}`);
  }
  for (const p of r.org.policies) {
    const old = now.policies.find((q) => q.id === p.id)!;
    const [was, will] = [JSON.stringify(old.doc), JSON.stringify(p.doc)];
    if (was === will) continue;
    if (will.length > MAX_POLICY_SIZE) refused.push(`${p.name} would have ${will.length} characters. The limit is 10,240.`);
    old.doc = p.doc;
    const file = `${safe(p.name)}-${p.id}`;
    files.push(`cat > '${file}.new.json' <<'JSON'\n${will}\nJSON`, `cat > '${file}.old.json' <<'JSON'\n${was}\nJSON`);
    const cmd = (v: string) => `aws organizations update-policy --policy-id ${p.id} --content 'file://${file}.${v}.json'`;
    add(`Update ${p.name}`, cmd("new"), cmd("old"));
  }
  const needsException = (a: AccountResult) => +w.exceptions.some((e) => e.account === a.account.id);
  for (const a of [...ready].sort((x, y) => needsException(x) - needsException(y) || x.worked - y.worked)) {
    parents[a.account.id] = a.to.id;
    const move = (from: string, to: string) => `aws organizations move-account --account-id ${a.account.id} --source-parent-id ${from} --destination-parent-id ${to}`;
    add(`Move ${a.account.name} to ${a.to.name}`, move(a.from.id, a.to.id), move(a.to.id, a.from.id));
  }
  return { steps, refused: [...new Set(refused)], leftOut, script: refused.length ? "" : script(w, steps, files, leftOut) };
}

function script(w: Workspace, steps: Step[], files: string[], leftOut: Plan["leftOut"]): string {
  const live = w.exceptions.filter((e) => !(e.account in w.held));
  const signed = [...Object.values(w.accepted), ...Object.entries(w.answers).map(([id, v]) => `${id.split("|").slice(1).join(" ")} = ${v ?? "not set"} (answered by the reviewer)`)];
  const regions = w.org.nodes.flatMap((n) => (n.recoveryPlan ?? []).flatMap((s, i) => { const r = w.stepRegions[`${n.id}|step|${i}`]; return r && r !== s.region ? [`${n.name}: "${s.step}" must run in ${r}, not ${s.region}`] : []; }));
  const note = (title: string, lines: string[]) => (lines.length ? [`# ${title}`, ...lines.map((l) => `#   ${plain(l)}`)] : []);
  return [
    "#!/usr/bin/env bash",
    "# Account move plan. Run it with the credentials of the management account, one step at a time:",
    "#   bash plan.sh 1        run step 1",
    "#   bash plan.sh undo 1   take step 1 back. Undo the last step first.",
    ...note("Steps, each replayed against the logged calls:", steps.map((s, i) => `${i + 1}. ${s.title}: ${s.replayed} calls replayed, ${s.newlyBlocked} newly blocked`)),
    ...note("Not in this plan:", leftOut.map((l) => `${l.name}: ${l.why}`)),
    ...note("Exceptions, which end by themselves:", live.map((e) => `${e.principal} until ${e.until}: ${e.actions.join(", ")} in ${e.regions.join(", ")}. ${e.reason}`)),
    ...note("Confirm before step 1:", regions),
    ...note("Taken on someone's word, not from the log:", signed),
    "# After each step, look for new refusals in the CloudTrail log group (CloudWatch Logs Insights):",
    "#   fields @timestamp, recipientAccountId, eventSource, eventName, userIdentity.sessionContext.sessionIssuer.arn",
    "#   | filter errorCode like /AccessDenied|Unauthorized/ and errorMessage like /service control policy/",
    "set -euo pipefail",
    ...files,
    'case "$*" in',
    ...steps.flatMap((s, i) => [`  ${i + 1}) ${s.command} ;;`, `  "undo ${i + 1}") ${s.undo} ;;`]),
    `  *) echo "usage: bash plan.sh 1..${steps.length} | undo 1..${steps.length}" >&2; exit 2 ;;`,
    "esac",
    "",
  ].join("\n");
}
