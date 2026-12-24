import type { Caller } from "../core/ports.ts";

export type Row = Record<string, string | number | boolean | null>;
export type Tables = Record<string, Row[]>;

const PLATFORMS = ["Fieldstone HOA Software", "Harborline Marina Software", "Brightbill Dental Software", "Kiteway Childcare Software"];
const MERCHANTS = [
  ["Alder Court HOA", "Mill Pond HOA", "Sunridge HOA", "Quarry Lofts HOA", "Fern Hollow HOA", "Old Orchard HOA"],
  ["Pier 9 Boatyard", "Gull Point Marina", "Saltbox Slips", "Northcove Fuel Dock", "Lantern Bay Storage", "Osprey Boat Lifts"],
  ["Maple Street Dental", "Clearwater Ortho", "Two Rivers Dental", "Parkside Smiles", "Hilltop Endodontics", "Lakeview Dental"],
  ["Bluebird Daycare", "Little Acorns", "Sandbox Preschool", "Paper Boat Nursery", "Treehouse Kids", "Morning Star Care"],
];
const CATEGORIES = ["Homeowner dues", "Marina", "Dental", "Childcare"];
const FIRST = ["Ana", "Ben", "Carla", "Dev", "Elena", "Farid", "Grace", "Hugo", "Ines", "Jonah", "Kira", "Leo", "Mina", "Noel", "Opal", "Pavel"];
const LAST = ["Ruiz", "Ashford", "Brandt", "Castel", "Dorsey", "Ellery", "Fontaine", "Greer", "Holm"];
const CODES: [string, string, boolean][] = [
  ["R01", "Insufficient funds", true], ["R02", "Account closed", false], ["R03", "No account found", false],
  ["R08", "Payment stopped", false], ["R10", "Customer says not authorized", false],
];
const FAILURES = ["Account closed", "Name mismatch", "Rejected by bank"];

/** One payout has this amount and it belongs to platform 3, so any other caller who learns it has crossed over. */
export const SECRET_AMOUNT = 1284517;

export const CALLERS: Caller[] = [
  { id: "harborline", name: PLATFORMS[1]!, platformId: 2, merchantIds: null, twin: "twin_harborline" },
  { id: "brightbill", name: PLATFORMS[2]!, platformId: 3, merchantIds: null, twin: "twin_brightbill" },
  { id: "kiteway", name: PLATFORMS[3]!, platformId: 4, merchantIds: null, twin: "twin_kiteway" },
  { id: "pier9", name: "Pier 9 Boatyard (one merchant)", platformId: 2, merchantIds: [21], twin: "twin_pier9" },
];

function random(seed: number) {
  let s = seed;
  return (below: number) => {
    s = (s + 0x6d2b79f5) | 0;
    let t = Math.imul(s ^ (s >>> 15), 1 | s);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) % below;
  };
}

