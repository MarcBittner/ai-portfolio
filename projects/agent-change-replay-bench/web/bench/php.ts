import type { Shop } from './rules';

interface PhpRuntime {
  binary: Promise<unknown>;
  run(code: string): Promise<unknown>;
  refresh(): Promise<unknown>;
  writeFile(path: string, data: string): Promise<unknown>;
  addEventListener(type: 'output' | 'error', listener: (e: CustomEvent<unknown[]>) => void): void;
}
export type PhpReply = { ok: true; value: unknown } | { ok: false; error: string };
export interface PriceCall { args: { sku: string; quantity: number }; context: { accountId: string | null; now: string } }
export interface Php {
  /** Starts PHP afresh with this resolver file. Returns the error when the file does not load. */
  load(resolver: string): Promise<string | null>;
  seed(shop: Shop): Promise<void>;
  setPrice(line: number, cents: number): Promise<void>;
  price(call: PriceCall, pricingDown: boolean): Promise<PhpReply>;
}

const MARK = '\u0001reply:';
const HOST = `<?php
declare(strict_types=1);
error_reporting(E_ALL & ~E_DEPRECATED);
function bench_db(): PDO {
    static $db = null;
    if ($db === null) {
        $db = new PDO('sqlite:/tmp/pricing.db', null, null, [PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION]);
    }
    return $db;
}
function bench_seed(array $shop): string {
    $db = bench_db();
    $db->exec('DROP TABLE IF EXISTS products; DROP TABLE IF EXISTS contract_prices;
        CREATE TABLE products (sku TEXT PRIMARY KEY, name TEXT NOT NULL, pack TEXT NOT NULL, list_cents INTEGER NOT NULL, sale_cents INTEGER);
        CREATE TABLE contract_prices (id INTEGER PRIMARY KEY, account_id TEXT NOT NULL, sku TEXT NOT NULL REFERENCES products,
            min_quantity INTEGER NOT NULL, unit_cents INTEGER NOT NULL, valid_from TEXT NOT NULL, valid_to TEXT NOT NULL);');
    $db->beginTransaction();
    $add = $db->prepare('INSERT INTO products VALUES (?, ?, ?, ?, ?)');
    foreach ($shop['products'] as $p) $add->execute([$p['sku'], $p['name'], $p['pack'], $p['listCents'], $p['saleCents']]);
    $add = $db->prepare('INSERT INTO contract_prices VALUES (?, ?, ?, ?, ?, ?, ?)');
    foreach ($shop['contracts'] as $c) $add->execute([$c['line'], $c['accountId'], $c['sku'], $c['minQuantity'], $c['cents'], $c['from'], $c['to']]);
    $db->commit();
    return 'seeded';
}
function bench_set_price(array $in): string {
    bench_db()->prepare('UPDATE contract_prices SET unit_cents = ? WHERE id = ?')->execute([$in['cents'], $in['line']]);
    return 'changed';
}
function bench_price(array $in): mixed {
    // While pricing is down the resolver gets a database without its tables, so its own queries fail.
    $db = $in['down'] ? new PDO('sqlite::memory:', null, null, [PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION]) : bench_db();
    return (new ContractPriceResolver($db))($in['args'], $in['context']);
}
function bench_answer(string $call, string $json): void {
    try {
        $reply = ['ok' => true, 'value' => $call(json_decode($json, true, 512, JSON_THROW_ON_ERROR))];
    } catch (Throwable $e) {
        $reply = ['ok' => false, 'error' => get_class($e) . ': ' . $e->getMessage() . ' (line ' . $e->getLine() . ')'];
    }
    echo "\\x01reply:", json_encode($reply, JSON_UNESCAPED_SLASHES | JSON_PARTIAL_OUTPUT_ON_ERROR), "\\n";
}
`;

const tidy = (text: string) => text.replace(/<[^>]+>/g, '').replaceAll('/tmp/ContractPriceResolver.php', 'ContractPriceResolver.php').trim().split('\n').slice(0, 3).join(' ');

export async function wrapPhp(runtime: PhpRuntime): Promise<Php> {
  let out = '';
  let resolver = '';
  let shop: Shop | null = null;
  const changes = new Map<number, number>();
  const collect = (e: CustomEvent<unknown[]>) => { out += e.detail.join(''); };
  runtime.addEventListener('output', collect);
  runtime.addEventListener('error', collect);
  await runtime.binary;

  const run = async (code: string): Promise<string> => {
    out = '';
    try { await runtime.run(code); } catch (e) { out += `PHP stopped: ${String(e)}`; }
    return out;
  };
  const start = async () => {
    await runtime.refresh();
    await runtime.writeFile('/tmp/host.php', HOST);
    await runtime.writeFile('/tmp/ContractPriceResolver.php', resolver);
  };
  const call = async (name: string, input: unknown): Promise<PhpReply> => {
    const json = JSON.stringify(input).replace(/\\/g, '\\\\').replace(/'/g, "\\'");
    const text = await run(`<?php require_once '/tmp/host.php'; require_once '/tmp/ContractPriceResolver.php'; bench_answer('${name}', '${json}');`);
    const at = text.lastIndexOf(MARK);
    if (at >= 0) return JSON.parse(text.slice(at + MARK.length)) as PhpReply;
    // No reply means the resolver ended the process; the next call needs a new one with the same data.
    await start();
    if (shop && name !== 'bench_seed') {
      await call('bench_seed', shop);
      for (const [line, cents] of changes) await call('bench_set_price', { line, cents });
    }
    return { ok: false, error: tidy(text) || 'The resolver ended the PHP process.' };
  };

  return {
    async load(source) {
      resolver = source;
      shop = null;
      await start();
      const text = await run(`<?php require_once '/tmp/host.php'; require_once '/tmp/ContractPriceResolver.php'; echo class_exists('ContractPriceResolver') ? 'loaded' : 'The file does not define the class ContractPriceResolver.';`);
      return text.trim() === 'loaded' ? null : tidy(text) || 'The file ended the PHP process while loading.';
    },
    async seed(next) {
      shop = next;
      changes.clear();
      const reply = await call('bench_seed', next);
      if (!reply.ok) throw new Error(`The sample database could not be filled: ${reply.error}`);
    },
    async setPrice(line, cents) {
      changes.set(line, cents);
      await call('bench_set_price', { line, cents });
    },
    price: ({ args, context }, down) => call('bench_price', { args, context, down }),
  };
}
