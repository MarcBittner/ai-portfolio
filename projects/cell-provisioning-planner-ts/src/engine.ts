import { createHash } from "node:crypto";
import { check, waveTraffic } from "./checks.js";
import { applyFix, fixAll, verifyEach } from "./fixes.js";
import { type Doc, type Rec, changedCells, desiredState, dump, ops, parseDoc, partition, vcpus, waveList } from "./model.js";

export class Blocked extends Error {
  constructor(message: string, public findings: string[]) {
    super(message);
  }
}
export class ApprovalRequired extends Error {}

const lines = (s: string): string[] => (s === "" ? [] : s.replace(/\n$/, "").split("\n"));

export function unifiedDiff(beforeText: string, afterText: string, ctx = 1): string[] {
  const a = lines(beforeText);
  const b = lines(afterText);
  const n = a.length;
  const m = b.length;
  const lcs: number[][] = Array.from({ length: n + 1 }, () => new Array<number>(m + 1).fill(0));
  for (let i = n - 1; i >= 0; i--) for (let j = m - 1; j >= 0; j--) lcs[i][j] = a[i] === b[j] ? lcs[i + 1][j + 1] + 1 : Math.max(lcs[i + 1][j], lcs[i][j + 1]);
  const steps: Array<[" " | "-" | "+", string]> = [];
  let i = 0;
  let j = 0;
  while (i < n || j < m) {
    if (i < n && j < m && a[i] === b[j]) { steps.push([" ", a[i]]); i++; j++; }
    else if (i < n && (j === m || lcs[i + 1][j] >= lcs[i][j + 1])) { steps.push(["-", a[i]]); i++; }
    else { steps.push(["+", b[j]]); j++; }
  }
  const changed = steps.map((o, k) => (o[0] !== " " ? k : -1)).filter((k) => k >= 0);
  if (!changed.length) return [];
  const groups: Array<[number, number]> = [];
  for (const k of changed) {
    const last = groups[groups.length - 1];
    if (last && k - last[1] <= 2 * ctx + 1) last[1] = k;
    else groups.push([k, k]);
  }
  const out: string[] = [];
  for (const [lo, hi] of groups) {
    const s = Math.max(0, lo - ctx);
    const e = Math.min(steps.length - 1, hi + ctx);
    const slice = steps.slice(s, e + 1);
    const aStart = steps.slice(0, s).filter((o) => o[0] !== "+").length;
    const bStart = steps.slice(0, s).filter((o) => o[0] !== "-").length;
    const aLen = slice.filter((o) => o[0] !== "+").length;
    const bLen = slice.filter((o) => o[0] !== "-").length;
    out.push(`@@ -${aStart + 1},${aLen} +${bStart + 1},${bLen} @@`);
    for (const [t, text] of slice) out.push(t + text);
  }
  return out;
}

function waveViews(doc: Doc): Rec[] {
  const cap = doc.policy.max_wave_traffic;
  return waveList(doc).map((w, i) => {
    const t = waveTraffic(doc, w);
    return { n: i + 1, cells: w, traffic: t, over_cap: t > cap, tenants: Object.values(doc.routing).filter((c) => w.includes(c)).length };
  });
}

const sortKeys = (v: any): any => (Array.isArray(v) ? v.map(sortKeys) : v && typeof v === "object" ? Object.fromEntries(Object.keys(v).sort().map((k) => [k, sortKeys(v[k])])) : v);

export function planHash(doc: Doc): string {
  return createHash("sha256").update(JSON.stringify(sortKeys({ c: doc.changes, w: waveList(doc) }))).digest("hex").slice(0, 16);
}

function fixDiff(doc: Doc, f: Rec, fixed: Doc): string[] {
  if (f.code === "DR_PAIR_COLLISION" || f.code === "BLAST_RADIUS") return unifiedDiff(dump({ waves: waveList(doc) }), dump({ waves: waveList(fixed) }));
  const cid = f.cells[0];
  return unifiedDiff(dump({ [cid]: doc.changes[cid] ?? {} }), dump({ [cid]: fixed.changes[cid] ?? {} }));
}

const nonEmpty = (changes: Record<string, Rec>): Record<string, Rec> => Object.fromEntries(Object.entries(changes).filter(([, v]) => Object.keys(v).length > 0));

