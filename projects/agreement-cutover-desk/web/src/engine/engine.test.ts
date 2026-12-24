import { describe, expect, it } from "vitest";
import { loadFiles } from "./files";
import { EMPTY_POD, runImport, type Pod } from "./importer";
import { addUnitCode, readFiles, setSite, type Data, type FileName } from "./parse";
import { DEFAULTS, plan, roomIf, split, type Choices, type Plan } from "./plan";
import { prove } from "./proof";
import { SAMPLE } from "./samples";

type Files = Record<FileName, string>;

function data(files: Partial<Files> = {}): Data {
  const read = readFiles({ ...SAMPLE, ...files });
  expect(read.problems).toEqual([]);
  return read.data!;
}
const choose = (c: Partial<Choices> = {}): Choices => ({ ...DEFAULTS, ...c });
const deal = (p: Plan, id: string) => p.deals.find((d) => d.id === id)!;
const usd = (n: number) => Math.round(n * 100);
const accepted = (p: Plan) => Object.fromEntries(p.deals.flatMap((d) => d.questions.map((q) => [q.key, q.proposal])));
const HEAD = {
  contracts: "contract_no,party_no,party_name,title,intent,status,start_date,end_date,currency,base_amount,changed_clauses\n",
  agreements: "agreement_no,type,party_no,title,start_date,end_date,currency,amount_limit,released_amount,contract_ref\n",
  orders: "order_no,line,party_no,agreement_no,agreement_line,item,uom,price,ordered,received,billed\n",
  contractLines: "contract_no,line,item,uom,price\n",
  agreementLines: "agreement_no,line,item,uom,price\n",
  amendments: "contract_no,amendment_no,status,signed_on,amount_change,new_end_date\n",
};
const EMPTY = { contracts: HEAD.contracts, agreements: HEAD.agreements, open_orders: HEAD.orders,
  contract_lines: HEAD.contractLines, agreement_lines: HEAD.agreementLines, amendments: HEAD.amendments };

describe("the amount an agreement is loaded with", () => {
  const p = plan(data(), choose());

  it("is what is left to spend plus the open orders that will draw on it again", () => {
    // 600,000 + 150,000 signed - 540,000 released = 210,000. Open: 1,000 x 12.40 + 300 x 36.00 = 23,200.
    const d = deal(p, "C-1007");
    expect(d.cap).toBe(usd(750000));
    expect(d.room).toBe(usd(210000));
    expect(d.legs[0].limit).toBe(usd(233200));
  });

  it("leaves goods received and not yet invoiced in the old system", () => {
    // 400 ordered, 250 received, 200 billed at 95: 150 move (14,250), 50 stay to be invoiced (4,750).
    const d = deal(p, "C-1042");
    expect(d.open).toBe(usd(14250));
    expect(d.toInvoice).toBe(usd(4750));
    expect(d.legs[0].limit).toBe(usd(490000 + 14250));
  });

  it("does not add the open orders when they are finished in the old system", () => {
    const d = deal(plan(data(), choose({ orders: "finish" })), "C-1007");
    expect(d.legs[0].limit).toBe(usd(210000));
    expect(d.room).toBe(usd(210000));
  });

  it("shares one signed amount between two agreements by the room each has", () => {
    // Signed 600,000, released 300,000 + 100,000: 200,000 left. Old rooms 300,000 and 500,000, so 75,000 and 125,000.
    const d = deal(p, "C-1019");
    expect(d.legs.map((l) => l.room)).toEqual([usd(75000), usd(125000)]);
    expect(d.legs[0].limit).toBe(usd(75000 + 16500));
  });

  it("shares without losing a cent", () => {
    expect(split(100, [1, 1, 1])).toEqual([33, 33, 34]);
    expect(split(100, [0, 0])).toEqual([100, 0]);
    expect(split(50, [-20, 70])).toEqual([0, 50]);
  });
});

