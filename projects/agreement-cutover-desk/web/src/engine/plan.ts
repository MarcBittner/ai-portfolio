import {
  openValue, uninvoicedValue, worth, type Agreement, type Contract, type Data, type Line, type OrderLine,
} from "./parse";

export type Choices = {
  cutover: string;
  orders: "move" | "finish";
  /** Question key to the option a person chose. */
  answers: Record<string, string>;
  /** Amendments recorded as signed on this desk, as "contract|amendment". */
  signedNow: string[];
};
export const DEFAULTS: Choices = { cutover: "2027-03-01", orders: "move", answers: {}, signedNow: [] };

export type Question = {
  key: string; title: string; facts: string[]; proposal: string; answer?: string;
  options: { value: string; label: string; effect?: string }[];
};
export type DocType = "BPA" | "CPA";
export type Leg = {
  number: string; party: string; title: string; docType: DocType; lines: Line[]; orders: OrderLine[];
  room: number; open: number; limit: number;
};
/** agreement: loads a purchasing agreement. orders: only open orders load. paper and sell: only the contract record loads. */
export type Kind = "agreement" | "orders" | "paper" | "sell" | "held" | "skip";
export type Deal = {
  id: string; title: string; party: string; supplier: string; kind: Kind; why: string;
  contract?: Contract; agreements: Agreement[]; orders: OrderLine[]; legs: Leg[]; loadsContract: boolean;
  signed: number | null; oldLimit: number; cap: number; released: number; room: number; overdrawn: number;
  open: number; stays: number; toInvoice: number; aboveSigned: number; end: string;
  /** Signed amount plus old limits, and the open orders on them in full. Zero when the deal is not in force or not a purchase. */
  limits: number; ordersInFull: number; asExtracted: number; twice: number; spent: number;
  questions: Question[]; notes: string[]; terms: string; docChoice: boolean;
};
export type Plan = { deals: Deal[]; undecided: number; choices: Choices;
  totals: { limits: number; ordersInFull: number; asExtracted: number; room: number; twice: number; spent: number; open: number; stays: number; toInvoice: number } };

const sum = (ns: number[]) => ns.reduce((a, b) => a + b, 0);

/** Shares an amount by weight, in whole cents; negative weights get nothing. */
export function split(amount: number, weights: number[]): number[] {
  const w = weights.map((x) => Math.max(x, 0));
  const total = sum(w);
  if (!total) return weights.map((_, i) => (i ? 0 : amount));
  const last = w.reduce((at, x, i) => (x > 0 ? i : at), 0);
  let left = amount;
  return w.map((x, i) => {
    if (i === last) return left;
    const part = Number((BigInt(amount) * BigInt(x)) / BigInt(total));
    left -= part;
    return part;
  });
}

const isSigned = (c: Contract, no: string, signedNow: string[]) =>
  c.amendments.some((a) => a.no === no && a.signed) || signedNow.includes(`${c.no}|${no}`);

export function signedAmount(c: Contract, signedNow: string[]) {
  return c.amount + sum(c.amendments.filter((a) => isSigned(c, a.no, signedNow)).map((a) => a.change));
}
function signedEnd(c: Contract, signedNow: string[]) {
  return c.amendments.filter((a) => a.newEnd && isSigned(c, a.no, signedNow)).at(-1)?.newEnd ?? c.end;
}
export const pendingAmendments = (c: Contract, signedNow: string[]) =>
  c.amendments.filter((a) => !isSigned(c, a.no, signedNow));

const item = (l: { item: string }) => l.item.trim().toLowerCase().replace(/\s+/g, " ");

