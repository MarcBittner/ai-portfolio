import { type Case, buildCases } from './cases';
import type { Hit } from './next-cache';
import type { Php } from './php';
import type { Shop } from './rules';
import { type Files, sampleContracts, sampleProducts } from './sample';
import { type AgentTest, LoadError, type Seen, Stack, loadPhp, runAgentTests } from './stack';
import { parseContracts, parseProducts } from './tables';

/** What one page view gave at each seam of the stack, asked at the same moment on the same data. */
export interface ViewSeen { php: Seen; graphql: Seen; cold: Seen; served: Seen; hits: Hit[]; phpCalls: number }
export interface CaseSeen { case: Case; views: (ViewSeen | null)[]; announced: string[]; routeError: string | null }
export interface BenchSeen { broken: { file: string; message: string } | null; agentTests: AgentTest[]; cases: CaseSeen[]; ms: number }

const agentShop = () => {
  const products = parseProducts(sampleProducts);
  return { products, contracts: parseContracts(sampleContracts, products) };
};

export async function runBench(files: Files, shop: Shop, php: Php, progress: (done: number, total: number) => void = () => undefined): Promise<BenchSeen> {
  const started = Date.now();
  try {
    await loadPhp(files, php);
    const agentTests = await runAgentTests(files, agentShop(), php);
    const cases = buildCases(shop);
    const seen: CaseSeen[] = [];
    for (const [i, c] of cases.entries()) {
      seen.push(await play(files, shop, php, c));
      progress(i + 1, cases.length);
    }
    return { broken: null, agentTests, cases: seen, ms: Date.now() - started };
  } catch (e) {
    if (!(e instanceof LoadError)) throw e;
    return { broken: { file: e.file, message: e.message }, agentTests: [], cases: [], ms: Date.now() - started };
  }
}

async function play(files: Files, shop: Shop, php: Php, c: Case): Promise<CaseSeen> {
  await php.seed(shop);
  const server = new Stack(files, shop, php);
  const out: CaseSeen = { case: c, views: [], announced: [], routeError: null };
  for (const [i, step] of c.steps.entries()) {
    server.at = step.at;
    server.cache.step = i;
    if (step.kind !== 'view') {
      if (step.kind === 'change') {
        await php.setPrice(step.line, step.cents);
        out.routeError = await server.announceChange(step.sku);
        out.announced = [...server.cache.trace.announced];
      } else server.down = step.kind === 'down';
      out.views.push(null);
      continue;
    }
    const { who, sku, quantity } = step;
    server.cache.trace.hits = [];
    server.phpCalls = 0;
    const served = await server.open(who, sku, quantity);
    const { phpCalls } = server;
    const { hits } = server.cache.trace;
    const fresh = new Stack(files, shop, php);
    fresh.at = step.at;
    fresh.down = server.down;
    out.views.push({
      served, hits, phpCalls,
      php: await fresh.askPhp(who, sku, quantity),
      graphql: await fresh.askGraphql(who, sku, quantity),
      cold: await fresh.open(who, sku, quantity),
    });
  }
  return out;
}