describe("one deal, one document that holds the money", () => {
  it("adds up what the raw extracts would let buyers spend, and why", () => {
    const { totals } = plan(data(), choose());
    // Contracts 3,350,000 + agreements 4,100,000 - open orders in full 256,500.
    expect(totals.asExtracted).toBe(usd(7193500));
    expect(totals.room).toBe(usd(1939000));
    expect(totals.twice).toBe(usd(3550000));
    expect(totals.spent).toBe(usd(1704500));
    expect(totals.asExtracted - totals.room).toBe(usd(5254500));
    expect(totals.asExtracted - totals.twice - totals.spent).toBe(totals.room);
  });

  it("shows every part of that sum, deal by deal", () => {
    const p = plan(data(), choose());
    expect(p.totals).toMatchObject({ limits: usd(7450000), ordersInFull: usd(256500) });
    // Signed 750,000 + old 600,000; orders 1,000 x 12.40 + 500 x 36.00 = 30,400; 540,000 released - 30,400 = 509,600.
    const d = deal(p, "C-1007");
    expect(d).toMatchObject({ limits: usd(1350000), ordersInFull: usd(30400), twice: usd(600000), spent: usd(509600), room: usd(210000) });
    for (const x of p.deals) expect(x.limits - x.ordersInFull - x.twice - x.spent).toBe(x.room);
    // An ended contract and a customer contract are not part of it.
    expect([deal(p, "C-0988").limits, deal(p, "C-1050").limits]).toEqual([0, 0]);
  });

  it("warns when an agreement names a contract signed with another supplier", () => {
    const notes = (text: string) => deal(plan(data({ agreements: text }), choose()), "C-1012").notes.join();
    expect(notes(SAMPLE.agreements.replace("BLANKET,V-1002", "BLANKET,V-1003"))).toContain("50130 is with Pinmoor Packaging");
    expect(notes(SAMPLE.agreements)).toBe("");
  });

  it("proposes a match when the tax number, dates and items agree, and asks a person", () => {
    const q = deal(plan(data(), choose()), "C-1042").questions[0];
    expect(q.key).toBe("match:C-1042|50217");
    expect(q.proposal).toBe("same");
    expect(q.answer).toBeUndefined();
  });

  it("proposes two deals when the supplier and amount agree but the items do not", () => {
    const p = plan(data(), choose());
    const q = p.deals.flatMap((d) => d.questions).find((x) => x.key === "match:C-1066|50230")!;
    expect(q.proposal).toBe("two");
    expect(deal(p, "C-1066").room).toBe(usd(300000));
    expect(deal(p, "50230").room).toBe(usd(220000));
  });

  it("calling one deal two deals gives buyers the whole contract again", () => {
    const p = plan(data(), choose({ answers: { "match:C-1042|50217": "two" } }));
    expect(p.totals.room).toBe(usd(1939000 + 800000));
  });

  it("shows what each answer would leave to spend before it is given", () => {
    const d = data(), c = choose(), key = "match:C-1042|50217";
    expect(roomIf(d, c, deal(plan(d, c), "C-1042"), key, "same")).toBe(usd(490000));
    expect(roomIf(d, c, deal(plan(d, c), "C-1042"), key, "two")).toBe(usd(1290000));
    expect(roomIf(d, c, deal(plan(d, c), "C-1066"), "match:C-1066|50230", "same")).toBe(usd(210000));
  });

  it("keeps customer contracts and contracts without money out of purchasing", () => {
    const p = plan(data(), choose());
    expect(deal(p, "C-1050")).toMatchObject({ kind: "sell", room: 0, legs: [] });
    expect(deal(p, "C-1031")).toMatchObject({ kind: "paper", room: 0, legs: [] });
    expect(deal(p, "C-1061").kind).toBe("skip");
  });
});

