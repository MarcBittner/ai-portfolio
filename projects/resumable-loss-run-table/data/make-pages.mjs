// Writes data/pages.json: the packet of one made-up client (11 loss runs) and 100 test pages,
// each with the values that are right. The values come first; the page text is printed from them.
import { writeFileSync } from "node:fs";

const INSURERS = {
  larkspur: "Larkspur Indemnity",
  quarry: "Quarry Hill Casualty",
  pinwheel: "Pinwheel Mutual",
  tidewell: "Tidewell Assurance",
};
const CLIENT = "Wholesale bakery account 4471";
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const money = (n) => n.toLocaleString("en-US");
const us = (d) => `${d.slice(5, 7)}/${d.slice(8)}/${d.slice(0, 4)}`;
const usShort = (d) => `${d.slice(5, 7)}/${d.slice(8)}/${d.slice(2, 4)}`;
const word = (d) => `${d.slice(8)} ${MONTHS[Number(d.slice(5, 7)) - 1]} ${d.slice(0, 4)}`;
const pad = (s, n) => String(s).padEnd(n);
const lpad = (s, n) => String(s).padStart(n);

// A claim: id, date of loss, status, cause, paid (indemnity), expense, reserve, recovery.
const c = (id, date, status, cause, paid, reserve, extra = {}) => ({ id, date, status, cause, paid, expense: 0, reserve, recovery: 0, ...extra });
// Larkspur and Quarry Hill print house codes with no legend on the page.
const code = (x, open) => (x.status === "reopened" ? "RO" : x.status === "open" ? open : x.paid ? "SF" : "CWP");

const revision = (x) => `Adjuster: reserve now ${money(x.revised)}, column not yet updated.`;

const render = {
  larkspur(p) {
    const out = [INSURERS.larkspur.toUpperCase(), "Commercial package - loss experience report",
      `Insured: ${CLIENT}`, `Policy terms: ${p.terms.join(", ")}     Valued as of ${us(p.valued)}`, ""];
    if (!p.claims.length) return [...out, `No claims have been reported for the ${p.terms.join(", ")} policy term.`, "", "End of report"];
    out.push("CLAIM NO    DATE OF LOSS  STS         CAUSE                     PAID   RESERVE  INCURRED");
    for (const x of p.claims) {
      out.push(`${pad(x.id, 12)}${pad(us(x.date), 14)}${pad(code(x, "OS"), 12)}${pad(x.cause, 22)}${lpad(money(x.paid), 8)}${lpad(x.smudge ?? money(x.reserve), 10)}${lpad(money(x.paid + x.reserve), 10)}`);
      if (x.note) out.push(`            ${x.note}`);
      if (x.revised !== undefined) out.push(`            ${revision(x)}`);
    }
    const t = (f) => money(p.claims.reduce((s, x) => s + f(x), 0));
    out.push("", `${pad("TOTALS", 60)}${lpad(t((x) => x.paid), 8)}${lpad(t((x) => x.reserve), 10)}${lpad(t((x) => x.paid + x.reserve), 10)}`);
    out.push("Incurred = paid plus outstanding reserve.");
    return out;
  },
  quarry(p) {
    const out = ["Quarry Hill Casualty  |  Claim listing", `Account: ${CLIENT}`,
      `Run date ${word(p.valued)}. Figures valued at ${word(p.valued)}.`, `Policy year ${p.terms.join(" and ")}`, ""];
    if (!p.claims.length) return [...out, `Nil claims for policy year ${p.terms.join(" and ")}. This letter confirms a clean record.`];
    out.push("Claim       Loss date     Description              Sts      Total paid   Incurred");
    for (const x of p.claims) {
      out.push(`${pad(x.id, 12)}${pad(word(x.date), 14)}${pad(x.cause, 25)}${pad(code(x, "PND"), 9)}${lpad(money(x.paid), 10)}${lpad(money(x.paid + x.reserve), 11)}`);
      if (x.note) out.push(`            ${x.note}`);
      if (x.revised !== undefined) out.push(`            ${revision(x)}`);
    }
    out.push("", `${p.claims.length} claim(s). Incurred total ${money(p.claims.reduce((s, x) => s + x.paid + x.reserve, 0))}`);
    return out;
  },
  pinwheel(p) {
    const out = ["PINWHEEL MUTUAL - LOSS RUN", `${CLIENT}`, `EVAL DATE ${usShort(p.valued)}   POL YR ${p.terms.join("/")}`, ""];
    if (!p.claims.length) return [...out, `*** NO LOSSES ON FILE FOR POL YR ${p.terms.join("/")} ***`];
    out.push("REF        LOSS DT    ST  DESCRIPTION             O/S RES   PD TO DATE     RECOV");
    for (const x of p.claims) {
      out.push(`${pad(x.id, 11)}${pad(usShort(x.date), 11)}${pad(x.status === "reopened" ? "RO" : x.status === "open" ? "O" : "C", 4)}${pad(x.cause, 20)}${lpad(x.smudge ?? money(x.reserve), 11)}${lpad(money(x.paid), 13)}${lpad(x.recovery ? `(${money(x.recovery)})` : "-", 10)}`);
      if (x.note) out.push(`           ${x.note}`);
      if (x.revised !== undefined) out.push(`           ${revision(x)}`);
    }
    out.push("", "ST: O open, C closed, RO reopened. RECOV = money received back, not yet taken off PD TO DATE.");
    return out;
  },
  tidewell(p) {
    const out = ["Tidewell Assurance", "Fleet vehicles - claims history", `Named insured: ${CLIENT}`,
      `Period(s): ${p.terms.map((y) => `01/01/${y} to 12/31/${y}`).join("; ")}`, `Information as at ${p.valued}`, ""];
    if (!p.claims.length) return [...out, "We have no record of any loss during this period."];
    for (const x of p.claims) {
      const state = x.status === "open" ? "Open" : x.status === "closed" ? `Closed ${x.closedOn ?? x.date.slice(0, 7)}` : `Closed ${x.closedOn ?? x.date.slice(0, 7)}; reopened ${x.reopenedOn ?? p.valued.slice(0, 7)}`;
      out.push(`${x.id}   Date of loss ${x.date}   ${x.cause}`);
      out.push(`   File: ${state}`);
      out.push(`   Indemnity paid ${money(x.paid)}   Expense paid ${money(x.expense)}   Outstanding ${x.smudge ?? money(x.reserve)}${x.recovery ? `   Salvage recovered ${money(x.recovery)}` : ""}`);
      if (x.note) out.push(`   Note: ${x.note}`);
      if (x.revised !== undefined) out.push(`   ${revision(x)}`);
      out.push("");
    }
    return out;
  },
};

