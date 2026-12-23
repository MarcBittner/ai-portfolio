export interface Brand {
  id: string;
  name: string;
  ticker: string | null;
  priceCents: number;
  aliases: string[];
}

export const BRANDS: Brand[] = [
  { id: 'bluebird', name: 'Bluebird Coffee', ticker: 'BLBD', priceCents: 4825, aliases: ['BLUEBIRD COFFEE', 'BLUEBIRD'] },
  { id: 'streamly', name: 'Streamly', ticker: 'STLY', priceCents: 21840, aliases: ['STREAMLY', 'STREAMLY COM'] },
  { id: 'northmart', name: 'Northmart', ticker: 'NMRT', priceCents: 9310, aliases: ['NORTHMART', 'NORTHMART SUPERCENTER'] },
  { id: 'motorline', name: 'Motorline Fuel', ticker: 'MTRL', priceCents: 3675, aliases: ['MOTORLINE FUEL', 'MOTORLINE'] },
  { id: 'corner', name: 'Corner Bakery (family owned)', ticker: null, priceCents: 0, aliases: ['CORNER BAKERY'] },
];

export const brandById = (id: string) => BRANDS.find((b) => b.id === id);

/** Card statements wrap the shop name in processor prefixes, store numbers and punctuation. */
export function cleanDescriptor(raw: string): string {
  return raw
    .toUpperCase()
    .replace(/^(SQ|TST|PP|PAYPAL)\s*\*\s*/, '')
    .replace(/#\s*\d+/g, ' ')
    .replace(/\s\d{2,}\b/g, ' ')
    .replace(/[^A-Z0-9]+/g, ' ')
    .trim();
}

export function matchBrand(descriptor: string, learned: Record<string, string> = {}): Brand | undefined {
  const name = cleanDescriptor(descriptor);
  const id = learned[name];
  if (id) return brandById(id);
  return BRANDS.find((b) => b.aliases.includes(name));
}

export const MICRO = 1_000_000;

/** Whole millionths of a share, rounded down so a buy never gives more than was paid for. */
export const microShares = (cents: number, priceCents: number) => Math.floor((cents * MICRO) / priceCents);

export const SHOPS = [
  { key: 'coffee', label: 'Bluebird Coffee', descriptor: 'SQ *BLUEBIRD COFFEE #0212', amountCents: 640 },
  { key: 'stream', label: 'Streamly monthly', descriptor: 'STREAMLY.COM', amountCents: 1549 },
  { key: 'grocer', label: 'Northmart', descriptor: 'NORTHMART SUPERCENTER 4411', amountCents: 8237 },
  { key: 'bakery', label: 'Corner Bakery', descriptor: 'TST* CORNER BAKERY', amountCents: 985 },
  { key: 'fuel', label: 'Fuel station', descriptor: 'MTRLINE 88 SPRINGFIELD', amountCents: 4210 },
] as const;