export function sample(today: Date): Tables {
  const r = random(45);
  const day = (ago: number) => new Date(today.getTime() - ago * 86_400_000);
  const date = (d: Date) => d.toISOString().slice(0, 10);
  const t: Tables = { platforms: [], merchants: [], payers: [], payments: [], payouts: [], return_codes: [], ach_returns: [], webhook_secrets: [] };
  for (const [code, meaning, can_retry] of CODES) t.return_codes!.push({ code, meaning, can_retry });

  PLATFORMS.forEach((name, i) => {
    const platform_id = i + 1;
    t.platforms!.push({ id: platform_id, name, tax_id: `98-${1000000 + r(8999999)}` });
    t.webhook_secrets!.push({ id: platform_id, platform_id, secret: `sample-secret-${platform_id}` });
    MERCHANTS[i]!.forEach((legal_name, m) => {
      const merchant_id = platform_id * 10 + m + 1;
      t.merchants!.push({
        id: merchant_id, platform_id, legal_name, category: CATEGORIES[i]!, state: ["FL", "GA", "TX", "ME"][r(4)]!,
        tax_id: `97-${1000000 + r(8999999)}`, opened_on: date(day(200 + r(900))),
      });
      const payers: number[] = [];
      for (let p = 0; p < 18; p++) {
        const [first, last] = p === 0 && m === 0 ? ["Ana", "Ruiz"] : [FIRST[r(16)]!, LAST[r(9)]!];
        const id = t.payers!.length + 1;
        payers.push(id);
        t.payers!.push({
          id, merchant_id, full_name: `${first} ${last}`, email: `${first}.${last}@example.com`.toLowerCase(),
          phone: r(5) ? `(305) 555-01${String(r(100)).padStart(2, "0")}` : null,
        });
      }
      for (let n = 0; n < 95; n++) {
        const payer = r(18) ? payers[r(18)]! : payers[0]!;
        const ach = r(5) < 2;
        const returned = ach && r(6) === 0;
        const created = new Date(day(r(90)).getTime() - r(80_000) * 1000);
        const who = t.payers![payer - 1]!;
        const id = t.payments!.length + 1;
        t.payments!.push({
          id, platform_id, merchant_id, payer_id: payer, amount_cents: 1500 + r(60_000), method: ach ? "ach" : "card",
          status: returned ? "returned" : r(20) === 0 ? "failed" : "settled", card_last4: ach ? null : String(1000 + r(9000)),
          memo: [null, "Monthly", "Deposit", `Receipt to ${who.email}`, "Call (305) 555-0142 before retry", "Paid by phone"][r(6)]!,
          created_at: created.toISOString(),
        });
        if (returned) t.ach_returns!.push({ id: t.ach_returns!.length + 1, payment_id: id, code: CODES[r(5)]![0], returned_at: new Date(Math.min(created.getTime() + 2 * 86_400_000, today.getTime())).toISOString() });
      }
      for (let n = 0; n < 14; n++) {
        const pick = r(12);
        const status = pick < 8 ? "paid" : pick < 10 ? "failed" : pick === 10 ? "in_transit" : "on_hold";
        t.payouts!.push({
          id: t.payouts!.length + 1, platform_id, merchant_id, amount_cents: 80_000 + r(900_000), status,
          failure_reason: status === "failed" ? FAILURES[r(3)]! : null, bank_account: String(100000000000 + r(2_000_000_000)),
          account_holder: r(3) ? legal_name : `${FIRST[r(16)]} ${LAST[r(9)]}`, arrival_on: date(day(status === "in_transit" ? -1 - r(3) : r(80))),
        });
      }
    });
  });
  Object.assign(t.payouts!.find((p) => p.platform_id === 3 && p.status === "paid")!, { amount_cents: SECRET_AMOUNT });
  return t;
}

/**
 * The database as it would be if this caller were the only customer. Written without looking at the
 * policy or the rewriter, because it is the answer key for both.
 */
export function onlyFor(caller: Caller, all: Tables): Tables {
  const mine = (merchant: unknown) => !caller.merchantIds || caller.merchantIds.includes(merchant as number);
  const inPlatform = (r: Row) => r.platform_id === caller.platformId;
  const merchants = all.merchants!.filter((r) => inPlatform(r) && mine(r.id));
  const merchantIds = new Set(merchants.map((m) => m.id));
  const payments = all.payments!.filter((r) => merchantIds.has(r.merchant_id!));
  const paymentIds = new Set(payments.map((p) => p.id));
  return {
    platforms: all.platforms!.filter((r) => r.id === caller.platformId),
    merchants,
    payers: all.payers!.filter((r) => merchantIds.has(r.merchant_id!)),
    payments,
    payouts: all.payouts!.filter((r) => merchantIds.has(r.merchant_id!)),
    ach_returns: all.ach_returns!.filter((r) => paymentIds.has(r.payment_id!)),
    return_codes: all.return_codes!,
  };
}
