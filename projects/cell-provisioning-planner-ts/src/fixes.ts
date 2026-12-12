import { PARTITION_VALUES, PORTABLE, check } from "./checks.js";
import { type Doc, type Rec, VCPU, changedCells, clone, desiredState, major, ops, partition, vcpus } from "./model.js";

export function sequence(doc: Doc): string[][] {
  const cap = doc.policy.max_wave_traffic;
  const todo = changedCells(doc);
  const waves: string[][] = [];
  const canary = todo.filter((c) => doc.cells[c].tier !== "prod").sort();
  if (canary.length) waves.push(canary);
  const firstProd = waves.length;
  const prod = todo.filter((c) => doc.cells[c].tier === "prod").sort((a, b) => doc.cells[b].traffic - doc.cells[a].traffic || (a < b ? -1 : a > b ? 1 : 0));
  for (const cid of prod) {
    const pair = doc.cells[cid].dr_pair;
    const slot = waves.slice(firstProd).find((w) => w.reduce((a, x) => a + doc.cells[x].traffic, 0) + doc.cells[cid].traffic <= cap && !w.includes(pair));
    if (slot) slot.push(cid);
    else waves.push([cid]);
  }
  return waves.map((w) => [...w].sort());
}

function fixQuota(doc: Doc, cid: string): string {
  const c = doc.cells[cid];
  const want = desiredState(c, doc.changes[cid]);
  const excess = vcpus(want) - c.quota_vcpu;
  let name = "";
  let best = -1;
  for (const [n, g] of Object.entries<Rec>(want.instances)) {
    if (g.count * VCPU[g.class] > best) {
      best = g.count * VCPU[g.class];
      name = n;
    }
  }
  const per = VCPU[want.instances[name].class];
  const next = want.instances[name].count - Math.ceil(excess / per);
  doc.changes[cid][`instances.${name}.count`] = next;
  return `scale ${name} to ${next} instances so the cell stays inside its ${c.quota_vcpu} vCPU quota`;
}

function fixPartition(doc: Doc, cid: string): string {
  const part = partition(doc.cells[cid].region);
  const want = desiredState(doc.cells[cid], doc.changes[cid]);
  const notes: string[] = [];
  for (const key of ["storage_type", "router_runtime"]) {
    if (want[key] !== undefined && !PARTITION_VALUES[key][part].includes(want[key])) {
      doc.changes[cid][key] = PORTABLE[key];
      notes.push(`${key} to ${PORTABLE[key]}`);
    }
  }
  return `use the ${part} equivalent: ${notes.join(", ")}`;
}

function fixSkew(doc: Doc, cid: string): string {
  const live = major(doc.cells[cid].live.engine_major);
  const want = major(doc.changes[cid].engine_major);
  if (want < live) {
    delete doc.changes[cid].engine_major;
    return `drop the downgrade to ${want}: an Aurora cluster cannot be rolled back to an older major, keep ${live}`;
  }
  doc.changes[cid].engine_major = live + 1;
  return `upgrade to PostgreSQL ${live + 1} now and schedule the step to ${want} as a separate change after the wave is healthy`;
}

function fixDrift(doc: Doc, cid: string): string {
  const gone = (doc.cells[cid].manual_overrides as string[]).filter((p) => p in doc.changes[cid]);
  for (const p of gone) delete doc.changes[cid][p];
  return `keep the live value for ${gone.join(", ")} and record it in the declared state before the next change`;
}

export function applyFix(doc: Doc, f: Rec): [Doc, string] {
  const d = clone(doc);
  const cid = f.cells[0];
  if (f.code === "QUOTA_EXCEEDED") return [d, fixQuota(d, cid)];
  if (f.code === "PARTITION_MISMATCH") return [d, fixPartition(d, cid)];
  if (f.code === "UPGRADE_SKEW") return [d, fixSkew(d, cid)];
  if (f.code === "UNMANAGED_DRIFT") return [d, fixDrift(d, cid)];
  d.waves = sequence(d);
  return [d, `re-sequence into ${d.waves.length} waves: staging first, at most ${d.policy.max_wave_traffic}% of traffic per wave, never both halves of a DR pair together`];
}

function prune(doc: Doc): void {
  for (const cid of Object.keys(doc.changes)) if (ops(doc.cells[cid], doc.changes[cid]).length === 0) doc.changes[cid] = {};
  if (doc.waves !== null) {
    const changed = new Set(changedCells(doc));
    doc.waves = doc.waves.map((w) => w.filter((c) => changed.has(c))).filter((w) => w.length > 0);
  }
}

const SEQUENCING = new Set(["DR_PAIR_COLLISION", "BLAST_RADIUS"]);

export function fixAll(doc: Doc, findings: Rec[]): Doc {
  let d = clone(doc);
  for (const f of findings) if (!SEQUENCING.has(f.code)) d = applyFix(d, f)[0];
  prune(d);
  if (findings.some((f) => SEQUENCING.has(f.code))) d.waves = sequence(d);
  return d;
}

export function verifyEach(doc: Doc, findings: Rec[]): Rec[] {
  const before = new Set(findings.map((f) => f.id));
  return findings.map((f) => {
    const [fixed, summary] = applyFix(doc, f);
    prune(fixed);
    if (SEQUENCING.has(f.code)) fixed.waves = sequence(fixed);
    const after = check(fixed).map((x) => x.id);
    return { summary, verified: !after.includes(f.id) && after.every((i) => before.has(i)) };
  });
}