describe("signed paper against the old system", () => {
  it("ignores an amendment that is not signed, and counts it once it is", () => {
    expect(deal(plan(data(), choose()), "C-1007").cap).toBe(usd(750000));
    const p = plan(data(), choose({ signedNow: ["C-1007|2"] }));
    expect(deal(p, "C-1007")).toMatchObject({ cap: usd(850000), end: "2029-06-30" });
  });

  it("holds a deal whose releases already exceed the signed amount until the amendment is signed", () => {
    const d = deal(plan(data(), choose()), "C-1025");
    expect(d.overdrawn).toBe(usd(30000));
    expect(d.kind).toBe("held");
    const signed = deal(plan(data(), choose({ signedNow: ["C-1025|1"] })), "C-1025");
    // 490,000 signed - 430,000 released = 60,000, plus 6 visits at 4,500.
    expect(signed.kind).toBe("agreement");
    expect(signed.legs[0].limit).toBe(usd(87000));
  });

  it("allows the old limit but reports what is above the signature", () => {
    const d = deal(plan(data(), choose({ answers: { "value:C-1025": "old" } })), "C-1025");
    expect(d.aboveSigned).toBe(usd(50000));
    expect(d.room).toBe(usd(20000));
  });

  it("loads the signed price unless told otherwise", () => {
    const price = (c: Choices) => deal(plan(data(), c), "C-1007").legs[0].lines[1].price;
    expect(price(choose())).toBe(34.5);
    expect(price(choose({ answers: { "price:C-1007": "old" } }))).toBe(36);
  });

  it("an ended agreement gives no room, but its open order still moves", () => {
    const p = plan(data(), choose());
    expect(deal(p, "50090")).toMatchObject({ kind: "orders", room: 0, open: usd(5000) });
    expect(deal(p, "C-0988").kind).toBe("skip");
  });

  it("moving the cutover date changes what has ended", () => {
    const d = deal(plan(data(), choose({ cutover: "2028-01-15" })), "50199");
    expect(d).toMatchObject({ kind: "orders", room: 0 });
  });
});

function firstLoad(c: Partial<Choices> = {}, d = data()) {
  const p = plan(d, choose({ answers: accepted(plan(d, choose())), ...c }));
  return { d, p, ...runImport(loadFiles(p, d), d, EMPTY_POD) };
}

describe("test load", () => {
  it("rejects a document with its followers and lets the rest through", () => {
    const { results } = firstLoad();
    const rejected = results.filter((r) => r.status === "rejected").map((r) => [r.number, r.fix?.kind ?? null]);
    expect(rejected).toEqual([["50130", "unit"], ["50199", "site"], ["71015", null], ["71030", null], ["C-1012", null]]);
    expect(results.filter((r) => r.status === "loaded")).toHaveLength(19);
  });

  it("after the fix loads only what is missing, and a third run loads nothing", () => {
    const first = firstLoad();
    expect(prove(first.p, first.d, first.pod).ties).toBe(false);
    const fixed = data(setSite(addUnitCode(SAMPLE, "Drum", "DR"), "V-1008", "DEPOT"));
    const again = runImport(loadFiles(first.p, fixed), fixed, first.pod);
    const count = (s: string, r = again.results) => r.filter((x) => x.status === s).length;
    expect([count("loaded"), count("skipped"), count("rejected")]).toEqual([5, 19, 0]);
    const third = runImport(loadFiles(first.p, fixed), fixed, again.pod);
    expect(count("skipped", third.results)).toBe(24);
    expect(third.pod).toEqual(again.pod);
    const proof = prove(first.p, fixed, again.pod);
    expect(proof.ties).toBe(true);
    expect(proof.totals).toMatchObject({ room: usd(1939000), podRoom: usd(1939000), open: usd(195350), podOpen: usd(195350) });
    expect(proof.gate).toBe("exceptions");
  });

  it("rejects an order that does not fit under the agreement limit", () => {
    const { d, p } = firstLoad();
    const files = loadFiles(p, d);
    files.agreement_headers = files.agreement_headers.replace("233200.00", "20000.00");
    const r = runImport(files, d, EMPTY_POD).results;
    expect(r.find((x) => x.number === "71010")!.status).toBe("loaded");
    expect(r.find((x) => x.number === "71011")).toMatchObject({ status: "rejected" });
    expect(r.find((x) => x.number === "71011")!.reason).toContain("limit");
  });

  it("reads document numbers as data, not as object members", () => {
    const { d, p } = firstLoad({}, data({ ...EMPTY, open_orders: HEAD.orders + "constructor,1,V-1001,,,Bolt,EA,2.00,10,0,0\n" }));
    expect(runImport(loadFiles(p, d), d, EMPTY_POD).results[0]).toMatchObject({ number: "constructor", status: "loaded" });
  });

  it("the proof catches an agreement loaded with its full old limit", () => {
    const { d, p } = firstLoad();
    const files = loadFiles(p, d);
    files.agreement_headers = files.agreement_headers.replace("233200.00", "600000.00");
    const proof = prove(p, d, runImport(files, d, EMPTY_POD).pod);
    const row = proof.rows.find((r) => r.id === "C-1007")!;
    expect(row.podRoom - row.room).toBe(usd(600000 - 233200));
    expect(row.result).toBe("differs");
  });

  it("a purchasing document never shares its money with the contract record", () => {
    const { pod } = firstLoad();
    expect(pod.contracts["C-1007"]).toMatchObject({ amount: 0, agreements: ["50101"] });
    expect(pod.contracts["C-1050"].amount).toBe(usd(1200000));
  });

  it("says no-go while a decision is open", () => {
    const d = data();
    expect(prove(plan(d, choose()), d, EMPTY_POD).gate).toBe("no-go");
  });

  it("still ties when open orders stay behind, and when a blanket becomes a contract agreement", () => {
    const fixed = data(setSite(addUnitCode(SAMPLE, "Drum", "DR"), "V-1008", "DEPOT"));
    for (const c of [{ orders: "finish" as const }, { orders: "move" as const, answers: { ...accepted(plan(fixed, choose())), "doc:C-1042": "CPA" } }]) {
      const { p, pod } = firstLoad(c, fixed);
      expect(prove(p, fixed, pod).ties).toBe(true);
    }
  });
});