function routingTable(doc: Doc, requested: Rec[], proposed: Rec[]): Rec[] {
  const waveOf = (waves: Rec[], cid: string): number | null => waves.find((w) => w.cells.includes(cid))?.n ?? null;
  return Object.entries(doc.routing).map(([tenant, cid]) => ({
    tenant, cell: cid, region: doc.cells[cid].region, failover: doc.cells[cid].dr_pair, wave_requested: waveOf(requested, cid), wave_proposed: waveOf(proposed, cid),
  }));
}

export function review(text: string): Rec {
  const doc = parseDoc(text);
  const findings = check(doc);
  const checked = verifyEach(doc, findings);
  findings.forEach((f, i) => {
    const [fixed] = applyFix(doc, f);
    f.fix = { ...checked[i], diff: fixDiff(doc, f, fixed) };
  });
  const proposed = findings.length ? fixAll(doc, findings) : doc;
  const left = check(proposed);
  const cells = changedCells(doc).map((cid) => {
    const c = doc.cells[cid];
    const ch = doc.changes[cid] ?? {};
    return {
      id: cid, region: c.region, partition: partition(c.region), tier: c.tier, traffic: c.traffic, dr_pair: c.dr_pair,
      tenants: Object.values(doc.routing).filter((x) => x === cid).length, ops: ops(c, ch),
      vcpu: { live: vcpus(c.live), desired: vcpus(desiredState(c, ch)), quota: c.quota_vcpu },
    };
  });
  const requestedWaves = waveViews(doc);
  const proposedWaves = waveViews(proposed);
  return {
    title: doc.title, policy: doc.policy, cells, fleet_cells: Object.keys(doc.cells).length,
    requested: { waves: requestedWaves, rollout: doc.waves === null ? "all-at-once" : "waves" },
    findings,
    proposed: {
      waves: proposedWaves, hash: planHash(proposed), findings_left: left.map((f) => f.id), ready: left.length === 0, changes: nonEmpty(proposed.changes),
      diff: unifiedDiff(dump({ changes: nonEmpty(doc.changes), waves: waveList(doc) }), dump({ changes: nonEmpty(proposed.changes), waves: waveList(proposed) })),
    },
    routing: routingTable(doc, requestedWaves, proposedWaves),
  };
}

function chain(entries: Rec[]): Rec[] {
  let prev = "0".repeat(16);
  entries.forEach((e, i) => {
    e.seq = i + 1;
    e.prev = prev;
    e.hash = createHash("sha256").update(prev + JSON.stringify(sortKeys({ actor: e.actor, action: e.action, target: e.target, outcome: e.outcome }))).digest("hex").slice(0, 16);
    prev = e.hash;
  });
  return entries;
}

export function apply(text: string, target: string, approver: string, plan: string): Rec {
  const rev = review(text);
  if (target === "requested" && rev.findings.length) throw new Blocked(`BLOCKED: the requested change has ${rev.findings.length} unresolved finding(s)`, rev.findings.map((f: Rec) => f.id));
  if (!rev.proposed.ready) throw new Blocked("BLOCKED: no safe plan could be produced", rev.proposed.findings_left);
  if (plan !== rev.proposed.hash) throw new Blocked("BLOCKED: the plan changed since it was reviewed; review it again", []);
  if (!approver.trim()) throw new ApprovalRequired("approval required: name the approver before anything is applied");
  const who = approver.trim().slice(0, 60);
  const audit: Rec[] = [{ actor: who, action: "approve", target: `plan ${plan}`, outcome: "approved" }];
  for (const w of rev.proposed.waves as Rec[]) {
    audit.push({ actor: "planner", action: "wave-start", target: `wave ${w.n}: ${w.cells.join(", ")} (${w.traffic}% of traffic, ${w.tenants} tenants)`, outcome: "started" });
    for (const cid of w.cells as string[]) {
      const n = (rev.cells as Rec[]).find((c) => c.id === cid)!.ops.length;
      audit.push({ actor: "planner", action: "apply", target: cid, outcome: `${n} operation(s) applied (simulated)` });
    }
    audit.push({ actor: "planner", action: "health-gate", target: `wave ${w.n}`, outcome: "passed (simulated)" });
  }
  audit.push({ actor: "planner", action: "complete", target: rev.title, outcome: `${rev.proposed.waves.length} wave(s) done` });
  return { applied: true, simulated: true, plan, audit: chain(audit) };
}
