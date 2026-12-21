import { Args, Context, Mutation, Query, Resolver } from '@nestjs/graphql';
import { WAVE_NAMES, HEALTHY_PCT, Migration, PHASES, State } from './domain';
import { ChangeInput, advance, checkChange, fail, nextPhase, rollback, runRunbook } from './engine';
import { SessionStore, callerOf } from './session';

type Ctx = { req: any };

function viewMigration(m: Migration, state: State) {
  const tenants = state.tenants.map((t) => {
    const done = m.applied[t.id];
    return { tenantId: t.id, tenantName: t.name, wave: t.wave, done, state: done === 0 ? 'PENDING' : done >= 3 ? 'CONTRACTED' : PHASES[done - 1] + ' done' };
  });
  return {
    id: m.id, title: m.title, sql: m.sql, tenants, log: m.log,
    nextPhase: WAVE_NAMES.map((waveName, wave) => ({ wave, waveName, phase: nextPhase(m, wave, state) })),
    finished: Object.values(m.applied).every((n) => n >= 3),
  };
}

@Resolver()
export class GateResolver {
  constructor(private readonly store: SessionStore) {}

  private st(ctx: Ctx): State {
    return this.store.get(ctx.req);
  }
  private platformOnly(ctx: Ctx, what: string) {
    if (callerOf(ctx.req).lane !== 'PLATFORM') fail('FORBIDDEN_LANE', `${what} is a platform-lane action; this caller is in the tenant lane`);
  }

  @Query('caller') caller(@Context() ctx: Ctx) {
    const c = callerOf(ctx.req);
    const s = this.st(ctx);
    return { lane: c.lane, tenant: c.tenant, allowedTenants: c.lane === 'PLATFORM' ? s.tenants.map((t) => t.id) : c.tenant ? [c.tenant] : [] };
  }

  @Query('tenants') tenants(@Context() ctx: Ctx) {
    const c = callerOf(ctx.req);
    const s = this.st(ctx);
    const visible = c.lane === 'PLATFORM' ? s.tenants : s.tenants.filter((t) => t.id === c.tenant);
    return visible.map((t) => ({ ...t, waveName: WAVE_NAMES[t.wave], healthy: t.errorRatePct <= HEALTHY_PCT }));
  }

  @Query('migrations') migrations(@Context() ctx: Ctx) {
    const c = callerOf(ctx.req);
    const s = this.st(ctx);
    const view = s.migrations.map((m) => viewMigration(m, s));
    if (c.lane === 'PLATFORM') return view;
    return view.map((m) => ({ ...m, tenants: m.tenants.filter((t) => t.tenantId === c.tenant), log: [] }));
  }

  @Query('docs') docs(@Args('kind') kind: string | null, @Context() ctx: Ctx) {
    return this.st(ctx).docs
      .filter((d) => !kind || d.kind === kind)
      .map((d) => ({
        ...d,
        agentContext: JSON.stringify({ id: d.id, kind: d.kind, rules: d.rules }, null, 2),
        rules: d.rules.map((r) => ({ ...r, when: JSON.stringify(r.when) })),
      }));
  }

  @Query('modules') modules(@Context() ctx: Ctx) {
    return this.st(ctx).modules;
  }

  @Mutation('advanceWave') advanceWave(@Args('migrationId') id: string, @Args('wave') wave: number, @Context() ctx: Ctx) {
    this.platformOnly(ctx, 'advancing a rollout wave');
    const s = this.st(ctx);
    return viewMigration(advance(s, id, wave), s);
  }

  @Mutation('rollbackTenant') rollbackTenant(@Args('migrationId') id: string, @Args('tenantId') tenantId: string, @Context() ctx: Ctx) {
    this.platformOnly(ctx, 'rolling back a migration');
    const s = this.st(ctx);
    return viewMigration(rollback(s, id, tenantId), s);
  }

  @Mutation('runRunbook') runRunbook(@Args('runbookId') rb: string, @Args('tenantId') tenantId: string, @Context() ctx: Ctx) {
    this.platformOnly(ctx, 'running a runbook');
    const t = runRunbook(this.st(ctx), rb, tenantId);
    return { ...t, waveName: WAVE_NAMES[t.wave], healthy: t.errorRatePct <= HEALTHY_PCT };
  }

  @Mutation('checkChange') checkChange(@Args('input') input: ChangeInput, @Context() ctx: Ctx) {
    return checkChange(this.st(ctx), input);
  }

  @Mutation('resetSession') reset(@Context() ctx: Ctx) {
    this.store.reset(ctx.req);
    return true;
  }
}
