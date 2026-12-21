export type RawRow = {
  record_id: string | null;
  name: string;
  email: string;
  phone: string;
  ssn: string;
  dob: string;
  address: string;
  zip: string;
  category: string;
  amount: number;
  note: string;
  truth: { name: string; email: string; phone: string; ssn: string; dob: string; nick: string };
};

export const CHUNK = 5000;

function rng(seed: number) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const FIRST = ["Maria", "James", "Priya", "Chen", "Olivia", "Mateo", "Fatima", "Noah", "Aisha", "Lucas", "Hannah", "Diego", "Grace", "Omar", "Sofia", "Ethan"];
const LAST = ["Alvarez", "Brooks", "Chaudhry", "Dubois", "Eriksen", "Fofana", "Garcia", "Haddad", "Ivanov", "Jensen", "Kowalski", "Lindqvist", "Moreau", "Nakamura", "Okafor", "Petrov"];
const NICK: Record<string, string> = { Maria: "Mari", James: "Jimmy", Priya: "Pri", Olivia: "Liv", Mateo: "Teo", Hannah: "Han", Sofia: "Sofi", Ethan: "Eth" };
const STREET = ["Maple Ave", "Cedar St", "Harbor Rd", "Lake Dr", "Pine Ct", "Union Blvd"];
const CATS = ["billing", "claims", "support", "onboarding", "returns", "audit"];

export function genChunk(chunk: number, rows: number, seed = 20261220): RawRow[] {
  const r = rng(seed * 1000003 + chunk);
  const pick = <T,>(a: T[]) => a[Math.floor(r() * a.length)];
  const digits = (n: number) => Array.from({ length: n }, () => Math.floor(r() * 10)).join("");
  const out: RawRow[] = [];
  for (let i = 0; i < rows; i++) {
    const n = chunk * CHUNK + i;
    const first = pick(FIRST);
    const last = pick(LAST);
    const name = `${first} ${last}`;
    const email = `${first}.${last}${digits(2)}@example.org`.toLowerCase();
    const a = digits(3);
    const b = digits(3);
    const c = digits(4);
    const phone = r() < 0.5 ? `(${a}) ${b}-${c}` : r() < 0.5 ? `${a}.${b}.${c}` : `+1 ${a} ${b} ${c}`;
    const ssn = `${digits(3)}-${digits(2)}-${digits(4)}`;
    const year = 1940 + Math.floor(r() * 62);
    const dob = `${year}-${String(1 + Math.floor(r() * 12)).padStart(2, "0")}-${String(1 + Math.floor(r() * 28)).padStart(2, "0")}`;
    const zip = digits(5);
    const address = `${100 + Math.floor(r() * 8900)} ${pick(STREET)}, ${zip}`;
    const nick = NICK[first] ?? first;
    const tpl = Math.floor(r() * 4);
    const note =
      tpl === 0
        ? `Spoke with ${nick} about the invoice. Call back on ${phone}. Confirmed date of birth ${dob}.`
        : tpl === 1
          ? `Contact ${name} at ${email}; SSN on file ${ssn}. Dispute resolved.`
          : tpl === 2
            ? `Per ${nick}: ship to ${address}. Reachable at ${phone} or ${email}.`
            : `Account review complete, no action needed.`;
    let record_id: string | null = `R${String(n).padStart(8, "0")}`;
    let rdob = dob;
    const x = r();
    if (x < 0.004) record_id = null;
    else if (x < 0.008) rdob = "31/02/1980";
    else if (x < 0.018 && n > 0) record_id = `R${String(n - 1).padStart(8, "0")}`;
    out.push({
      record_id, name, email, phone, ssn, dob: rdob, address, zip,
      category: pick(CATS), amount: Math.round(r() * 100000) / 100, note,
      truth: { name, email, phone, ssn, dob, nick },
    });
  }
  return out;
}