const page = (id, kind, valued, terms, claims, extra = {}) => {
  const p = { id, kind, valued, terms, claims, ...extra };
  const lines = render[kind](p);
  if (p.scan) lines.unshift("[scanned copy, text as read by the scanner]");
  return {
    id, kind, insurer: INSURERS[kind], text: lines.join("\n"), scan: !!p.scan,
    truth: {
      valued, terms,
      claims: claims.map((x) => ({
        claim: x.id, date: x.date, status: x.status,
        paid: x.paid + x.expense - x.recovery,
        held: x.smudge ? null : (x.revised ?? x.reserve),
      })),
    },
  };
};

// The packet. Traps: Larkspur prints incurred as paid plus reserve, Quarry Hill prints incurred without a
// reserve column; one claim is closed and opened again; claims appear in two lists (the later one counts);
// Pinwheel recoveries lower the paid sum; 2024 has a statement of no claims; one scan has an unreadable figure.
const packet = [
  page("p01", "larkspur", "2023-01-15", [2022], [
    c("LK-22-0107", "2022-02-03", "closed", "Slip at loading dock", 8450, 0),
    c("LK-22-0311", "2022-05-19", "open", "Oven fire damage", 21000, 14500),
    c("LK-22-0452", "2022-08-27", "closed", "Product recall cost", 3975, 0),
    c("LK-22-0616", "2022-11-08", "open", "Customer injury", 1200, 9800),
  ]),
  page("p02", "quarry", "2025-02-05", [2024], [
    c("QH-4401", "2024-01-22", "open", "Mixer hand injury", 6300, 11200),
    c("QH-4417", "2024-04-09", "closed", "Water leak, storeroom", 4820, 0),
    c("QH-4452", "2024-07-30", "open", "Flour dust complaint", 900, 5100),
    c("QH-4488", "2024-12-02", "open", "Ice on front step", 0, 7500),
  ]),
  page("p03", "pinwheel", "2026-01-20", [2025], [
    c("PW-5001", "2025-02-11", "closed", "Forklift damage", 7600, 0, { recovery: 2500 }),
    c("PW-5019", "2025-06-03", "open", "Burn injury", 5400, 18600),
    c("PW-5033", "2025-09-14", "open", "Power surge, ovens", 12750, 4250),
    c("PW-5040", "2025-11-29", "open", "Break-in", 0, 3900),
  ]),
  page("p04", "tidewell", "2026-11-01", [2022, 2023], [
    c("TW-1180", "2022-06-16", "closed", "Delivery van rear-end", 9400, 0, { expense: 650, recovery: 1800, closedOn: "2022-10" }),
    c("TW-1236", "2023-03-02", "reopened", "Cyclist struck by van", 15200, 12000, { expense: 2300, closedOn: "2023-09", reopenedOn: "2025-04" }),
  ]),
  page("p05", "larkspur", "2024-01-12", [2023], [
    c("LK-23-0088", "2023-01-30", "open", "Repetitive strain", 2600, 7400),
    c("LK-23-0240", "2023-06-12", "closed", "Glass in product", 5150, 0),
    c("LK-23-0391", "2023-10-04", "open", "Sprinkler discharge", 0, 16000),
  ]),
  page("p06", "tidewell", "2026-11-01", [2024], []),
  page("p07", "larkspur", "2026-10-31", [2022, 2023], [
    c("LK-22-0311", "2022-05-19", "closed", "Oven fire damage", 33900, 0),
    c("LK-22-0452", "2022-08-27", "reopened", "Product recall cost", 3975, 2500, { note: "Reopened 03/2026: distributor claim received." }),
    c("LK-22-0616", "2022-11-08", "closed", "Customer injury", 10450, 0),
    c("LK-23-0088", "2023-01-30", "closed", "Repetitive strain", 11320, 0),
    c("LK-23-0391", "2023-10-04", "open", "Sprinkler discharge", 9800, 6200),
  ]),
  page("p11", "tidewell", "2026-11-01", [2026], [
    c("TW-1530", "2026-03-12", "open", "Reversing into gate", 2100, 900, { expense: 150 }),
    c("TW-1561", "2026-08-05", "open", "Injury to other driver", 1750, 4200, { expense: 300, smudge: "4,#00" }),
  ], { scan: true }),
  page("p08", "pinwheel", "2026-11-05", [2026], [
    c("PW-6004", "2026-01-17", "closed", "Delivery dock fall", 4100, 0),
    c("PW-6022", "2026-05-08", "open", "Freezer breakdown", 8900, 6100, { recovery: 1250 }),
    c("PW-6037", "2026-09-21", "open", "Allergen complaint", 500, 14500),
  ]),
  page("p09", "quarry", "2026-11-02", [2024], [
    c("QH-4401", "2024-01-22", "closed", "Mixer hand injury", 16940, 0),
    c("QH-4452", "2024-07-30", "open", "Flour dust complaint", 2400, 3600, { revised: 5600 }),
    c("QH-4488", "2024-12-02", "reopened", "Ice on front step", 6100, 2000, { note: "Closed 08/2025, reopened 06/2026." }),
  ]),
  page("p10", "tidewell", "2026-11-01", [2025], [
    c("TW-1402", "2025-07-07", "closed", "Windscreen and mirror", 1150, 0, { expense: 90, closedOn: "2025-08" }),
    c("TW-1455", "2025-10-23", "open", "Van side collision", 3800, 6400, { expense: 420 }),
  ]),
];

