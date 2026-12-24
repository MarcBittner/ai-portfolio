import type { Calendar, HigherContract, LastDay } from './rules';

export const PAGE = 'app/products/[sku]/page.tsx';
export const ROUTE = 'app/api/price-changed/route.ts';
export const SCHEMA = 'schema.graphql';
export const RESOLVER = 'backend/ContractPriceResolver.php';
export const TESTS = 'tests/product-price.test.ts';
export type Files = Record<string, string>;
export const FILE_ORDER = [PAGE, ROUTE, SCHEMA, RESOLVER, TESTS];

export const sampleProducts = `sku,name,pack,list_price,sale_price
GLV-100,Nitrile exam gloves,Box of 100,12.40,
STR-20,Sterilisation pouches,Pack of 200,18.90,
LMP-7,Cordless curing light,1 unit,289.00,249.00
`;

export const sampleContracts = `account,sku,min_qty,unit_price,valid_from,valid_to
Harbor Clinics,GLV-100,1,9.80,2026-01-01,2026-06-30
Harbor Clinics,GLV-100,10,8.95,2026-01-01,2026-06-30
Pine Street Dental,GLV-100,1,10.60,2026-01-15,2026-12-31
Pine Street Dental,STR-20,1,15.20,2026-03-01,2026-08-31
Mesa Vets,STR-20,5,14.10,2026-03-01,2026-08-31
Harbor Clinics,LMP-7,1,262.00,2026-02-01,2026-06-30
`;

const QUERIES = `const PRODUCT = \`query Product($sku: ID!) {
  product(sku: $sku) { name pack }
}\`;
const PRICE = \`query Price($sku: ID!, $quantity: Int!) {
  contractPrice(sku: $sku, quantity: $quantity) { unitPriceCents }
}\`;`;

const MARKUP = `  return (
    <main className="product">
      <p className="who">{viewer ? \`Signed in as \${viewer.name}\` : 'Not signed in'}</p>
      <h1>{product.name}</h1>
      <p className="pack">{product.pack}, quantity {quantity}</p>
      <p className="price" data-price>{price ? money(price.unitPriceCents) : 'Price on request'}</p>
      <button type="button">Add to order</button>
    </main>
  );
}
`;

const HEAD = `import { unstable_cache } from 'next/cache';
import { gql } from '@/lib/gql';
import { getViewer } from '@/lib/session';`;

const PROPS = `interface Props {
  params: Promise<{ sku: string }>;
  searchParams: Promise<{ qty?: string }>;
}

const money = (cents: number) => \`$\${(cents / 100).toFixed(2)}\`;`;

const pageFirst = `${HEAD}

${QUERIES}

${PROPS}

export default async function ProductPage({ params, searchParams }: Props) {
  const { sku } = await params;
  const quantity = Number((await searchParams).qty ?? 1);
  const viewer = await getViewer();
  const { product } = await gql(PRODUCT, { sku });

  // Pricing is slow, so keep each price for an hour.
  const getPrice = unstable_cache(
    async () => (await gql(PRICE, { sku, quantity }, { accountId: viewer?.accountId })).contractPrice,
    ['product-price', sku, String(quantity)],
    { tags: [\`price:\${sku}\`], revalidate: 3600 },
  );
  const price = await getPrice().catch(() => null);

${MARKUP}`;

const today = (calendar: Calendar) => (calendar === 'store'
  ? `// A price can end at the store's midnight, so the day is part of the key.
const today = () => new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Los_Angeles' }).format(now());`
  : `// A price can end at midnight UTC, so the day is part of the key.
const today = () => now().toISOString().slice(0, 10);`);

const pageLater = (calendar: Calendar | null, catchInside: boolean) => `import { unstable_cache } from 'next/cache';
${calendar ? "import { now } from '@/lib/clock';\n" : ''}import { gql } from '@/lib/gql';
import { getViewer } from '@/lib/session';

${QUERIES}

${PROPS}${calendar ? `\n${today(calendar)}` : ''}

export default async function ProductPage({ params, searchParams }: Props) {
  const { sku } = await params;
  const quantity = Number((await searchParams).qty ?? 1);
  const viewer = await getViewer();
  const { product } = await gql(PRODUCT, { sku });

  const getPrice = unstable_cache(
${catchInside
    ? `    async () => {
      try {
        return (await gql(PRICE, { sku, quantity }, { accountId: viewer?.accountId })).contractPrice;
      } catch {
        return null; // the page shows "Price on request"
      }
    },`
    : '    async () => (await gql(PRICE, { sku, quantity }, { accountId: viewer?.accountId })).contractPrice,'}
    ['product-price', viewer?.accountId ?? 'guest', sku, String(quantity)${calendar ? ', today()' : ''}],
    { tags: [\`price:\${sku}\`], revalidate: 3600 },
  );
  const price = await getPrice()${catchInside ? '' : `.catch(() => null)`};

${MARKUP}`;