describe("the reader's own files", () => {
  const read = (f: Partial<Files>) => readFiles({ ...SAMPLE, ...f }).problems.map((p) => `${p.file} ${p.row}: ${p.message}`);

  it("names the file, the row and the reason", () => {
    expect(read({ agreements: "agreement_no,type\n1,BLANKET" })[0]).toContain("agreements 1: Missing column party_no");
    expect(read({ units: "" })[0]).toContain("units 1: The file is empty");
    const bad = SAMPLE.contracts.replace("600000,0", "lots,0").replace("2028-12-31", "2028-13-31");
    expect(read({ contracts: bad })).toEqual([
      "contracts 3: base_amount \"lots\" is not an amount", "contracts 4: end_date \"2028-13-31\" is not a date like 2027-03-31"]);
  });

  it("refuses duplicates, dangling references, mixed currencies and a released amount below its orders", () => {
    expect(read({ contracts: SAMPLE.contracts + "C-1007,V-1,X,Y,BUY,SIGNED,2024-01-01,2028-01-01,EUR,1,0\n" }).join())
      .toMatch(/C-1007 appears twice.*one currency at a time/);
    expect(read({ agreements: SAMPLE.agreements.replace("C-1007", "C-9999") }).join()).toContain("contract C-9999 is not in contracts");
    expect(read({ agreements: SAMPLE.agreements.replace("600000,540000", "600000,5000") }).join()).toContain("released_amount is less than");
  });

  it("cuts a very long value short in its message", () => {
    expect(read({ contracts: SAMPLE.contracts.replace("150000", "9".repeat(5000)) })[0].length).toBeLessThan(230);
  });

  it("refuses units that could never be mapped", () => {
    expect(read({ units: SAMPLE.units.trimEnd() + "\nDrum,\n" }).join()).toContain("Drum appears twice");
    expect(read({ open_orders: SAMPLE.open_orders.replace("installation,LOT", "installation,") }).join()).toContain("uom is empty");
    expect(read({ agreement_lines: SAMPLE.agreement_lines.replace(",DR,", ",D|R,") }).join()).toContain('uom "D|R" must not contain |');
  });

  it("refuses one number for two different documents, which would load only once", () => {
    const own = (ref: string) => SAMPLE.agreements.trimEnd() + `\nC-1066,CONTRACT,V-1009,Other,2025-01-01,2029-01-01,USD,5000,0,${ref}\n`;
    expect(read({ agreements: own("") }).join()).toContain("C-1066 is also the number of a contract");
    expect(read({ agreements: own("C-1066") })).toEqual([]);
    expect(read({ open_orders: SAMPLE.open_orders.replace("71040", "50101") }).join()).toContain("50101 is also the number of");
  });

  it("reads quotes, commas, a byte order mark, Windows line ends and thousands separators", () => {
    const text = "\ufeff" + HEAD.contracts.replace("\n", "\r\n") + 'K-1,P1,"Smith, ""Old"" Co",Deal,buy,signed,2026-01-01,2029-01-01,USD,"1,250.50",0\r\n';
    const d = data({ ...EMPTY, contracts: text });
    expect(d.contracts[0]).toMatchObject({ partyName: 'Smith, "Old" Co', amount: 125050, intent: "BUY" });
    expect(plan(d, choose()).deals[0]).toMatchObject({ kind: "agreement", room: 125050, legs: [{ docType: "CPA" }] });
  });

  it("takes files with headers only", () => {
    const d = data(EMPTY);
    const p = plan(d, choose());
    expect(p.deals).toEqual([]);
    expect(prove(p, d, EMPTY_POD).gate).toBe("no-go");
  });

  it("treats more received than ordered as nothing left to receive", () => {
    const d = data({ ...EMPTY, open_orders: HEAD.orders + "9,1,V-1001,,,Bolt,EA,2.00,10,12,12\n" });
    expect(plan(d, choose()).deals[0].open).toBe(0);
  });

  it("treats what is invoiced ahead of receipt as done, so it is not ordered again", () => {
    const d = data({ ...EMPTY, open_orders: HEAD.orders + "9,1,V-1001,,,Support,EA,100.00,10,2,6\n" });
    expect(plan(d, choose()).deals[0]).toMatchObject({ open: usd(400), toInvoice: 0 });
  });

  it("a supplier missing from the crosswalk is rejected with the file to fix", () => {
    const d = data({ suppliers: SAMPLE.suppliers.replace(/V-1001.*\n/, "") });
    const { results } = firstLoad({}, d);
    expect(results.find((r) => r.number === "50101")!.reason).toContain("suppliers");
  });
});

