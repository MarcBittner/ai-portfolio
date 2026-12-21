import { GraphQLError } from 'graphql';
import { HEALTHY_PCT, Lane, Migration, PHASES, Phase, Rule, State, WAVE_NAMES } from './domain';

export function fail(code: string, message: string): never {
  throw new GraphQLError(message, { extensions: { code } });
}

export interface ChangeInput {
  title: string;
  moduleId: string;
  lane: Lane;
  touchesPermissions: boolean;
  migrationKind?: string | null;
  rfcId?: string | null;
  runbookId?: string | null;
  skillUpdated: boolean;
}
export interface Finding {
  ruleId: string;
  severity: string;
  message: string;
  docId: string;
}

function present(v: unknown): boolean {
  return v === true || (typeof v === 'string' && v.trim() !== '');
}

export function checkChange(state: State, input: ChangeInput) {
  const mod = state.modules.find((m) => m.id === input.moduleId);
  if (!mod) fail('NOT_FOUND', `unknown module ${input.moduleId}`);
  const facts: Record<string, unknown> = { ...input, moduleOwner: mod.ownerLane };
  const known = (kind: string, id?: string | null) => !id || state.docs.some((d) => d.id === id && d.kind === kind);
  const findings: Finding[] = [];
  if (!known('RFC', input.rfcId)) findings.push({ ruleId: 'UNKNOWN_RFC', severity: 'BLOCK', message: `${input.rfcId} is not a registered RFC.`, docId: 'RFC-012' });
  if (!known('RUNBOOK', input.runbookId)) findings.push({ ruleId: 'UNKNOWN_RUNBOOK', severity: 'BLOCK', message: `${input.runbookId} is not a registered runbook.`, docId: 'RB-07' });
  for (const doc of state.docs) {
    for (const rule of doc.rules) {
      if (!matches(rule, facts)) continue;
      if (rule.require.every((k) => present(facts[k]))) continue;
      findings.push({ ruleId: rule.id, severity: rule.severity, message: rule.message, docId: doc.id });
    }
  }
  const blocked = findings.some((f) => f.severity === 'BLOCK');
  return { verdict: blocked ? 'BLOCKED' : findings.length ? 'WARN' : 'CLEAR', findings, moduleOwner: mod.ownerLane, skillId: mod.skillId };
}

function matches(rule: Rule, facts: Record<string, unknown>): boolean {
  return Object.entries(rule.when).every(([k, v]) => facts[k] === v);
}

export function phaseOf(m: Migration): number {
  return Math.min(...Object.values(m.applied));
}

export function nextPhase(m: Migration, wave: number, state: State): Phase | null {
  const ids = state.tenants.filter((t) => t.wave === wave).map((t) => t.id);
  const done = Math.min(...ids.map((id) => m.applied[id]));
  return done >= PHASES.length ? null : PHASES[done];
}

export function advance(state: State, migrationId: string, wave: number) {
  const m = state.migrations.find((x) => x.id === migrationId);
  if (!m) fail('NOT_FOUND', `unknown migration ${migrationId}`);
  if (wave < 0 || wave >= WAVE_NAMES.length) fail('BAD_WAVE', 'wave must be 0, 1 or 2');
  const phase = nextPhase(m, wave, state);
  if (!phase) fail('ALREADY_DONE', `${WAVE_NAMES[wave]} wave already finished every phase of ${m.id}`);
  const idx = PHASES.indexOf(phase);
  const inWave = state.tenants.filter((t) => t.wave === wave);
  for (const t of inWave) {
    if (m.applied[t.id] !== idx) fail('WAVE_UNEVEN', `${t.name} is not at the same phase as the rest of the ${WAVE_NAMES[wave]} wave`);
  }
  if (wave > 0) {
    const prev = state.tenants.filter((t) => t.wave === wave - 1);
    const behind = prev.find((t) => m.applied[t.id] <= idx);
    if (behind) fail('WAVE_ORDER', `${WAVE_NAMES[wave - 1]} wave has not completed ${phase} yet (${behind.name})`);
    const sick = prev.find((t) => t.errorRatePct > HEALTHY_PCT);
    if (sick) fail('WAVE_UNHEALTHY', `${sick.name} error rate ${sick.errorRatePct}% is over ${HEALTHY_PCT}%: run RB-08 before the next wave`);
  }
  if (phase === 'CONTRACT') {
    const lagging = state.tenants.find((t) => m.applied[t.id] < 2);
    if (lagging) fail('CONTRACT_BEFORE_BACKFILL', `${lagging.name} has not finished BACKFILL; contract would break its readers`);
  }
  for (const t of inWave) m.applied[t.id] = idx + 1;
  m.log.push(`${phase} applied to ${WAVE_NAMES[wave]} wave (${inWave.map((t) => t.id).join(', ')})`);
  return m;
}

export function rollback(state: State, migrationId: string, tenantId: string) {
  const m = state.migrations.find((x) => x.id === migrationId);
  if (!m) fail('NOT_FOUND', `unknown migration ${migrationId}`);
  const t = state.tenants.find((x) => x.id === tenantId);
  if (!t) fail('NOT_FOUND', `unknown tenant ${tenantId}`);
  const at = m.applied[t.id];
  if (at === 0) fail('NOTHING_TO_ROLL_BACK', `${t.name} has no applied phase of ${m.id}`);
  if (at >= 3) fail('IRREVERSIBLE', `${t.name} already ran CONTRACT on ${m.id}; it cannot be rolled back (RB-07)`);
  m.applied[t.id] = at - 1;
  m.log.push(`${PHASES[at - 1]} rolled back for ${t.id}`);
  return m;
}

export function runRunbook(state: State, runbookId: string, tenantId: string) {
  const doc = state.docs.find((d) => d.id === runbookId && d.kind === 'RUNBOOK');
  if (!doc) fail('NOT_FOUND', `unknown runbook ${runbookId}`);
  const t = state.tenants.find((x) => x.id === tenantId);
  if (!t) fail('NOT_FOUND', `unknown tenant ${tenantId}`);
  if (runbookId !== 'RB-08') fail('NOT_RUNNABLE', `${runbookId} is a policy runbook; only RB-08 can be run from here`);
  t.errorRatePct = Math.min(t.errorRatePct, 0.4);
  return t;
}