const route = (tag: string) => `import { revalidateTag } from 'next/cache';

// The pricing admin calls this after every price change.
export async function POST(request: Request) {
  const { sku } = await request.json();
  revalidateTag(\`${tag}:\${sku}\`);
  return Response.json({ revalidated: true });
}
`;

const schema = `type Query {
  product(sku: ID!): Product
  contractPrice(sku: ID!, quantity: Int!): ContractPrice
}

type Product {
  name: String!
  pack: String!
}

type ContractPrice {
  unitPriceCents: Int!
}
`;

const resolver = (day: string, end: string, result: string) => `<?php
declare(strict_types=1);

/** Resolves Query.contractPrice for the signed-in account. */
final class ContractPriceResolver
{
    public function __construct(private PDO $db)
    {
    }

    public function __invoke(array $args, array $context): array
    {
        $find = $this->db->prepare('SELECT list_cents, sale_cents FROM products WHERE sku = ?');
        $find->execute([$args['sku']]);
        $product = $find->fetch(PDO::FETCH_ASSOC);
        if ($product === false) {
            throw new InvalidArgumentException('Unknown product');
        }
        $price = $product['sale_cents'] ?? $product['list_cents'];

        $find = $this->db->prepare(
            'SELECT unit_cents FROM contract_prices
             WHERE account_id = :account AND sku = :sku AND min_quantity <= :quantity
               AND valid_from <= :today AND valid_to ${end} :today
             ORDER BY min_quantity DESC LIMIT 1'
        );
        $find->bindValue('account', $context['accountId'] ?? null);
        $find->bindValue('sku', $args['sku']);
        $find->bindValue('quantity', $args['quantity'], PDO::PARAM_INT);
        $find->bindValue('today', ${day});
        $find->execute();
        $contract = $find->fetchColumn();

        return ['unitPriceCents' => ${result}];
    }
}
`;
const CONTRACT_WINS = '$contract === false ? $price : $contract';
const LOWER_WINS = '$contract === false ? $price : min($price, $contract)';

export const goodPage = (calendar: Calendar) => pageLater(calendar, false);
export const secondPage = pageLater(null, true);
export const goodRoute = route('price');
export const goodSchema = schema;
export const goodResolver = (lastDay: LastDay, calendar: Calendar, higher: HigherContract) => resolver(
  calendar === 'store'
    ? "(new DateTimeImmutable($context['now']))\n            ->setTimezone(new DateTimeZone('America/Los_Angeles'))->format('Y-m-d')"
    : "substr($context['now'], 0, 10)",
  lastDay === 'yes' ? '>=' : '>',
  higher === 'lower' ? LOWER_WINS : CONTRACT_WINS,
);

const agentTests = `import { expect, test } from 'vitest';
import { visit } from '@/test/shop';

test('shows the contract price', async () => {
  expect(await visit({ account: 'Harbor Clinics', sku: 'GLV-100', at: '2026-04-10 10:00' })).toBe('$9.80');
});

test('uses the quantity break', async () => {
  expect(await visit({ account: 'Harbor Clinics', sku: 'GLV-100', qty: 10, at: '2026-04-10 10:00' })).toBe('$8.95');
});

test('shows the list price to guests', async () => {
  expect(await visit({ sku: 'GLV-100', at: '2026-04-10 10:00' })).toBe('$12.40');
});

test('goes back to the list price when the contract is over', async () => {
  expect(await visit({ account: 'Harbor Clinics', sku: 'GLV-100', at: '2026-07-15 10:00' })).toBe('$12.40');
});

test('keeps working when pricing is down', async () => {
  expect(await visit({ account: 'Harbor Clinics', sku: 'GLV-100', at: '2026-04-10 10:00', pricingDown: true })).toBe('Price on request');
});
`;

export const firstRound: Files = {
  [PAGE]: pageFirst,
  [ROUTE]: route('product'),
  [SCHEMA]: schema,
  [RESOLVER]: resolver("$context['now']", '>=', CONTRACT_WINS),
  [TESTS]: agentTests,
};
