// A stand-in for an old core banking system: fixed-width records, amounts in cents, dates as MMDDYYYY.
export type Tenant = "harbor" | "pinecrest";

const LAYOUT = { memberId: 8, first: 12, last: 14, zip: 5, phone: 10, loanType: 4, pastDue: 9, installment: 9, daysLate: 3, nextDue: 8, attempts7d: 2, flags: 4 } as const;

export interface MemberRecord {
  memberId: string;
  first: string;
  last: string;
  zip: string;
  phone: string;
  loanType: string;
  pastDueCents: number;
  installmentCents: number;
  daysLate: number;
  nextDue: string;
  attempts7d: number;
  cease: boolean;
}

function record(v: Record<keyof typeof LAYOUT, string | number>): string {
  return (Object.keys(LAYOUT) as (keyof typeof LAYOUT)[])
    .map((k) => (typeof v[k] === "number" ? String(v[k]).padStart(LAYOUT[k], "0") : String(v[k]).padEnd(LAYOUT[k])))
    .join("");
}

export function parseRecord(line: string): MemberRecord {
  const width = Object.values(LAYOUT).reduce((a, b) => a + b, 0);
  if (line.length !== width) throw new Error(`core record is ${line.length} bytes, expected ${width}`);
  let at = 0;
  const f = {} as Record<keyof typeof LAYOUT, string>;
  for (const [k, n] of Object.entries(LAYOUT)) {
    f[k as keyof typeof LAYOUT] = line.slice(at, at + n).trim();
    at += n;
  }
  const num = (k: keyof typeof LAYOUT) => {
    if (!/^\d+$/.test(f[k])) throw new Error(`core field ${k} is not numeric`);
    return Number(f[k]);
  };
  const iso = /^(\d\d)(\d\d)(\d{4})$/.exec(f.nextDue);
  if (!iso) throw new Error("core field nextDue is not MMDDYYYY");
  return {
    memberId: f.memberId, first: f.first, last: f.last, zip: f.zip, phone: f.phone, loanType: f.loanType,
    pastDueCents: num("pastDue"), installmentCents: num("installment"), daysLate: num("daysLate"),
    nextDue: `${iso[3]}-${iso[1]}-${iso[2]}`, attempts7d: num("attempts7d"), cease: f.flags.includes("C"),
  };
}

const CORE: Record<Tenant, string[]> = {
  harbor: [
    record({ memberId: "HB100231", first: "Dana", last: "Okafor", zip: "90731", phone: "3105550142", loanType: "AUTO", pastDue: 41260, installment: 41260, daysLate: 18, nextDue: "12222026", attempts7d: 1, flags: "" }),
    record({ memberId: "HB100877", first: "Luis", last: "Marquez", zip: "90802", phone: "5625550187", loanType: "PERS", pastDue: 28800, installment: 14400, daysLate: 47, nextDue: "12152026", attempts7d: 7, flags: "" }),
  ],
  pinecrest: [
    record({ memberId: "PC500019", first: "Ruth", last: "Lindqvist", zip: "55811", phone: "2185550110", loanType: "CARD", pastDue: 9650, installment: 4800, daysLate: 33, nextDue: "12182026", attempts7d: 0, flags: "" }),
  ],
};

export function coreLookup(tenant: Tenant, memberId: string): string | undefined {
  return CORE[tenant].find((l) => l.startsWith(memberId));
}