function matchQuestion(c: Contract, a: Agreement, data: Data, choices: Choices, money: Money): Question | null {
  if (c.start > a.end || a.start > c.end) return null;
  const value = signedAmount(c, choices.signedNow);
  const close = Math.abs(value - a.limit) <= 0.1 * Math.max(value, a.limit);
  const items = new Set(c.lines.map(item));
  const shared = a.lines.filter((l) => items.has(item(l))).length;
  if (!close && !shared) return null;
  const known = c.lines.length > 0 && a.lines.length > 0;
  const smaller = Math.min(c.lines.length, a.lines.length);
  const key = `match:${c.no}|${a.no}`;
  return {
    key, title: `Are contract ${c.no} and agreement ${a.no} the same deal?`,
    facts: [
      c.party === a.party ? `Same supplier number, ${c.party}` : `Two supplier numbers, ${c.party} and ${a.party}, with one tax number`,
      `Signed for ${money(value)}, old agreement limit ${money(a.limit)}`,
      known ? `${shared} of ${smaller} priced items appear on both` : "One side has no priced items, so compare the documents by hand",
      "The agreement does not name a contract",
    ],
    // With nothing to compare, "same" is the safer guess: a wrong "two" lets buyers spend the amount twice.
    proposal: !known || shared * 2 >= smaller ? "same" : "two", answer: choices.answers[key],
    options: [{ value: "same", label: "Same deal, one amount" }, { value: "two", label: "Two deals, both amounts count" }],
  };
}

export type Money = (cents: number) => string;
export const moneyIn = (currency: string): Money => {
  let f: Intl.NumberFormat;
  try { f = new Intl.NumberFormat("en-US", { style: "currency", currency }); } catch { f = new Intl.NumberFormat("en-US", { minimumFractionDigits: 2 }); }
  return (cents) => f.format(cents / 100).replace(/\.00$/, "");
};

