import { type Step, withPrice } from './cases';
import type { BenchSeen, CaseSeen, ViewSeen } from './run';
import { ON_REQUEST, type RuleName, type Rules, type Shop, basePrice, dayOf, money, priceFor, storeClock } from './rules';
import { PAGE, RESOLVER, ROUTE, SCHEMA, TESTS } from './sample';
import type { AgentTest } from './stack';

export type Answers = { [R in RuleName]: Rules[R] | 'open' };
export type Status = 'broken' | 'send-back' | 'ask-client' | 'ready';
export type Layer = 'php' | 'graphql' | 'page' | 'cache' | 'tests';
export type Cause = 'other-buyer' | 'after-change' | 'after-outage' | 'past-midnight' | 'stale' | 'route-error' | 'rule' | 'unknown' | 'not-cached' | 'own-tests';

export interface StepView {
  kind: Step['kind']; at: string; who: string | null; buyer: string; sku: string; quantity: number;
  expected: string; served: string; php: string; graphql: string; cold: string; error?: string; html?: string; note: string; ok: boolean;
}
export interface Example { caseId: string; title: string; steps: StepView[]; failedStep: number }
export interface Finding { id: string; cause: Cause; layer: Layer; file: string; title: string; why: string; look: string; checks: string[]; example: Example }
export interface Question {
  rule: RuleName; checks: number; taken: string;
  example: { who: string; buyer: string; sku: string; product: string; quantity: number; at: string; prices: Record<string, string> };
}
export interface CheckRow { id: string; kind: string; title: string; ok: boolean; shown: string; agreed: string }
export interface Judgement {
  status: Status; broken: BenchSeen['broken']; findings: Finding[]; questions: Question[]; idle: RuleName[]; checks: CheckRow[];
  passed: number; total: number; rules: Rules; agentTests: { passed: number; total: number; results: AgentTest[] };
}

export const OPTIONS: { [R in RuleName]: Rules[R][] } = { lastDay: ['yes', 'no'], calendar: ['store', 'utc'], higherContract: ['contract', 'lower'] };
const NAMES = Object.keys(OPTIONS) as RuleName[];

const worlds = (answers: Answers): Rules[] => NAMES.reduce<Rules[]>(
  (all, name) => all.flatMap((r) => (answers[name] === 'open' ? OPTIONS[name] : [answers[name]]).map((v) => ({ ...r, [name]: v }) as Rules)),
  [{} as Rules],
);

type View = Extract<Step, { kind: 'view' }>;

/** Walks a case and gives the shop as it stands at each step, with the price that should be on the page. */
function agreed(c: CaseSeen, shop: Shop, price: (now: Shop, view: View) => number): (string | null)[] {
  let now = shop;
  let down = false;
  return c.case.steps.map((step) => {
    if (step.kind === 'view') return down ? ON_REQUEST : money(price(now, step));
    if (step.kind === 'change') now = withPrice(now, step.line, step.cents);
    else down = step.kind === 'down';
    return null;
  });
}
const byRules = (rules: Rules) => (now: Shop, v: View) => priceFor(now, v.who, v.sku, v.quantity, v.at, rules);

interface Failure { c: CaseSeen; index: number; step: View; seen: ViewSeen; expected: string; layer: Layer; cause: Cause }

function failures(cases: CaseSeen[], shop: Shop, rules: Rules): Failure[] {
  const out: Failure[] = [];
  for (const c of cases) {
    const expected = agreed(c, shop, byRules(rules));
    for (const [index, step] of c.case.steps.entries()) {
      const seen = c.views[index];
      if (step.kind !== 'view' || !seen) continue;
      const want = expected[index]!;
      if (seen.served.text === want) {
        if (step.mustBeCached && seen.phpCalls > 0) {
          out.push({ c, index, step, seen, expected: want, layer: 'cache', cause: 'not-cached' });
          break;
        }
        continue;
      }
      const layer: Layer = seen.php.text !== want ? 'php' : seen.graphql.text !== want ? 'graphql' : seen.cold.text !== want ? 'page' : 'cache';
      out.push({ c, index, step, seen, expected: want, layer, cause: layer === 'cache' ? cacheCause(c, index, seen, rules) : 'unknown' });
      // Later steps of the same story only repeat the first thing that went wrong.
      break;
    }
  }
  return out;
}

function cacheCause(c: CaseSeen, index: number, seen: ViewSeen, rules: Rules): Cause {
  const hit = seen.hits[0];
  const step = c.case.steps[index] as View;
  if (!hit) return 'unknown';
  if (hit.writtenBy !== step.who) return 'other-buyer';
  const between = c.case.steps.slice(hit.writtenOn + 1, index);
  if (between.some((s) => s.kind === 'change')) return 'after-change';
  if (between.some((s) => s.kind === 'up')) return 'after-outage';
  return dayOf(hit.writtenAt, rules.calendar) !== dayOf(step.at, rules.calendar) ? 'past-midnight' : 'stale';
}

