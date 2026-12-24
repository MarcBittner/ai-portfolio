import { type DocumentNode, type GraphQLSchema, buildSchema, graphql, parse, validateSchema } from 'graphql';
import * as React from 'react';
import * as jsxRuntime from 'react/jsx-runtime';
import { renderToStaticMarkup } from 'react-dom/server';
import { transform } from 'sucrase';
import { NextCache } from './next-cache';
import type { Php } from './php';
import { ON_REQUEST, type Shop, money, storeInstant } from './rules';
import { type Files, PAGE, RESOLVER, ROUTE, SCHEMA, TESTS } from './sample';

export class LoadError extends Error {
  constructor(readonly file: string, message: string) { super(message); }
}
type Module = Record<string, unknown>;
type Page = (props: { params: Promise<{ sku: string }>; searchParams: Promise<{ qty?: string }> }) => Promise<React.ReactNode>;
type Handler = (request: Request) => Promise<Response>;
export interface Seen { text: string; error?: string; html?: string }
export interface AgentTest { name: string; ok: boolean; message: string }
const say = (e: unknown) => (e instanceof Error ? e.message : String(e));
const LOST: Seen = { text: ON_REQUEST };

const compiled = new Map<string, string>();
function compile(file: string, source: string): string {
  const known = compiled.get(source);
  if (known !== undefined) return known;
  const { code } = transform(source, { transforms: ['typescript', 'jsx', 'imports'], jsxRuntime: 'automatic', production: true, filePath: file });
  if (compiled.size > 50) compiled.clear();
  compiled.set(source, code);
  return code;
}

function evaluate(file: string, source: string, modules: Record<string, Module>): Module {
  try {
    const code = compile(file, source);
    const exports: Module = {};
    const require = (name: string) => {
      const found = modules[name];
      if (!found) throw new Error(`Cannot import '${name}'. This bench provides: ${Object.keys(modules).filter((m) => !m.startsWith('react/')).join(', ')}.`);
      return found;
    };
    new Function('require', 'exports', 'process', code)(require, exports, { env: { NODE_ENV: 'production' } });
    return exports;
  } catch (e) {
    throw new LoadError(file, say(e).replace(`Error transforming ${file}: `, ''));
  }
}

/** One server: the change's files, one page cache and one clock, on top of a shared PHP process. */
export class Stack {
  at = 0;
  down = false;
  phpCalls = 0;
  viewer: { accountId: string; name: string } | null = null;
  readonly cache = new NextCache(() => this.at);
  private readonly page: Page;
  private readonly route: Handler;
  private readonly schema: GraphQLSchema;

  constructor(files: Files, private readonly shop: Shop, private readonly php: Php) {
    try {
      this.schema = buildSchema(files[SCHEMA] ?? '');
      const problem = validateSchema(this.schema)[0];
      if (problem) throw problem;
      if (!this.schema.getQueryType()?.getFields().contractPrice) throw new Error('The schema has no Query.contractPrice.');
    } catch (e) { throw new LoadError(SCHEMA, say(e)); }
    const { cache } = this;
    const modules: Record<string, Module> = {
      react: React as unknown as Module,
      'react/jsx-runtime': jsxRuntime as unknown as Module,
      'next/cache': { unstable_cache: cache.unstable_cache, revalidateTag: cache.revalidateTag },
      '@/lib/gql': { gql: this.gql },
      '@/lib/session': { getViewer: async () => {
        if (cache.inside) throw new Error('getViewer() reads cookies, and Next.js does not allow that inside unstable_cache().');
        return this.viewer;
      } },
      '@/lib/clock': { now: () => new Date(this.at) },
    };
    const page = evaluate(PAGE, files[PAGE] ?? '', modules).default;
    if (typeof page !== 'function') throw new LoadError(PAGE, 'The file has no default export to render.');
    this.page = page as Page;
    const post = evaluate(ROUTE, files[ROUTE] ?? '', modules).POST;
    if (typeof post !== 'function') throw new LoadError(ROUTE, 'The file does not export POST.');
    this.route = post as Handler;
  }

  private gql = async (query: string, variables: Record<string, unknown> = {}, context: { accountId?: string | null } = {}) => {
    let document: DocumentNode;
    try { document = parse(query); } catch (e) { throw new Error(`GraphQL: ${say(e)}`); }
    const result = await graphql({
      schema: this.schema, source: document.loc!.source, variableValues: variables,
      rootValue: {
        product: ({ sku }: { sku: string }) => this.shop.products.find((p) => p.sku === sku) ?? null,
        contractPrice: async (args: { sku: string; quantity: number }) => {
          this.phpCalls += 1;
          const reply = await this.php.price({ args, context: { accountId: context.accountId ?? null, now: this.nowIso() } }, this.down);
          if (!reply.ok) throw new Error(reply.error);
          return reply.value;
        },
      },
    });
    if (result.errors?.length) throw new Error(result.errors[0]!.message);
    return JSON.parse(JSON.stringify(result.data)) as Record<string, any>;
  };

