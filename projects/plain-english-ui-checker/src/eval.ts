import { PlanCache } from './cache';
import { Deps, execute, newRun } from './agent';
import { GOALS, NEGATIVE } from './goals';
import { VARIANTS, Variant } from './types';

export interface ArmResult {
  arm: 'cold' | 'cache-no-heal' | 'cache-heal';
  variant: Variant;
  goal: string;
  passed: boolean;
  perceptions: number;
  decisions: number;
  repairs: string[];
}

export interface EvalReport {
  generatedAt: string;
  rows: ArmResult[];
  controls: { variant: Variant; failedAsExpected: boolean }[];
  summary: Record<string, { pass: number; total: number; perceptions: number; decisions: number }>;
  gate: { ok: boolean; reasons: string[] };
}

async function one(port: number, cache: PlanCache, goal: string, variant: Variant, useCache: boolean, heal: boolean) {
  const run = newRun(`eval-${Math.random().toString(36).slice(2, 8)}`, { goal, variant, useCache, heal, planner: 'rules', delayMs: 0, shots: false });
  await execute(run, { port, cache });
  return run;
}

export async function runEval(port: number, onProgress?: (done: number, total: number) => void): Promise<EvalReport> {
  const rows: ArmResult[] = [];
  const total = GOALS.length * VARIANTS.length * 3 + VARIANTS.length;
  let done = 0;
  const tick = () => onProgress?.(++done, total);
  for (const g of GOALS) {
    for (const v of VARIANTS) {
      const cold = await one(port, new PlanCache(null), g.text, v, false, false);
      rows.push({ arm: 'cold', variant: v, goal: g.id, passed: cold.status === 'passed', perceptions: cold.metrics.perceptions, decisions: cold.metrics.decisions, repairs: [] });
      tick();
      for (const heal of [false, true]) {
        const cache = new PlanCache(null);
        const prime = await one(port, cache, g.text, 'original', true, false);
        if (prime.status !== 'passed') throw new Error(`prime failed for ${g.id}: ${[prime.note, ...prime.steps.map((s) => s.note)].join('; ')}`);
        const r = await one(port, cache, g.text, v, true, heal);
        rows.push({ arm: heal ? 'cache-heal' : 'cache-no-heal', variant: v, goal: g.id, passed: r.status === 'passed', perceptions: r.metrics.perceptions, decisions: r.metrics.decisions, repairs: r.repairs.map((x) => x.tier) });
        tick();
      }
    }
  }
  const controls: EvalReport['controls'] = [];
  for (const v of VARIANTS) {
    const r = await one(port, new PlanCache(null), NEGATIVE.text, v, false, false);
    controls.push({ variant: v, failedAsExpected: r.status === 'failed' });
    tick();
  }
  const summary: EvalReport['summary'] = {};
  for (const arm of ['cold', 'cache-no-heal', 'cache-heal'] as const) {
    for (const v of [...VARIANTS, 'all' as const]) {
      const sel = rows.filter((r) => r.arm === arm && (v === 'all' || r.variant === v));
      summary[`${arm}/${v}`] = { pass: sel.filter((r) => r.passed).length, total: sel.length, perceptions: sel.reduce((s, r) => s + r.perceptions, 0), decisions: sel.reduce((s, r) => s + r.decisions, 0) };
    }
  }
  const reasons: string[] = [];
  const S = summary;
  if (S['cold/all'].pass !== S['cold/all'].total) reasons.push('cold planning failed on some page version');
  if (S['cache-heal/all'].pass !== S['cache-heal/all'].total) reasons.push('healing did not recover every changed page');
  if (S['cache-no-heal/original'].pass !== S['cache-no-heal/original'].total) reasons.push('cached replay failed on the unchanged page');
  if (S['cache-no-heal/all'].pass >= S['cache-heal/all'].pass) reasons.push('healing shows no gain over plain replay');
  if (S['cache-no-heal/original'].perceptions !== 0 || S['cache-no-heal/original'].decisions !== 0) reasons.push('cached replay on the unchanged page is not free of perception/decision work');
  if (controls.some((c) => !c.failedAsExpected)) reasons.push('wrong-expectation control passed (checker accepts anything)');
  return { generatedAt: new Date().toISOString(), rows, controls, summary, gate: { ok: reasons.length === 0, reasons } };
}

export function toMarkdown(rep: EvalReport): string {
  const pct = (s: { pass: number; total: number }) => `${s.pass}/${s.total}`;
  const lines = ['# Eval report', '', 'Offline rules planner, 3 goals x 4 page versions. Cache is recorded on the original page, then replayed.', '', '| Page version | Cold plan | Cache, no healing | Cache + healing |', '|---|---|---|---|'];
  for (const v of [...VARIANTS, 'all']) lines.push(`| ${v} | ${pct(rep.summary[`cold/${v}`])} | ${pct(rep.summary[`cache-no-heal/${v}`])} | ${pct(rep.summary[`cache-heal/${v}`])} |`);
  lines.push('', '| Arm | Perceptions (page reads) | Decisions (model-shaped calls) |', '|---|---|---|');
  for (const a of ['cold', 'cache-no-heal', 'cache-heal']) lines.push(`| ${a} | ${rep.summary[`${a}/all`].perceptions} | ${rep.summary[`${a}/all`].decisions} |`);
  const tiers: Record<string, number> = {};
  for (const r of rep.rows) for (const t of r.repairs) if (r.arm === 'cache-heal') tiers[t] = (tiers[t] ?? 0) + 1;
  lines.push('', `Repairs by tier (cache + healing): ${Object.entries(tiers).map(([k, v]) => `${k} ${v}`).join(', ') || 'none'}`);
  lines.push(`Wrong-expectation controls that failed as they should: ${rep.controls.filter((c) => c.failedAsExpected).length}/${rep.controls.length}`);
  lines.push('', `Regression gate: ${rep.gate.ok ? 'PASS' : 'FAIL: ' + rep.gate.reasons.join('; ')}`);
  return lines.join('\n') + '\n';
}