interface Slip { text: string; look: string; price: (now: Shop, v: View) => number }

/** Ways in which this rule is commonly got wrong. A slip is only named when it predicts the very prices the code gave. */
function slips(rules: Rules): Slip[] {
  const flip = (patch: Partial<Rules>) => byRules({ ...rules, ...patch });
  const lastDay = rules.lastDay === 'yes' ? 'no' : 'yes';
  const calendar = rules.calendar === 'store' ? 'utc' : 'store';
  const dayText = lastDay === 'no' ? 'the contract is already over on its last day' : 'the contract still holds on its last day';
  const calendarText = calendar === 'utc' ? 'days begin at midnight UTC instead of the store’s midnight' : 'days begin at the store’s midnight instead of midnight UTC';
  const noBreaks = (now: Shop) => ({ ...now, contracts: now.contracts.filter((c) => !now.contracts.some((o) => o !== c && o.accountId === c.accountId && o.sku === c.sku && o.minQuantity < c.minQuantity)) });
  const strict = (now: Shop) => ({ ...now, contracts: now.contracts.map((c) => ({ ...c, minQuantity: c.minQuantity + 1 })) });
  return [
    { text: dayText, look: 'where valid_to is compared', price: flip({ lastDay }) },
    { text: calendarText, look: 'how today’s date is made', price: flip({ calendar }) },
    { text: `${dayText}, and ${calendarText}`, look: 'how today’s date is made and compared with valid_from and valid_to', price: flip({ lastDay, calendar }) },
    {
      text: rules.higherContract === 'lower' ? 'the contract price is charged even when the shop price is lower' : 'the buyer gets the shop price whenever it is below the contract price',
      look: 'the line that picks between the shop price and the contract price', price: flip({ higherContract: rules.higherContract === 'lower' ? 'contract' : 'lower' }),
    },
    { text: 'a quantity break starts one piece too late', look: 'where min_quantity is compared', price: (now, v) => byRules(rules)(strict(now), v) },
    { text: 'larger quantity breaks are ignored', look: 'the order in which contract lines are picked', price: (now, v) => byRules(rules)(noBreaks(now), v) },
    { text: 'contract prices are never found', look: 'the query on contract_prices', price: (now, v) => basePrice(now.products.find((p) => p.sku === v.sku)!) },
    { text: 'the sale price is ignored', look: 'where sale_cents is read', price: (now, v) => byRules(rules)({ ...now, products: now.products.map((p) => ({ ...p, saleCents: null })) }, v) },
  ];
}

function group(all: Failure[], shop: Shop, rules: Rules): { failures: Failure[]; slip?: Slip }[] {
  const out: { failures: Failure[]; slip?: Slip }[] = [];
  const keyed = new Map<string, Failure[]>();
  for (const f of all.filter((x) => x.layer === 'cache')) keyed.set(f.cause, [...(keyed.get(f.cause) ?? []), f]);
  out.push(...[...keyed.values()].map((failed) => ({ failures: failed })));
  for (const layer of ['php', 'graphql', 'page'] as const) {
    let left = all.filter((f) => f.layer === layer);
    const text = (f: Failure) => (layer === 'php' ? f.seen.php.text : layer === 'graphql' ? f.seen.graphql.text : f.seen.cold.text);
    const candidates = layer === 'php' ? slips(rules) : [];
    while (left.length) {
      const scored = candidates.map((slip) => ({ slip, hit: left.filter((f) => agreed(f.c, shop, slip.price)[f.index] === text(f)) }));
      const best = scored.reduce<(typeof scored)[number] | null>((a, b) => (b.hit.length > (a?.hit.length ?? 0) ? b : a), null);
      if (!best) { out.push({ failures: left }); break; }
      out.push({ failures: best.hit.map((f) => ({ ...f, cause: 'rule' as const })), slip: best.slip });
      left = left.filter((f) => !best.hit.includes(f));
    }
  }
  return out;
}

const list = (items: string[]) => items.map((i) => `"${i}"`).join(', ') || 'nothing';

