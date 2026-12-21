import request from 'supertest';
import { createApp } from '../src/main';
import { seed } from '../src/domain';
import { checkChange } from '../src/engine';

let app: Awaited<ReturnType<typeof createApp>>;
beforeAll(async () => {
  app = await createApp();
  await app.init();
});
afterAll(() => app.close());

let n = 0;
async function gql(query: string, variables: object = {}, headers: Record<string, string> = {}, sid = `t${++n}`) {
  const r = await request(app.getHttpServer()).post('/graphql').set({ 'x-session': sid, ...headers }).send({ query, variables });
  return r.body;
}
const ADV = 'mutation($m:ID!,$w:Int!){advanceWave(migrationId:$m,wave:$w){id tenants{tenantId state}}}';

test('health', async () => {
  await request(app.getHttpServer()).get('/health').expect(200);
});

test('a later wave cannot start before the earlier wave finished the phase', async () => {
  const r = await gql(ADV, { m: 'M-014', w: 1 });
  expect(r.errors[0].extensions.code).toBe('WAVE_ORDER');
});

test('an unhealthy tenant holds the next wave until RB-08 runs', async () => {
  const sid = 'flow';
  expect((await gql(ADV, { m: 'M-014', w: 0 }, {}, sid)).errors).toBeUndefined();
  expect((await gql(ADV, { m: 'M-014', w: 1 }, {}, sid)).errors).toBeUndefined();
  const held = await gql(ADV, { m: 'M-014', w: 2 }, {}, sid);
  expect(held.errors[0].extensions.code).toBe('WAVE_UNHEALTHY');
  await gql('mutation{runRunbook(runbookId:"RB-08",tenantId:"pinecrest"){healthy}}', {}, {}, sid);
  expect((await gql(ADV, { m: 'M-014', w: 2 }, {}, sid)).errors).toBeUndefined();
});

test('the canary cannot contract while other tenants have not backfilled', async () => {
  const sid = 'contract';
  await gql(ADV, { m: 'M-014', w: 0 }, {}, sid);
  await gql(ADV, { m: 'M-014', w: 0 }, {}, sid);
  const r = await gql(ADV, { m: 'M-014', w: 0 }, {}, sid);
  expect(r.errors[0].extensions.code).toBe('CONTRACT_BEFORE_BACKFILL');
});

test('rolling back a contracted tenant is refused', async () => {
  const r = await gql('mutation{rollbackTenant(migrationId:"M-015",tenantId:"harbor"){id}}');
  expect(r.errors[0].extensions.code).toBe('IRREVERSIBLE');
});

test('tenant lane cannot advance and sees only its own tenant', async () => {
  const h = { 'x-lane': 'TENANT', 'x-tenant': 'lakeside' };
  const a = await gql(ADV, { m: 'M-014', w: 0 }, h);
  expect(a.errors[0].extensions.code).toBe('FORBIDDEN_LANE');
  const t = await gql('{tenants{id}}', {}, h);
  expect(t.data.tenants.map((x: any) => x.id)).toEqual(['lakeside']);
  const mg = await gql('{migrations{tenants{tenantId} log}}', {}, h);
  expect(mg.data.migrations[0].tenants).toEqual([{ tenantId: 'lakeside' }]);
});

test('sessions are isolated', async () => {
  await gql(ADV, { m: 'M-014', w: 0 }, {}, 'a1');
  const other = await gql('{migrations{id tenants{tenantId done}}}', {}, {}, 'b1');
  expect(other.data.migrations[0].tenants.every((t: any) => t.done === 0)).toBe(true);
});

const base = { title: 'x', moduleId: 'tenant-context', lane: 'PLATFORM' as const, touchesPermissions: false, skillUpdated: true };

test('rules come from the docs: tenant lane on a platform module needs an RFC', () => {
  const s = seed();
  const v = checkChange(s, { ...base, lane: 'TENANT' });
  expect(v.verdict).toBe('BLOCKED');
  expect(v.findings.map((f) => f.ruleId)).toContain('TENANT_LANE_PLATFORM_MODULE');
  expect(checkChange(s, { ...base, lane: 'TENANT', rfcId: 'RFC-012' }).verdict).toBe('CLEAR');
});

test('permission changes, contract migrations and stale skills are caught', () => {
  const s = seed();
  expect(checkChange(s, { ...base, touchesPermissions: true }).findings.map((f) => f.ruleId)).toEqual(['PERMISSIONS_NEED_RFC']);
  expect(checkChange(s, { ...base, migrationKind: 'CONTRACT' }).findings.map((f) => f.ruleId)).toEqual(['CONTRACT_NEEDS_RUNBOOK']);
  const stale = checkChange(s, { ...base, skillUpdated: false });
  expect(stale.verdict).toBe('WARN');
  expect(checkChange(s, { ...base, rfcId: 'RB-07' }).findings[0].ruleId).toBe('UNKNOWN_RFC');
});