it("a random set of deals always ties after a clean load", () => {
  let seed = 7;
  const rnd = (n: number) => (seed = (seed * 48271) % 2147483647) % n;
  for (let round = 0; round < 40; round++) {
    const c = [HEAD.contracts], a = [HEAD.agreements], o = [HEAD.orders];
    for (let i = 0; i < 12; i++) {
      const legs = rnd(4), paper = rnd(3) > 0;
      if (paper) c.push(`C${i},V-1001,B,T,BUY,SIGNED,2024-01-01,2029-01-01,USD,${100000 + rnd(900000)}.${10 + rnd(90)},0\n`);
      for (let l = 0; l < legs; l++) {
        const ordered = 1 + rnd(50), received = rnd(ordered + 1), price = (1 + rnd(9999)) / 100;
        a.push(`A${i}${l},CONTRACT,V-1001,T,2024-01-01,2029-01-01,USD,${20000 + rnd(400000)},${5000 + rnd(300000)},${paper ? `C${i}` : ""}\n`);
        o.push(`P${i}${l},1,V-1001,A${i}${l},,Item,EA,${price},${ordered},${received},${rnd(received + 1)}\n`);
      }
    }
    const d = data({ ...EMPTY, contracts: c.join(""), agreements: a.join(""), open_orders: o.join("") });
    for (const orders of ["move", "finish"] as const) {
      const p = plan(d, choose({ orders }));
      expect(p.totals.asExtracted - p.totals.twice - p.totals.spent).toBe(p.totals.room);
      let pod: Pod = EMPTY_POD;
      const run = runImport(loadFiles(p, d), d, pod);
      pod = run.pod;
      expect(run.results.filter((r) => r.status === "rejected")).toEqual([]);
      expect(prove(p, d, pod).ties).toBe(true);
    }
  }
});

it("plans several thousand deals without stalling the screen", () => {
  const n = 4000, c = [HEAD.contracts], a = [HEAD.agreements];
  for (let i = 0; i < n; i++) {
    c.push(`C${i},S${i},B,T,BUY,SIGNED,2024-01-01,2029-01-01,USD,1000,0\n`);
    a.push(`A${i},CONTRACT,S${i},T,2024-01-01,2029-01-01,USD,1000,10,\n`);
  }
  const d = data({ ...EMPTY, contracts: c.join(""), agreements: a.join("") });
  const start = performance.now();
  expect(plan(d, choose()).undecided).toBe(n);
  expect(performance.now() - start).toBeLessThan(2000);
});