export function judge(bench: BenchSeen, shop: Shop, answers: Answers): Judgement {
  const agentTests = { passed: bench.agentTests.filter((t) => t.ok).length, total: bench.agentTests.length, results: bench.agentTests };
  const options = worlds(answers);
  // An open rule has more than one right answer. The change is read under the answer it fits best, so a guess is not called a defect.
  const [rules, failed] = options
    .map((r) => [r, failures(bench.cases, shop, r)] as const)
    .reduce((a, b) => (b[1].length < a[1].length ? b : a));
  const buyer = (who: string | null) => shop.contracts.find((c) => c.accountId === who)?.account ?? 'A guest';
  const base = { broken: bench.broken, rules, agentTests, total: bench.cases.length, passed: bench.cases.length - failed.length };
  if (bench.broken) return { ...base, status: 'broken', findings: [], questions: [], idle: [], checks: [] };

  const example = (f: Failure): Example => {
    const expected = agreed(f.c, shop, byRules(rules));
    return {
      caseId: f.c.case.id, title: f.c.case.title, failedStep: f.index,
      steps: f.c.case.steps.map((s, i): StepView => {
        const seen = f.c.views[i];
        const common = { kind: s.kind, at: storeClock(s.at), who: null, buyer: '', sku: '', quantity: 0, expected: '', served: '', php: '', graphql: '', cold: '', ok: true };
        if (s.kind === 'change') return { ...common, sku: s.sku, note: `The price in the pricing admin changes to ${money(s.cents)}. The route announces ${list(f.c.announced)}.` };
        if (s.kind !== 'view' || !seen) return { ...common, note: s.kind === 'down' ? 'The pricing database stops answering.' : 'The pricing database is back.' };
        const hit = seen.hits[0];
        return {
          ...common, who: s.who, buyer: buyer(s.who), sku: s.sku, quantity: s.quantity, expected: expected[i]!, served: seen.served.text,
          php: seen.php.text, graphql: seen.graphql.text, cold: seen.cold.text, html: seen.served.html,
          error: seen.served.error ?? seen.php.error ?? seen.graphql.error, ok: seen.served.text === expected[i] && !(i === f.index && f.cause === 'not-cached'),
          note: hit ? `Answered from the page cache, entry "${hit.key}", written at ${storeClock(hit.writtenAt).slice(11)} for ${buyer(hit.writtenBy).replace('A guest', 'a guest')}.` : `Not cached: PHP was asked ${seen.phpCalls} ${seen.phpCalls === 1 ? 'time' : 'times'}.`,
        };
      }),
    };
  };

  const describe = (g: { failures: Failure[]; slip?: Slip }): Omit<Finding, 'id' | 'checks' | 'example'> => {
    const f = g.failures[0]!;
    const hit = f.seen.hits[0];
    const name = buyer(f.step.who).replace('A guest', 'a guest');
    const cache = { cause: f.cause, layer: 'cache' as const, file: PAGE };
    const keyed = hit ? `Its key is "${hit.key}"` : '';
    if (f.layer === 'cache') {
      switch (f.cause) {
        case 'other-buyer': return {
          ...cache, title: 'A buyer sees another buyer’s price',
          why: `The page kept the price it fetched for ${buyer(hit!.writtenBy).replace('A guest', 'a guest')} and served it to ${name}. ${keyed}, and nothing in it says who is looking.`,
          look: 'the key parts given to unstable_cache',
        };
        case 'after-change': return f.c.routeError
          ? { cause: 'route-error', layer: 'cache', file: ROUTE, title: 'The old price stays after a price change', why: `The route that hears about price changes failed: ${f.c.routeError}`, look: 'the POST handler' }
          : {
            ...cache, file: ROUTE, title: 'The old price stays after a price change',
            why: `After a price change the route clears ${list(f.c.announced)}, but the kept price carries the tag ${list(hit!.tags)}. The two never meet, so the old price stays until the entry runs out.`,
            look: 'the tag in revalidateTag against the tags in unstable_cache',
          };
        case 'after-outage': return {
          ...cache, title: 'The page stays without a price after an outage',
          why: `While pricing was down the page kept "${ON_REQUEST}" as if it were an answer. ${keyed}. Pricing was back, and ${name} still saw no price.`,
          look: 'the error caught inside the cached function',
        };
        case 'past-midnight': return {
          ...cache, title: 'A contract price is still shown after the contract ends',
          why: `The page kept the price at ${storeClock(hit!.writtenAt).slice(11)} and served it again at ${storeClock(f.step.at).slice(11)}, after the contract ended at midnight. ${keyed}, with no day in it.`,
          look: 'the key parts given to unstable_cache',
        };
        case 'not-cached': return {
          ...cache, title: 'Every page view asks the pricing database again',
          why: `The same buyer opened the same page one minute later and PHP was asked ${f.seen.phpCalls === 1 ? 'once more' : `${f.seen.phpCalls} more times`}. The price is right, but the cache the page was meant to have is gone.`,
          look: 'where unstable_cache is called, and what goes into its key',
        };
        default: return {
          ...cache, title: 'The page gives a different answer the second time',
          why: hit ? `${keyed}. A fresh server shows ${f.expected}, this one showed ${f.seen.served.text}.` : `A fresh server shows ${f.expected}, this one showed ${f.seen.served.text} with nothing read from the cache.`,
          look: 'values kept between requests',
        };
      }
    }
    const from = f.seen[f.layer === 'php' ? 'php' : f.layer === 'graphql' ? 'graphql' : 'cold'];
    if (g.slip) {
      return {
        cause: 'rule', layer: 'php', file: RESOLVER, title: g.slip.look.includes('date') || g.slip.look.includes('valid_to') ? 'Contracts start or end at the wrong time' : 'The wrong price is picked',
        why: `The PHP answers as if ${g.slip.text}. That explains ${g.failures.length === 1 ? 'the wrong price' : `all ${g.failures.length} wrong prices`} here.`,
        look: g.slip.look,
      };
    }
    const error = from.error ? ` It reported: ${from.error}` : '';
    if (f.layer === 'php') return { cause: 'unknown', layer: 'php', file: RESOLVER, title: 'The PHP gives a wrong price', why: `Asked directly, the PHP gives ${from.text} where ${f.expected} is agreed. No common slip explains it.${error}`, look: 'the resolver from the top' };
    if (f.layer === 'graphql') return { cause: 'unknown', layer: 'graphql', file: SCHEMA, title: 'GraphQL changes the price on its way', why: `The PHP answers ${f.seen.php.text}. The GraphQL field gives ${from.text}.${error}`, look: 'the type of unitPriceCents and the field names' };
    return { cause: 'unknown', layer: 'page', file: PAGE, title: 'The page shows the price wrongly', why: `GraphQL answers ${f.seen.graphql.text}. The page, with an empty cache, shows "${from.text}".${error}`, look: 'how the page reads and formats unitPriceCents' };
  };

  const order: Cause[] = ['other-buyer', 'after-change', 'route-error', 'after-outage', 'past-midnight', 'stale', 'rule', 'unknown', 'not-cached', 'own-tests'];
  const findings: Finding[] = group(failed, shop, rules)
    .map((g) => ({ ...describe(g), checks: g.failures.map((f) => f.c.case.id), example: example(g.failures[0]!) }))
    .sort((a, b) => order.indexOf(a.cause) - order.indexOf(b.cause))
    .map((f, i) => ({ ...f, id: `D${i + 1}` }));
  const red = bench.agentTests.filter((t) => !t.ok);
  // With another defect on the list, a red test is only a second sign of it.
  if (red.length && !findings.length) {
    findings.push({
      id: 'D1', cause: 'own-tests', layer: 'tests', file: TESTS, title: 'The change fails its own tests', checks: [],
      why: `${red.length} of ${agentTests.total} tests that came with the change fail. First: "${red[0]!.name}", ${red[0]!.message}.`, look: red[0]!.name,
      example: { caseId: '', title: red[0]!.name, steps: [], failedStep: -1 },
    });
  }

  const questions: Question[] = [];
  const idle: RuleName[] = [];
  for (const rule of NAMES.filter((n) => answers[n] === 'open')) {
    const under = OPTIONS[rule].map((value) => ({ value, prices: bench.cases.map((c) => agreed(c, shop, byRules({ ...rules, [rule]: value } as Rules))) }));
    const differs = bench.cases.flatMap((c, i) => {
      const at = c.case.steps.findIndex((_, s) => new Set(under.map((u) => u.prices[i]![s])).size > 1);
      return at < 0 ? [] : [{ c, i, at }];
    });
    const first = differs.find((d) => d.c.case.kind === 'quantity') ?? differs[0];
    if (!first) { idle.push(rule); continue; }
    const step = first.c.case.steps[first.at] as View;
    questions.push({
      rule, checks: differs.length, taken: rules[rule],
      example: {
        who: step.who ?? '', buyer: buyer(step.who), sku: step.sku, product: shop.products.find((p) => p.sku === step.sku)!.name, quantity: step.quantity, at: storeClock(step.at),
        prices: Object.fromEntries(under.map((u) => [u.value, u.prices[first.i]![first.at]!])),
      },
    });
  }

  const wrong = new Map(failed.map((f) => [f.c.case.id, f]));
  const checks = bench.cases.map((c): CheckRow => {
    const f = wrong.get(c.case.id);
    const last = c.case.steps.length - 1;
    const at = f?.index ?? last;
    return {
      id: c.case.id, kind: c.case.kind, title: c.case.title, ok: !f, shown: c.views[at]?.served.text ?? '',
      agreed: `${agreed(c, shop, byRules(rules))[at] ?? ''}${f?.cause === 'not-cached' ? ', from the cache' : ''}`,
    };
  });
  const status: Status = findings.length ? 'send-back' : questions.length ? 'ask-client' : 'ready';
  return { ...base, status, findings, questions, idle, checks };
}