  // Seconds only, the form a PHP client reads from an HTTP clock.
  private nowIso = () => new Date(this.at).toISOString().replace('.000Z', 'Z');

  private static value(v: unknown): Seen {
    if (v === null || v === undefined) return LOST;
    return { text: typeof v === 'number' ? money(v) : JSON.stringify(v) };
  }

  async askPhp(who: string | null, sku: string, quantity: number): Promise<Seen> {
    const reply = await this.php.price({ args: { sku, quantity }, context: { accountId: who, now: this.nowIso() } }, this.down);
    if (!reply.ok) return { ...LOST, error: reply.error };
    return Stack.value((reply.value as { unitPriceCents?: unknown } | null)?.unitPriceCents);
  }

  async askGraphql(who: string | null, sku: string, quantity: number): Promise<Seen> {
    try {
      const data = await this.gql('query($sku: ID!, $quantity: Int!) { contractPrice(sku: $sku, quantity: $quantity) { unitPriceCents } }', { sku, quantity }, { accountId: who });
      return Stack.value(data.contractPrice?.unitPriceCents);
    } catch (e) { return { ...LOST, error: say(e) }; }
  }

  async open(who: string | null, sku: string, quantity: number): Promise<Seen> {
    const name = this.shop.contracts.find((c) => c.accountId === who)?.account ?? who ?? '';
    this.viewer = who ? { accountId: who, name } : null;
    this.cache.viewer = who;
    try {
      const element = await this.page({ params: Promise.resolve({ sku }), searchParams: Promise.resolve({ qty: String(quantity) }) });
      const html = renderToStaticMarkup(element);
      await this.cache.settle();
      const shown = /data-price(?:="[^"]*")?[^>]*>([^<]*)</.exec(html)?.[1];
      return shown === undefined ? { text: 'No price on the page', html, error: 'The page has no element with data-price.' } : { text: shown.trim(), html };
    } catch (e) { return { text: 'Page error', error: say(e) }; }
  }

  async announceChange(sku: string): Promise<string | null> {
    try {
      const reply = await this.route(new Request('http://shop.test/api/price-changed', { method: 'POST', body: JSON.stringify({ sku }) }));
      return reply.ok ? null : `The route answered ${reply.status}.`;
    } catch (e) { return say(e); }
  }
}

/** Runs the tests that came with the change, each on a new server, as the agent ran them. */
export async function runAgentTests(files: Files, shop: Shop, php: Php): Promise<AgentTest[]> {
  const tests: { name: string; body: () => unknown }[] = [];
  const expect = (actual: unknown) => ({
    toBe(wanted: unknown) { if (!Object.is(actual, wanted)) throw new Error(`expected ${JSON.stringify(wanted)}, got ${JSON.stringify(actual)}`); },
    toContain(wanted: string) { if (!String(actual).includes(wanted)) throw new Error(`expected ${JSON.stringify(actual)} to contain ${JSON.stringify(wanted)}`); },
  });
  const test = (name: string, body: () => unknown) => { tests.push({ name, body }); };
  interface Visit { account?: string; sku: string; qty?: number; at: string; pricingDown?: boolean }
  let stack: Stack;
  const visit = async ({ account, sku, qty = 1, at, pricingDown = false }: Visit) => {
    const m = /^(\d{4}-\d{2}-\d{2}) (\d{2}):(\d{2})$/.exec(at);
    if (!m) throw new Error(`"${at}" is not a store time such as 2026-04-10 10:00`);
    const who = account ? shop.contracts.find((c) => c.account === account)?.accountId : null;
    if (who === undefined) throw new Error(`No account named ${account}`);
    stack.at = storeInstant(m[1]!, Number(m[2]), Number(m[3]));
    stack.down = pricingDown;
    return (await stack.open(who, sku, qty)).text;
  };
  await php.seed(shop);
  evaluate(TESTS, files[TESTS] ?? '', { vitest: { test, it: test, expect }, '@/test/shop': { visit } });
  const results: AgentTest[] = [];
  for (const { name, body } of tests) {
    stack = new Stack(files, shop, php);
    try { await body(); results.push({ name, ok: true, message: '' }); } catch (e) { results.push({ name, ok: false, message: say(e) }); }
  }
  return results;
}

export async function loadPhp(files: Files, php: Php): Promise<void> {
  const problem = await php.load(files[RESOLVER] ?? '');
  if (problem) throw new LoadError(RESOLVER, problem);
}
