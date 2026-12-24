import { beforeAll, describe, expect, it } from 'vitest';
import type { Answers } from '../bench/judge';
import { type Files, PAGE, RESOLVER, ROUTE, SCHEMA, TESTS, firstRound } from '../bench/sample';
import { parseContracts, parseProducts } from '../bench/tables';
import { START, causes, check, settle, swap } from './setup';

describe('mistakes the sample does not make', () => {
  const settled: Answers = { ...START, higherContract: 'contract' };
  let good: Files;
  beforeAll(async () => { good = (await settle(settled)).files; });

  it('blames the schema when the PHP is right and GraphQL loses the value', async () => {
    const j = await check(swap(good, SCHEMA, 'unitPriceCents: Int!', 'unitPriceCents: Boolean!'), settled);
    expect(j.findings.length).toBeGreaterThan(0);
    expect(new Set(j.findings.map((f) => f.layer))).toEqual(new Set(['graphql']));
  });
  it('blames the page when it formats the money wrongly', async () => {
    const j = await check(swap(good, PAGE, 'cents / 100', 'cents / 1000'), settled);
    expect(new Set(j.findings.map((f) => f.layer))).toEqual(new Set(['page']));
  });
  it('sees a quantity break that is off by one', async () => {
    const j = await check(swap(good, RESOLVER, 'min_quantity <= :quantity', 'min_quantity < :quantity'), settled);
    expect(j.status).toBe('send-back');
    expect(j.findings[0]!.layer).toBe('php');
  });
  it('refuses the shortcut of taking the cache out', async () => {
    const page = good[PAGE]!.replace(/unstable_cache\(/, '((fn: () => Promise<any>, _k: unknown, _o: unknown) => fn)(');
    const j = await check({ ...good, [PAGE]: page }, settled);
    expect(causes(j)).toEqual(['not-cached']);
  });
  it('blames the route when it announces a tag nobody carries', async () => {
    const j = await check(swap(good, ROUTE, '`price:${sku}`', '`prices:${sku}`'), settled);
    expect(causes(j)).toEqual(['after-change']);
    expect(j.findings[0]!.why).toMatch(/prices:/);
  });
  it('says which file does not load, and recovers with the next run', async () => {
    const php1 = await check(swap(good, RESOLVER, 'final class', 'final clas'), settled);
    expect(php1).toMatchObject({ status: 'broken', broken: { file: RESOLVER } });
    const tsx = await check({ ...good, [PAGE]: 'export default async function Page( {' }, settled);
    expect(tsx).toMatchObject({ status: 'broken', broken: { file: PAGE } });
    const imports = await check({ ...good, [PAGE]: `import x from 'lodash';\nx();\n${good[PAGE]}` }, settled);
    expect(imports.broken?.message).toMatch(/lodash/);
    const gql = await check({ ...good, [SCHEMA]: 'type Query {' }, settled);
    expect(gql).toMatchObject({ status: 'broken', broken: { file: SCHEMA } });
    expect((await check(good, settled)).status).toBe('ready');
  });
  it('recovers when the PHP stops the whole process', async () => {
    const j = await check(swap(good, RESOLVER, 'public function __invoke(array $args, array $context): array\n    {', 'public function __invoke(array $args, array $context): array\n    {\n        exit(1);'), settled);
    expect(j.status).toBe('send-back');
    expect((await check(good, settled)).status).toBe('ready');
  });
  it('sends the change back when its own tests fail', async () => {
    const j = await check(swap(good, TESTS, "toBe('$9.80')", "toBe('$9.81')"), settled);
    expect(j.status).toBe('send-back');
    expect(causes(j)).toEqual(['own-tests']);
  });
});

describe('the reader’s own table', () => {
  const own = parseProducts('sku,name,pack,list_price,sale_price\nBLT-1,Bolt,Bag of 50,20.00,');
  it('builds its checks from that table', async () => {
    const on = { products: own, contracts: parseContracts('account,sku,min_qty,unit_price,valid_from,valid_to\nOak Farm,BLT-1,1,12.00,2027-02-01,2027-02-28', own) };
    const j = await check(firstRound, START, on);
    expect(causes(j)).toContain('other-buyer');
    expect(j.findings[0]!.example.steps[1]).toMatchObject({ who: null, expected: '$20.00', served: '$12.00' });
    const { last } = await settle(START, on);
    expect(last.status).toBe('ready');
    expect(last.idle).toEqual(['higherContract']);
  });
});