export function plan(data: Data, choices: Choices): Plan {
  const money = moneyIn(data.currency);
  const lapsedContract = (c: Contract) =>
    c.status === "TERMINATED" || c.status === "EXPIRED" || signedEnd(c, choices.signedNow) < choices.cutover;

  const byContract = new Map<string, Agreement[]>(data.contracts.map((c) => [c.no, []]));
  for (const a of data.agreements) if (a.contract) byContract.get(a.contract)!.push(a);
  const taxKey = (party: string) => data.suppliers.get(party)?.taxId || party;
  const loose = new Map<string, Set<Agreement>>();
  for (const a of data.agreements) {
    if (a.contract || a.end < choices.cutover) continue;
    const key = taxKey(a.party);
    loose.set(key, (loose.get(key) ?? new Set()).add(a));
  }
  const matches = new Map<string, Question[]>();
  for (const c of data.contracts) {
    if (c.intent !== "BUY" || c.status !== "SIGNED" || lapsedContract(c) || byContract.get(c.no)!.length) continue;
    if (!signedAmount(c, choices.signedNow)) continue;
    const candidates = loose.get(taxKey(c.party)) ?? new Set<Agreement>();
    for (const a of candidates) {
      const q = matchQuestion(c, a, data, choices, money);
      if (!q) continue;
      matches.set(c.no, [...(matches.get(c.no) ?? []), q]);
      if ((q.answer ?? q.proposal) === "same") { byContract.get(c.no)!.push(a); candidates.delete(a); }
    }
  }

  const ordersOf = new Map<string, OrderLine[]>();
  for (const o of data.orders) {
    const key = o.agreement ? `a:${o.agreement}` : `o:${o.order}`;
    ordersOf.set(key, [...(ordersOf.get(key) ?? []), o]);
  }
  const attached = new Set([...byContract.values()].flat());
  const deals = [
    ...data.contracts.map((c) => makeDeal(c, byContract.get(c.no)!, matches.get(c.no) ?? [])),
    ...data.agreements.filter((a) => !attached.has(a)).map((a) => makeDeal(undefined, [a], [])),
    ...[...ordersOf].filter(([k]) => k.startsWith("o:")).map(([, os]) => orderDeal(os)),
  ];

  function supplierName(party: string) { return data.suppliers.get(party)?.name ?? party; }

  function orderDeal(orders: OrderLine[]): Deal {
    const move = choices.orders === "move", value = sum(orders.map(openValue));
    const loads = move && value > 0;
    return {
      id: orders[0].order, title: orders.map((o) => o.item).join(", "), party: orders[0].party, supplier: supplierName(orders[0].party),
      kind: loads ? "orders" : "skip",
      why: loads ? "A one-time order with no agreement. It loads as a purchase order." : "Nothing of this order moves.",
      agreements: [], orders, legs: [], loadsContract: false, signed: null, oldLimit: 0, cap: 0, released: 0, room: 0, overdrawn: 0,
      open: loads ? value : 0, stays: loads ? 0 : value, toInvoice: sum(orders.map(uninvoicedValue)), aboveSigned: 0, end: "",
      limits: 0, ordersInFull: 0, asExtracted: 0, twice: 0, spent: 0, questions: [], notes: [], terms: "", docChoice: false,
    };
  }

  function makeDeal(contract: Contract | undefined, agreements: Agreement[], questions: Question[]): Deal {
    const id = contract?.no ?? agreements[0].no;
    const ask = (q: Omit<Question, "answer">) => {
      const answer = choices.answers[q.key];
      questions.push({ ...q, answer });
      return answer ?? q.proposal;
    };
    const orders = agreements.flatMap((a) => ordersOf.get(`a:${a.no}`) ?? []);
    const paper = contract?.status === "SIGNED" ? contract : undefined;
    const notes: string[] = [];
    const signed = paper && signedAmount(paper, choices.signedNow) > 0 ? signedAmount(paper, choices.signedNow) : null;
    const oldLimit = sum(agreements.map((a) => a.limit)), released = sum(agreements.map((a) => a.released));
    const end = contract && contract.status !== "DRAFT" ? signedEnd(contract, choices.signedNow)
      : agreements.length ? agreements.map((a) => a.end).sort().at(-1)! : contract!.end;
    const base = {
      id, title: contract?.title ?? agreements[0].title, party: contract?.party ?? agreements[0].party,
      supplier: contract?.partyName || supplierName(contract?.party ?? agreements[0].party), contract, agreements, orders, legs: [] as Leg[],
      loadsContract: false, signed, oldLimit, cap: 0, released, room: 0, overdrawn: 0, open: 0, stays: 0,
      toInvoice: sum(orders.map(uninvoicedValue)), aboveSigned: 0, end, limits: 0, ordersInFull: 0, asExtracted: 0, twice: 0, spent: 0, questions, notes,
      terms: !paper ? "" : paper.changedClauses
        ? `Signed document attached: ${paper.changedClauses} clause${paper.changedClauses > 1 ? "s differ" : " differs"} from the library`
        : "Built from the standard template: no clause was changed",
      docChoice: false,
    };
    const openAll = sum(orders.map(openValue));
    const moves = choices.orders === "move";

    if (contract?.intent === "SELL") {
      return contract.status === "SIGNED" && !lapsedContract(contract)
        ? { ...base, kind: "sell", loadsContract: true, why: "A customer contract. It loads as a sell contract and never reaches purchasing." }
        : { ...base, kind: "skip", why: "This customer contract is not in force at cutover." };
    }
    if (contract?.status === "DRAFT" && !agreements.length)
      return { ...base, kind: "skip", why: "Not signed. Finish it in authoring; a draft commits no money." };

    const lapsed = contract && contract.status !== "DRAFT" ? lapsedContract(contract) : end < choices.cutover;
    if (lapsed) {
      if (agreements.some((a) => a.end >= choices.cutover)) notes.push("The old system shows a later end date than the signed contract. The signed date is used.");
      const loads = moves && openAll > 0;
      return { ...base, kind: loads ? "orders" : "skip", open: loads ? openAll : 0, stays: loads ? 0 : openAll,
        why: loads ? "Ended before cutover. Its open orders still move, without an agreement; what was left to spend lapses."
          : "Ended before cutover. It stays in the archive." };
    }
    if (!agreements.length && signed === null)
      return { ...base, kind: "paper", loadsContract: true, why: "No money in this contract. It loads as a contract record only." };

    let cap = agreements.length ? oldLimit : signed!;
    if (signed !== null && agreements.length && signed !== oldLimit) {
      const amendments = paper!.amendments.filter((a) => isSigned(paper!, a.no, choices.signedNow));
      const pick = ask({
        key: `value:${id}`, title: "Which amount is right: the signed contract or the old agreement?", proposal: "signed",
        facts: [
          `Signed: ${money(signed)}${amendments.length ? `, with ${amendments.length} signed amendment${amendments.length > 1 ? "s" : ""}` : ""}`,
          agreements.length > 1
            ? `Old system: ${agreements.map((a) => `${a.no} ${money(a.limit)}`).join(" + ")} = ${money(oldLimit)}`
            : `Old agreement limit: ${money(oldLimit)}`,
          ...pendingAmendments(paper!, choices.signedNow).map((a) => `Amendment ${a.no} for ${money(a.change)} is not signed, so it does not count`),
        ],
        options: [{ value: "signed", label: "Signed amount" }, { value: "old", label: "Old agreement limit" }],
      });
      if (pick === "signed") cap = signed;
    }
    base.cap = cap;
    base.aboveSigned = signed === null ? 0 : Math.max(cap - signed, 0);
    const values = (signed ?? 0) + oldLimit;
    base.limits = values;
    base.ordersInFull = sum(orders.map((o) => worth(o.ordered, o.price)));
    base.asExtracted = values - base.ordersInFull;
    base.twice = values - cap;
    const finish = (d: Deal): Deal => ({ ...d, spent: d.asExtracted - d.twice - d.room });

    if (agreements.length && !paper) notes.push(contract ? "The contract it names is still a draft." : "No signed contract was found for this agreement.");

    for (const a of paper ? agreements.filter((x) => taxKey(x.party) !== taxKey(paper.party)) : [])
      notes.push(`Agreement ${a.no} is with ${supplierName(a.party)}, but the contract is with ${base.supplier}. Check which one is right.`);

    const signedPrice = new Map((paper?.lines ?? []).map((l) => [item(l), l]));
    const gaps = agreements.flatMap((a) => a.lines.flatMap((l) => {
      const s = signedPrice.get(item(l));
      if (s && s.uom !== l.uom) notes.push(`${l.item} is priced per ${s.uom} in the contract and per ${l.uom} on ${a.no}. Compare by hand.`);
      return s && s.uom === l.uom && s.price !== l.price ? [{ a, l, s }] : [];
    }));
    let useSigned = false;
    if (gaps.length) {
      useSigned = ask({
        key: `price:${id}`, title: "Which price should the new agreement carry?", proposal: "signed",
        facts: gaps.map(({ a, l, s }) => `${l.item}: signed ${money(worth(1, s.price))}, agreement ${a.no} says ${money(worth(1, l.price))} per ${l.uom}`)
          .concat("Orders already placed keep the price they were placed at"),
        options: [{ value: "signed", label: "Signed price" }, { value: "old", label: "Old agreement price" }],
      }) === "signed";
    }

    const over = Math.max(released - cap, 0);
    if (over) {
      const pick = ask({
        key: `over:${id}`, title: "More was ordered than was signed. What happens at cutover?", proposal: "hold",
        facts: [`Released ${money(released)}, allowed ${money(cap)}: ${money(over)} too much`,
          "Fusion refuses an order that does not fit under its agreement's limit",
          ...pendingAmendments(paper ?? { amendments: [] } as unknown as Contract, choices.signedNow)
            .map((a) => `Amendment ${a.no} for ${money(a.change)} would ${a.change >= over ? "cover it once signed" : "not cover it"}`)],
        options: [{ value: "hold", label: "Hold it in the old system", effect: `${money(openAll)} of open orders stay there` },
          { value: "orders", label: "Move its orders, no agreement", effect: moves ? `${money(openAll)} of open orders move` : "Open orders stay too, as set above" }],
      });
      const loads = pick === "orders";
      return finish({ ...base, overdrawn: over, kind: loads ? (moves && openAll ? "orders" : "paper") : "held", loadsContract: loads && !!paper,
        open: loads && moves ? openAll : 0, stays: loads && moves ? 0 : openAll,
        why: loads ? "Its open orders load as plain purchase orders. Nothing more can be ordered until the contract is amended."
          : "Held back. Nothing loads until the signed amount covers what was ordered." });
    }

    const room = cap - released;
    const rooms = agreements.length ? split(room, agreements.map((a) => a.limit - a.released)) : [room];
    const docChoice = agreements.length ? agreements.some((a) => a.lines.length > 0) : contract!.lines.length > 0;
    const asked = choices.answers[`doc:${id}`];
    const type = (lines: Line[]): DocType => (lines.length && asked !== "CPA" ? "BPA" : "CPA");
    const legs = (agreements.length ? agreements : [undefined]).map((a, i): Leg => {
      const own = a?.lines ?? contract!.lines;
      const lines = useSigned ? own.map((l) => {
        const s = signedPrice.get(item(l));
        return s && s.uom === l.uom ? { ...l, price: s.price } : l;
      }) : own;
      const mine = a ? ordersOf.get(`a:${a.no}`) ?? [] : [];
      const open = moves ? sum(mine.map(openValue)) : 0;
      return { number: a?.no ?? id, party: a?.party ?? contract!.party, title: a?.title ?? contract!.title,
        docType: type(own), lines: type(own) === "BPA" ? lines : [], orders: moves ? mine : [], room: rooms[i], open, limit: rooms[i] + open };
    }).filter((l) => l.limit > 0);
    const open = sum(legs.map((l) => l.open));
    const common = { ...base, legs, room, open, stays: openAll - open, loadsContract: !!paper };
    if (!legs.length)
      return finish({ ...common, kind: paper ? "paper" : "skip", why: "Fully used, with nothing left to move." });
    const first = legs[0].docType;
    return finish({ ...common, kind: "agreement", docChoice,
      why: (first === "BPA" ? "Priced items ordered again and again: a blanket purchase agreement holds the money."
        : docChoice ? "A contract purchase agreement holds the money. The negotiated prices do not load, so buyers type them on every order."
        : "An amount without priced items: a contract purchase agreement holds the money.")
        + (legs.length > 1 ? ` ${legs.length} agreements share one signed amount.` : "") });
  }

  const total = (k: "limits" | "ordersInFull" | "asExtracted" | "room" | "twice" | "spent" | "open" | "stays" | "toInvoice") => sum(deals.map((d) => d[k]));
  return {
    deals, choices, undecided: sum(deals.map((d) => d.questions.filter((q) => !q.answer).length)),
    totals: { limits: total("limits"), ordersInFull: total("ordersInFull"), asExtracted: total("asExtracted"), room: total("room"), twice: total("twice"), spent: total("spent"),
      open: total("open"), stays: total("stays"), toInvoice: total("toInvoice") },
  };
}

/** What buyers could still spend on the records of one deal if a question were answered this way. */
export function roomIf(data: Data, choices: Choices, deal: Deal, key: string, value: string): number {
  const other = key.startsWith("match:") ? key.split("|")[1] : "";
  const mine = new Set([deal.id, other, ...deal.agreements.map((a) => a.no)]);
  return sum(plan(data, { ...choices, answers: { ...choices.answers, [key]: value } }).deals
    .filter((d) => mine.has(d.id) || d.agreements.some((a) => mine.has(a.no))).map((d) => d.room));
}
