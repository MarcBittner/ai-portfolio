import { buildBrCode } from "./brcode.js";

export interface Obligation { day: number; label: string; cents: number }
export interface Business {
  id: string; name: string; trade: string; city: string;
  balanceCents: number;
  /** Typical Pix sales for Monday..Sunday. */
  weekCents: number[];
  volatility: number;
  monthsOnPix: number;
  onTime: number; late: number;
  obligations: Obligation[];
  bill: { payee: string; city: string; cents: number; key: string; txid: string; what: string };
}

export const BUSINESSES: Business[] = [
  {
    id: "padaria", name: "Padaria Aurora", trade: "bakery", city: "Campinas", balanceCents: 92_000,
    weekCents: [68_000, 71_000, 74_000, 80_000, 118_000, 152_000, 96_000], volatility: 0.16, monthsOnPix: 26, onTime: 9, late: 0,
    obligations: [{ day: 2, label: "Payroll", cents: 100_000 }, { day: 12, label: "Rent", cents: 120_000 }],
    bill: { payee: "MOINHO SERRA LTDA", city: "CAMPINAS", cents: 180_000, key: "financeiro@moinho.example", txid: "NF10482", what: "Flour and yeast, supplier invoice due today" },
  },
  {
    id: "oficina", name: "Oficina Dois Irmãos", trade: "auto repair", city: "Recife", balanceCents: 54_000,
    weekCents: [90_000, 45_000, 60_000, 52_000, 110_000, 70_000, 0], volatility: 0.41, monthsOnPix: 14, onTime: 3, late: 1,
    obligations: [{ day: 3, label: "Parts account", cents: 60_000 }, { day: 12, label: "Rent", cents: 80_000 }],
    bill: { payee: "DISTRIBUIDORA NORTE", city: "RECIFE", cents: 90_000, key: "cobranca@norte.example", txid: "BOL77310", what: "Brake kits and filters for booked jobs" },
  },
  {
    id: "salao", name: "Studio Lia", trade: "hair salon", city: "Curitiba", balanceCents: 21_000,
    weekCents: [0, 24_000, 26_000, 31_000, 48_000, 66_000, 0], volatility: 0.22, monthsOnPix: 4, onTime: 0, late: 0,
    obligations: [{ day: 5, label: "Chair rent", cents: 40_000 }],
    bill: { payee: "BELA COSMETICOS", city: "CURITIBA", cents: 98_000, key: "pix@bela.example", txid: "PED5521", what: "Colour and treatment stock" },
  },
];

export const businessById = (id: string): Business => {
  const b = BUSINESSES.find((x) => x.id === id);
  if (!b) throw new Error("unknown business");
  return b;
};

export const sampleCode = (b: Business): string =>
  buildBrCode({ key: b.bill.key, payee: b.bill.payee, city: b.bill.city, amountCents: b.bill.cents, txid: b.bill.txid });