// 100 test pages of the four kinds, from a fixed seed. Pinwheel sends the fewest lists.
const COUNT = { larkspur: 35, quarry: 35, pinwheel: 10, tidewell: 20 };
let seed = 20261231;
const rnd = () => ((seed = (seed * 48271) % 2147483647) / 2147483647);
const int = (a, b) => a + Math.floor(rnd() * (b - a + 1));
const pick = (a) => a[int(0, a.length - 1)];
const CAUSES = ["Slip and fall", "Vehicle collision", "Water damage", "Hand injury", "Fire in storeroom", "Theft of stock", "Glass in product", "Back strain", "Power surge", "Freezer breakdown"];
const PREFIX = { larkspur: "LK", quarry: "QH", pinwheel: "PW", tidewell: "TW" };
const NOTES = ["Subrogation being pursued.", "Adjuster report received.", "Counsel assigned.", "Estimate revised.", "Prior reserve 5,000."];
const amount = () => (rnd() < 0.5 ? int(1, 400) * 25 : int(300, 48000));
const date = (y) => `${y}-${String(int(1, 12)).padStart(2, "0")}-${String(int(1, 28)).padStart(2, "0")}`;

const REVISED = { larkspur: [3, 28], quarry: [2, 17, 30], pinwheel: [4], tidewell: [6, 17] };
const tests = [];
for (const kind of Object.keys(INSURERS)) {
  for (let i = 0; i < COUNT[kind]; i++) {
    const year = int(2021, 2026);
    const terms = rnd() < 0.2 ? [year - 1, year] : [year];
    const n = i % 12 === 11 ? 0 : int(2, 7);
    const claims = [];
    for (let k = 0; k < n; k++) {
      const status = pick(["open", "closed", "closed", "reopened"]);
      const paid = rnd() < 0.15 ? 0 : amount();
      const reserve = status === "closed" ? 0 : amount();
      const extra = {};
      if (kind === "tidewell" && rnd() < 0.8) extra.expense = int(2, 90) * 25;
      if ((kind === "pinwheel" || kind === "tidewell") && paid > 600 && rnd() < 0.25) extra.recovery = int(1, Math.floor(paid / 100) - 1) * 50;
      if (rnd() < 0.2) extra.note = pick(NOTES);
      claims.push(c(`${PREFIX[kind]}-${int(10, 99)}${String(k + 1).padStart(2, "0")}`, date(pick(terms)), status, pick(CAUSES), paid, reserve, extra));
    }
    if (REVISED[kind].includes(i)) {
      const x = claims.find((y) => y.status !== "closed") ?? Object.assign(claims[0], { status: "open", reserve: amount() });
      x.revised = amount();
    }
    claims.sort((a, b) => a.date.localeCompare(b.date));
    tests.push(page(`t-${kind}-${String(i + 1).padStart(2, "0")}`, kind, `${Math.max(...terms) + 1}-${String(int(1, 12)).padStart(2, "0")}-${String(int(1, 28)).padStart(2, "0")}`, terms, claims));
  }
}

writeFileSync(new URL("./pages.json", import.meta.url), JSON.stringify({ client: "a made-up wholesale bakery", packet, tests }, null, 1) + "\n");
