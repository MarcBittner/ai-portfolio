import { type Doc, type Rec, VCPU, changedCells, desiredState, major, ops, partition, vcpus, waveList } from "./model.js";

export const CODES = ["QUOTA_EXCEEDED", "PARTITION_MISMATCH", "UPGRADE_SKEW", "UNMANAGED_DRIFT", "DR_PAIR_COLLISION", "BLAST_RADIUS"];

export const PARTITION_VALUES: Record<string, Record<string, string[]>> = {
  storage_type: { aws: ["aurora", "aurora-iopt1"], "aws-us-gov": ["aurora"] },
  router_runtime: { aws: ["ecs-fargate", "eks"], "aws-us-gov": ["ecs-fargate"] },
};
export const PORTABLE: Record<string, string> = { storage_type: "aurora", router_runtime: "ecs-fargate" };

const TITLES: Record<string, [string, string]> = {
  QUOTA_EXCEEDED: ["Requested capacity is over the cell's vCPU quota", "The apply would fail part way through, leaving the Aurora cluster half scaled."],
  PARTITION_MISMATCH: ["Setting is not offered in this AWS partition", "The partition rejects the value, or the platform silently falls back to a different one."],
  UPGRADE_SKEW: ["Aurora engine upgrade skips a major version", "Engine majors move one step at a time through a blue/green switchover; a larger jump, or a downgrade, cannot be rolled back cleanly."],
  UNMANAGED_DRIFT: ["Change would revert a manual fix", "Someone changed the live value outside the declared state; applying the declared value silently undoes it."],
  DR_PAIR_COLLISION: ["Both halves of a DR pair change in the same wave", "If the wave goes wrong, there is no healthy cell left to fail over to."],
  BLAST_RADIUS: ["Wave changes too much traffic at once", "A bad change reaches more tenants than the policy allows before anyone can stop it."],
};

const finding = (code: string, cells: string[], evidence: Rec[]): Rec => {
  const sorted = [...cells].sort();
  const [title, impact] = TITLES[code];
  return { id: `${code}:${sorted.join(",")}`, code, severity: "high", cells: sorted, title, impact, evidence };
};

export const waveTraffic = (doc: Doc, wave: string[]): number => wave.reduce((a, c) => a + doc.cells[c].traffic, 0);

export function check(doc: Doc): Rec[] {
  const out: Rec[] = [];
  const waves = waveList(doc);
  for (const cid of changedCells(doc)) {
    const c = doc.cells[cid];
    const ch = doc.changes[cid] ?? {};
    const want = desiredState(c, ch);
    const used = vcpus(want);
    if (used > c.quota_vcpu) {
      const groups = Object.entries<Rec>(want.instances).map(([n, g]) => `${n}: ${g.count} x ${g.class} (${VCPU[g.class]} vCPU)`).join(", ");
      out.push(finding("QUOTA_EXCEEDED", [cid], [{ ref: `${cid}.instances`, text: `${used} vCPU requested (${groups}); quota is ${c.quota_vcpu}, over by ${used - c.quota_vcpu}` }]));
    }
    const part = partition(c.region);
    const bad: Rec[] = [];
    for (const [key, table] of Object.entries(PARTITION_VALUES)) {
      const v = want[key];
      if (v !== undefined && v !== null && !table[part].includes(v)) {
        bad.push({ ref: `${cid}.${key}`, text: `${key} ${JSON.stringify(v)} is not offered in partition ${part} (${c.region}); allowed: ${[...table[part]].sort().join(", ")}` });
      }
    }
    if (bad.length) out.push(finding("PARTITION_MISMATCH", [cid], bad));
    const step = major(want.engine_major) - major(c.live.engine_major);
    if (step > doc.policy.max_major_step || step < 0) {
      out.push(finding("UPGRADE_SKEW", [cid], [{ ref: `${cid}.engine_major`, text: `live PostgreSQL ${c.live.engine_major} to desired ${want.engine_major} is ${step} major version(s); policy allows ${doc.policy.max_major_step} and no downgrade` }]));
    }
    const touched = Object.fromEntries(ops(c, ch).map((o) => [o.path, o]));
    const drift = (c.manual_overrides as string[]).filter((p) => p in touched)
      .map((p) => ({ ref: `${cid}.${p}`, text: `${p} is ${JSON.stringify(touched[p].from)} live because of a manual edit; declared change sets it to ${JSON.stringify(touched[p].to)}` }));
    if (drift.length) out.push(finding("UNMANAGED_DRIFT", [cid], drift));
  }
  const where = new Map<string, number>();
  waves.forEach((w, i) => w.forEach((c) => where.set(c, i)));
  for (const cid of changedCells(doc)) {
    const p = doc.cells[cid].dr_pair as string | null;
    if (p && cid < p && where.get(p) === where.get(cid)) {
      const n = (where.get(cid) ?? 0) + 1;
      out.push(finding("DR_PAIR_COLLISION", [cid, p], [{ ref: `wave ${n}`, text: `${cid} and ${p} are each other's failover and both change in wave ${n}` }]));
    }
  }
  waves.forEach((w, i) => {
    const t = waveTraffic(doc, w);
    if (t > doc.policy.max_wave_traffic) {
      out.push(finding("BLAST_RADIUS", w, [{ ref: `wave ${i + 1}`, text: `wave ${i + 1} changes ${w.length} cell(s) carrying ${t}% of traffic; policy cap is ${doc.policy.max_wave_traffic}%` }]));
    }
  });
  return out;
}
