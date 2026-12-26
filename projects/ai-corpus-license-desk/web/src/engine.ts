export const USES = ["research", "rag", "training", "resale"] as const;
export type Use = (typeof USES)[number];
export const AGREEMENTS = ["transfer-ai", "transfer", "license", "missing", "none"] as const;
export type Agreement = (typeof AGREEMENTS)[number];
export const ACCESS = ["subscription", "cc-by", "cc-by-nc-nd", "public-domain"] as const;
export type Access = (typeof ACCESS)[number];
export type Held = "yes" | "ask" | "no";
export type Status = Held | "free";

export interface Lot {
  id: string;
  collection: string;
  years: string;
  articles: number;
  agreement: Agreement;
  access: Access;
  partner: string;
  partnerShare: number;
  partnerConsent: boolean;
  thirdPartyFigures: boolean;
  subscriptionRevenue: number;
}

export interface Terms {
  scope: Record<string, Use[]>;
  /** Blocks delivered only after the missing permission is in hand. */
  clear: string[];
  fee: number;
  years: number;
  commercial: boolean;
  exclusive: boolean;
  anyModel: boolean;
  keepCopy: boolean;
  bulk: boolean;
  audit: boolean;
  namedHosts: boolean;
  usageReports: boolean;
  corrections: boolean;
  credit: boolean;
  figures: boolean;
}

export interface Cost {
  flat: number;
  perArticle: number;
  weeks: number;
}

export interface HouseRules {
  matrix: Record<Agreement, Record<Use, Held>>;
  rates: Record<Use | "delivery", number>;
  uplift: { anyModel: number; keepCopy: number; exclusive: number; figures: number };
  loss: { research: number; training: number; ragLinked: number; ragOpen: number; resale: number };
  clearance: Record<Agreement, Cost>;
  partner: Cost;
  keepYears: number;
  setup: number;
  minNet: number;
  minKept: number;
  require: {
    nonExclusive: boolean;
    namedModel: boolean;
    deleteCopy: boolean;
    secureCopy: boolean;
    usageReports: boolean;
    corrections: boolean;
  };
}

export const USE_LABEL: Record<Use, string> = {
  research: "Internal research",
  rag: "RAG access",
  training: "Model training",
  resale: "Resale downstream",
};
export const AGREEMENT_LABEL: Record<Agreement, string> = {
  "transfer-ai": "Copyright transfer, names machine use",
  transfer: "Copyright transfer, silent on machine use",
  license: "License to publish, authors keep copyright",
  missing: "No signed agreement on file",
  none: "None (no copyright to transfer)",
};
export const ACCESS_LABEL: Record<Access, string> = {
  subscription: "Subscription",
  "cc-by": "CC BY",
  "cc-by-nc-nd": "CC BY-NC-ND",
  "public-domain": "Public domain",
};

export const lotName = (l: Lot) => `${l.collection}, ${l.years}`;
export const usd = (n: number) => `${n < -0.5 ? "-" : ""}$${Math.abs(Math.round(n)).toLocaleString("en-US")}`;
const list = (xs: string[]) => (xs.length < 2 ? xs.join("") : `${xs.slice(0, -1).join(", ")} and ${xs[xs.length - 1]}`);
const useNames = (uses: Use[]) => list(uses.map((u) => USE_LABEL[u].replace(/^[MIR](?=[a-z])/, (c) => c.toLowerCase())));
const plural = (n: number, one: string) => `${n} ${one}${n === 1 ? "" : "s"}`;

export function cellStatus(lot: Lot, use: Use, commercial: boolean, rules: HouseRules): { status: Status; why: string } {
  if (lot.access === "public-domain") return { status: "free", why: "Public domain. The buyer needs no license, so you can charge for delivery only." };
  if (lot.access === "cc-by") return { status: "free", why: "CC BY already lets anyone use it, with credit. You can charge for delivery only." };
  if (lot.access === "cc-by-nc-nd" && !commercial && use === "research")
    return { status: "free", why: "CC BY-NC-ND already covers a non-commercial reader." };
  const held = rules.matrix[lot.agreement][use];
  const what = AGREEMENT_LABEL[lot.agreement];
  if (held === "no") return { status: "no", why: `${what}. Under your house rules you do not hold the right to grant ${useNames([use])}.` };
  const partner = lot.partner !== "" && !lot.partnerConsent;
  if (held === "ask" && partner) return { status: "ask", why: `${what}, and ${lot.partner} has not agreed. Clear both first.` };
  if (held === "ask") return { status: "ask", why: `${what}. Clear this right before you grant it.` };
  if (partner) return { status: "ask", why: `Co-published with ${lot.partner}, which has not agreed.` };
  return { status: "yes", why: `${what}. You hold this right.` };
}

/** What it takes to clear the asked-for uses of one block. */
export function clearanceOf(lot: Lot, uses: Use[], commercial: boolean, rules: HouseRules) {
  const asks = uses.filter((u) => cellStatus(lot, u, commercial, rules).status === "ask");
  let cost = 0;
  let weeks = 0;
  if (!asks.length) return { cost, weeks };
  const add = (c: Cost) => {
    cost += c.flat + c.perArticle * lot.articles;
    weeks = Math.max(weeks, c.weeks);
  };
  if (asks.some((u) => rules.matrix[lot.agreement][u] === "ask")) add(rules.clearance[lot.agreement]);
  if (lot.partner !== "" && !lot.partnerConsent) add(rules.partner);
  return { cost, weeks };
}

type Clauses = Omit<Terms, "scope" | "clear" | "fee">;

/** Rate-card price of one use of one block. A block that is open to all has one delivery price instead. */
function usePrice(lot: Lot, use: Use, t: Clauses, r: HouseRules, plain = false): number {
  let p = use === "training" ? r.rates.training * lot.articles : r.rates[use] * lot.articles * t.years;
  if (plain) return p;
  if (use === "training" && t.anyModel) p *= r.uplift.anyModel;
  return p * (t.keepCopy ? r.uplift.keepCopy : 1) * (t.exclusive ? r.uplift.exclusive : 1) * (t.figures ? r.uplift.figures : 1);
}

function splitUses(lot: Lot, uses: Use[], t: Clauses, r: HouseRules) {
  const by: Record<Status, Use[]> = { yes: [], ask: [], no: [], free: [] };
  for (const u of uses) by[cellStatus(lot, u, t.commercial, r).status].push(u);
  return by;
}

function lotCard(lot: Lot, uses: Use[], t: Clauses, r: HouseRules, plain = false): number {
  const by = splitUses(lot, uses, t, r);
  const paid = [...by.yes, ...by.ask, ...by.no].reduce((sum, u) => sum + usePrice(lot, u, t, r, plain), 0);
  return paid + (by.free.length ? r.rates.delivery * lot.articles * t.years : 0);
}

const inScope = (scope: Terms["scope"], lots: Lot[]) => lots.filter((l) => scope[l.id]?.length);

export function cardValue(t: Terms, lots: Lot[], r: HouseRules, plain = false): number {
  return inScope(t.scope, lots).reduce((sum, l) => sum + lotCard(l, t.scope[l.id], t, r, plain), 0);
}

/** Share of a block's yearly subscriptions lost, in percent: the largest of its uses, not their sum. */
function lossPercent(uses: Use[], t: Clauses, r: HouseRules): number {
  return Math.max(0, ...uses.map((u) => (u === "rag" ? (t.credit ? r.loss.ragLinked : r.loss.ragOpen) : r.loss[u])));
}

const riskYears = (t: Clauses, r: HouseRules) => (t.keepCopy ? Math.max(t.years, r.keepYears) : t.years);
const lotRisk = (lot: Lot, uses: Use[], t: Clauses, r: HouseRules) =>
  (lossPercent(uses, t, r) / 100) * lot.subscriptionRevenue * riskYears(t, r);

export interface Stop {
  id: string;
  title: string;
  why: string;
  fix?: { label: string; terms: Terms };
}

export interface Result {
  card: number;
  fee: number;
  notHeld: number;
  partnerPaid: number;
  clearing: number;
  atRisk: number;
  setup: number;
  shutOut: number;
  net: number;
  weeks: number;
  articles: number;
  breakEven: number | null;
  stops: Stop[];
}

const usesInScope = (t: Terms, lots: Lot[]) => new Set(inScope(t.scope, lots).flatMap((l) => t.scope[l.id]));

export function withCells(t: Terms, keep: (lot: string, use: Use) => boolean): Terms {
  const scope: Terms["scope"] = {};
  for (const [id, uses] of Object.entries(t.scope)) {
    const left = uses.filter((u) => keep(id, u));
    if (left.length) scope[id] = left;
  }
  return { ...t, scope, clear: t.clear.filter((id) => scope[id]) };
}

function findStops(t: Terms, lots: Lot[], r: HouseRules, card: number, net: number): Stop[] {
  const stops: Stop[] = [];
  const picked = inScope(t.scope, lots);
  if (!picked.length) return [{ id: "empty", title: "Nothing is left in the deal", why: "Put at least one block of articles back." }];
  const uses = usesInScope(t, lots);
  const answers = uses.has("rag") || uses.has("resale");
  const status = (l: Lot, u: Use) => cellStatus(l, u, t.commercial, r).status;
  const byId = new Map(lots.map((l) => [l.id, l]));
  const without = (bad: Status) => withCells(t, (id, u) => byId.has(id) && status(byId.get(id)!, u) !== bad || (bad === "ask" && t.clear.includes(id)));
  const lines = (bad: Status, skip: string[] = []) =>
    picked.filter((l) => !skip.includes(l.id)).flatMap((l) => {
      const hit = t.scope[l.id].filter((u) => status(l, u) === bad);
      return hit.length ? [`${lotName(l)} (${useNames(hit)})`] : [];
    });

  const no = lines("no");
  if (no.length) stops.push({ id: "not-ours", title: "You would sell rights you do not hold", why: `${no.join("; ")}.`, fix: { label: "Take these out", terms: without("no") } });
  const ask = lines("ask", t.clear);
  if (ask.length) stops.push({ id: "ask-first", title: "Someone has to agree first", why: `${ask.join("; ")}.`, fix: { label: "Take these out", terms: without("ask") } });
  const open = picked.filter((l) => t.scope[l.id].some((u) => status(l, u) === "free"));
  if (t.exclusive && (r.require.nonExclusive || open.length)) {
    const reasons = [
      ...(open.length ? [`${list(open.map(lotName))} ${open.length > 1 ? "are" : "is"} open to everyone, so nobody can promise a sole license.`] : []),
      ...(r.require.nonExclusive ? ["Your house rules allow no exclusive license."] : []),
    ];
    stops.push({ id: "exclusive", title: "Exclusive license", why: reasons.join(" "), fix: { label: "Make it non-exclusive", terms: { ...t, exclusive: false } } });
  }
  if (t.anyModel && uses.has("training") && r.require.namedModel)
    stops.push({ id: "any-model", title: "Training covers any future model", why: "Training cannot be undone. One fee would pay for each later model as well.", fix: { label: "Limit to one named model", terms: { ...t, anyModel: false } } });
  if (t.keepCopy && r.require.deleteCopy)
    stops.push({ id: "keep-copy", title: "The buyer keeps the articles after the term", why: "Without deletion the end date means nothing, and there is no reason to renew.", fix: { label: "Delete at the end", terms: { ...t, keepCopy: false } } });
  if (t.bulk && !(t.audit && t.namedHosts) && r.require.secureCopy) {
    const lacks = [...(t.audit ? [] : ["there is no right to audit"]), ...(t.namedHosts ? [] : ["outside hosts are not named"])];
    stops.push({ id: "no-audit", title: "A full copy leaves without controls", why: `A bulk delivery, but ${list(lacks)}. You could not find out where the articles went.`, fix: { label: "Add audit and named hosts", terms: { ...t, audit: true, namedHosts: true } } });
  }
  if (answers && !t.usageReports && r.require.usageReports)
    stops.push({ id: "no-usage", title: "Use is not measured", why: "RAG and resale are priced per year of use. Without reports you cannot price the renewal.", fix: { label: "Add usage reports", terms: { ...t, usageReports: true } } });
  if (answers && !t.corrections && r.require.corrections)
    stops.push({ id: "no-corrections", title: "Retractions would not reach the buyer", why: "Answers would keep citing retracted papers under your name.", fix: { label: "Add a retraction feed", terms: { ...t, corrections: true } } });
  const byLicense = picked.filter((l) => l.access === "cc-by" && t.scope[l.id].some((u) => u === "rag" || u === "resale"));
  if (byLicense.length && !t.credit)
    stops.push({ id: "no-credit", title: "Open access articles without credit", why: `CC BY requires credit to the authors: ${list(byLicense.map(lotName))}.`, fix: { label: "Require credit and links", terms: { ...t, credit: true } } });
  const figs = picked.filter((l) => l.thirdPartyFigures);
  if (t.figures && figs.length)
    stops.push({ id: "figures", title: "Figures that belong to others", why: `${list(figs.map(lotName))} ${figs.length > 1 ? "contain" : "contains"} figures reused by permission. That permission does not pass to the buyer.`, fix: { label: "Deliver text only", terms: { ...t, figures: false } } });
  if (t.fee < card - 0.5)
    stops.push({ id: "below-card", title: t.fee > 0 ? "The fee is below your rate card" : "No fee is stated", why: `These terms cost ${usd(card)} on your card. The fee is ${usd(t.fee)}.`, fix: { label: "Raise to the card", terms: { ...t, fee: roundUp(card) } } });
  if (net < r.minNet) {
    const linked: Terms = { ...t, credit: true };
    const saved = picked.reduce((sum, l) => sum + lotRisk(l, t.scope[l.id], t, r) - lotRisk(l, t.scope[l.id], linked, r), 0);
    // The credit rule for open articles already offers the same fix.
    const helps = saved > 0.5 && !stops.some((s) => s.id === "no-credit");
    stops.push({
      id: "below-minimum", title: "Too little is left for the society",
      why: `${usd(net)} is left after costs. Your minimum is ${usd(r.minNet)}.${helps ? ` Credit and links in the answers would keep ${usd(saved)} of subscriptions.` : ""}`,
      ...(helps ? { fix: { label: "Require credit and links", terms: linked } } : {}),
    });
  }
  return stops;
}

export function evaluate(t: Terms, lots: Lot[], r: HouseRules, otherOffers = 0): Result {
  const card = cardValue(t, lots, r);
  const rate = card > 0 ? t.fee / card : 0;
  let notHeld = 0, partnerPaid = 0, clearing = 0, atRisk = 0, weeks = 0, articles = 0;
  const picked = inScope(t.scope, lots);
  for (const l of picked) {
    const uses = t.scope[l.id];
    const by = splitUses(l, uses, t, r);
    const cleared = t.clear.includes(l.id);
    const lost = [...by.no, ...(cleared ? [] : by.ask)].reduce((s, u) => s + usePrice(l, u, t, r), 0);
    notHeld += lost * rate;
    if (l.partner !== "") partnerPaid += (lotCard(l, uses, t, r) - lost) * rate * (l.partnerShare / 100);
    if (cleared) {
      const c = clearanceOf(l, uses, t.commercial, r);
      clearing += c.cost;
      weeks = Math.max(weeks, c.weeks);
    }
    atRisk += lotRisk(l, uses, t, r);
    articles += l.articles;
  }
  const setup = picked.length ? r.setup : 0;
  const shutOut = t.exclusive && picked.length ? otherOffers : 0;
  const net = (card > 0 ? t.fee : 0) - notHeld - partnerPaid - clearing - atRisk - setup - shutOut;
  const room = net + atRisk - r.minNet;
  return {
    card, fee: t.fee, notHeld, partnerPaid, clearing, atRisk, setup, shutOut, net, weeks, articles,
    breakEven: atRisk > 0 && room > 0 ? room / atRisk : null,
    stops: findStops(t, lots, r, card, net),
  };
}

const roundUp = (n: number) => Math.ceil(n / 1000 - 1e-6) * 1000;

/** How far the buyer pays over the rate card for what it asked. An offer under the card is lifted to the card. */
export function buyerRate(asked: Terms, lots: Lot[], r: HouseRules): number {
  const card = cardValue(asked, lots, r);
  return card > 0 ? Math.max(1, asked.fee / card) : 1;
}

export function counterFee(asked: Terms, counter: Terms, lots: Lot[], r: HouseRules): number {
  return roundUp(cardValue(counter, lots, r) * buyerRate(asked, lots, r));
}

export interface Counter {
  terms: Terms;
  result: Result;
  kept: number;
}

/** Share of the request, at plain rate-card prices, that a counter still grants, in percent. */
export function keptShare(asked: Terms, counter: Terms, lots: Lot[], r: HouseRules): number {
  const all = cardValue(asked, lots, r, true);
  return all > 0 ? (cardValue({ ...counter, years: asked.years }, lots, r, true) / all) * 100 : 0;
}

/**
 * The counter-offer that leaves most for the society, breaks no rule and needs no more than `maxWeeks` of clearance.
 * With the clauses fixed, each block's money depends on that block alone, so the best subset of uses can be
 * chosen block by block. That makes the search exact: engine.test.ts compares it with trying every combination.
 */
export function solve(asked: Terms, lots: Lot[], r: HouseRules, maxWeeks: number, otherOffers = 0): Counter | null {
  const rate = buyerRate(asked, lots, r);
  const wide = (["exclusive", "anyModel", "keepCopy", "figures"] as const).filter((k) => asked[k]);
  const missing = (["audit", "usageReports", "corrections", "credit"] as const).filter((k) =>
    k === "audit" ? !(asked.audit && asked.namedHosts) : !asked[k]);
  const levers = wide.length + missing.length;
  let best: { net: number; changes: number; terms: Terms } | null = null;

  for (let mask = 0; mask < 1 << levers; mask++) {
    const t: Terms = { ...asked, scope: {}, clear: [] };
    let changes = 0;
    wide.forEach((k, i) => { if (mask & (1 << i)) { t[k] = false; changes++; } });
    missing.forEach((k, i) => {
      if (!(mask & (1 << (wide.length + i)))) return;
      t[k] = true;
      if (k === "audit") t.namedHosts = true;
      changes++;
    });
    if (t.keepCopy && r.require.deleteCopy) continue;
    if (t.exclusive && r.require.nonExclusive) continue;
    if (t.bulk && !(t.audit && t.namedHosts) && r.require.secureCopy) continue;

    let sum = 0;
    for (const l of inScope(asked.scope, lots)) {
      if (t.figures && l.thirdPartyFigures) continue;
      const uses = asked.scope[l.id].filter((u) => {
        const s = cellStatus(l, u, t.commercial, r).status;
        if (s === "no" || (s === "free" && t.exclusive)) return false;
        if (u === "training") return !(t.anyModel && r.require.namedModel);
        if (u === "research") return true;
        return (t.usageReports || !r.require.usageReports) && (t.corrections || !r.require.corrections) && (t.credit || l.access !== "cc-by");
      });
      let top = { gain: 1e-6, uses: [] as Use[], clear: false };
      for (let m = 1; m < 1 << uses.length; m++) {
        const pick = uses.filter((_, i) => m & (1 << i));
        const c = clearanceOf(l, pick, t.commercial, r);
        if (c.weeks > maxWeeks) continue;
        const share = l.partner !== "" ? 1 - l.partnerShare / 100 : 1;
        const gain = lotCard(l, pick, t, r) * rate * share - c.cost - lotRisk(l, pick, t, r);
        if (gain > top.gain + 1e-6 || (Math.abs(gain - top.gain) <= 1e-6 && pick.length > top.uses.length))
          top = { gain, uses: pick, clear: pick.some((u) => cellStatus(l, u, t.commercial, r).status === "ask") };
      }
      if (!top.uses.length) continue;
      sum += top.gain;
      t.scope[l.id] = top.uses;
      if (top.clear) t.clear.push(l.id);
    }
    if (!Object.keys(t.scope).length) continue;
    const net = sum - r.setup - (t.exclusive ? otherOffers : 0);
    if (!best || net > best.net + 1e-6 || (net > best.net - 1e-6 && changes < best.changes)) best = { net, changes, terms: t };
  }
  if (!best) return null;
  const terms = { ...best.terms, fee: roundUp(cardValue(best.terms, lots, r) * rate) };
  return { terms, result: evaluate(terms, lots, r, otherOffers), kept: keptShare(asked, terms, lots, r) };
}

export interface Decision {
  verdict: "sign" | "counter" | "decline";
  reason: string;
  offer: Result;
  counter: Counter | null;
  /** What the other offers would leave, charged to this one if it is exclusive. */
  others: number;
}

export function decide(asked: Terms, lots: Lot[], r: HouseRules, deadlineWeeks: number, otherOffers = 0): Decision {
  const offer = evaluate(asked, lots, r, otherOffers);
  const counter = solve(asked, lots, r, deadlineWeeks, otherOffers);
  if (!offer.stops.length)
    return { verdict: "sign", reason: "The offer breaks none of your rules and pays more than your minimum.", offer, counter, others: otherOffers };
  if (!counter)
    return { verdict: "decline", reason: "No part of the request can be granted in time and still pay for itself.", offer, counter, others: otherOffers };
  if (counter.result.net < r.minNet)
    return { verdict: "decline", reason: `Even the best counter leaves ${usd(counter.result.net)}. Your minimum is ${usd(r.minNet)}.`, offer, counter, others: otherOffers };
  if (counter.kept < r.minKept)
    return { verdict: "decline", reason: `The best counter grants only ${counter.kept.toFixed(0)}% of what the buyer asked for. Your rules say stop under ${r.minKept}%. Invite a new, smaller offer instead.`, offer, counter, others: otherOffers };
  return {
    verdict: "counter",
    reason: `The draft breaks ${plural(offer.stops.length, "rule")}. A counter that breaks none leaves ${usd(counter.result.net)}.`,
    offer, counter, others: otherOffers,
  };
}

export interface Change {
  what: string;
  why: string;
}

const CLAUSE_CHANGES: [keyof Clauses, boolean, string, string][] = [
  ["exclusive", false, "Non-exclusive", "Other buyers stay possible, and open articles cannot be promised to one buyer."],
  ["anyModel", false, "Training for one named model", "A later model needs a new fee."],
  ["keepCopy", false, "Articles deleted when the term ends", "The buyer has to renew to keep using them."],
  ["figures", false, "Text only, no figures", "Some figures belong to others and cannot be passed on."],
  ["audit", true, "Yearly right to audit", "You can check where the full copy is and who uses it."],
  ["namedHosts", true, "Outside hosts named in the contract", "You know each company that stores the articles."],
  ["usageReports", true, "Usage reports", "They give you the numbers to price the renewal."],
  ["corrections", true, "Retraction feed applied by the buyer", "Withdrawn papers leave the answers."],
];

/** Each difference between the offer and a counter, with the reason. Money reasons come from putting the cut use back and running the sums again. */
export function explainChanges(asked: Terms, counter: Terms, lots: Lot[], r: HouseRules, maxWeeks: number): Change[] {
  const out: Change[] = [];
  const now = evaluate(counter, lots, r);
  for (const l of inScope(asked.scope, lots)) {
    const kept = counter.scope[l.id] ?? [];
    const groups = new Map<string, Use[]>();
    for (const u of asked.scope[l.id].filter((x) => !kept.includes(x))) {
      const { status } = cellStatus(l, u, asked.commercial, r);
      const back: Terms = { ...counter, scope: { ...counter.scope, [l.id]: [...kept, u] }, clear: status === "ask" ? [...new Set([...counter.clear, l.id])] : counter.clear };
      let why: string;
      if (status === "no") why = `Not ours to grant. ${AGREEMENT_LABEL[l.agreement]}.`;
      else {
        const { cost, weeks } = clearanceOf(l, [...kept, u], asked.commercial, r);
        back.fee = cardValue(back, lots, r) * buyerRate(asked, lots, r);
        const then = evaluate(back, lots, r);
        const base = cardValue(counter, lots, r) * buyerRate(asked, lots, r);
        const parts = [`it would add ${usd(back.fee - base)} to the fee`];
        if (cost - (counter.clear.includes(l.id) ? clearanceOf(l, kept, asked.commercial, r).cost : 0) > 0) parts.push(`cost ${usd(cost)} to clear`);
        if (then.partnerPaid - now.partnerPaid > 0.5) parts.push(`send ${usd(then.partnerPaid - now.partnerPaid)} of it to the partner`);
        if (then.atRisk - now.atRisk > 0.5) parts.push(`put ${usd(then.atRisk - now.atRisk)} more subscriptions at risk`);
        why = status === "ask" && weeks > maxWeeks
          ? `Clearing it takes ${weeks} weeks, and this route allows ${maxWeeks}. ${parts[0].replace(/^it/, "It")}${cost ? ` and cost ${usd(cost)} to clear` : ""}.`
          : `Put back, ${list(parts)}.`;
      }
      groups.set(why, [...(groups.get(why) ?? []), u]);
    }
    for (const [why, uses] of groups) out.push({ what: `Take out ${lotName(l)}: ${useNames(uses)}`, why });
    for (const u of kept) if (!asked.scope[l.id].includes(u)) out.push({ what: `Add ${lotName(l)}: ${useNames([u])}`, why: "Added by you." });
    if (counter.clear.includes(l.id) && kept.length) {
      const c = clearanceOf(l, kept, asked.commercial, r);
      if (c.weeks) out.push({ what: `Deliver ${lotName(l)} later`, why: `Only once permission is in hand: up to ${c.weeks} weeks and ${usd(c.cost)}.` });
    }
  }
  for (const [key, safe, what, why] of CLAUSE_CHANGES) if (asked[key] !== safe && counter[key] === safe) out.push({ what, why });
  if (!asked.credit && counter.credit)
    out.push({ what: "Credit and a link to the article in each answer", why: `Your rules put the loss at ${r.loss.ragLinked}% of subscriptions a year with links, against ${r.loss.ragOpen}% without.` });
  if (counter.years !== asked.years) out.push({ what: `Term of ${plural(counter.years, "year")} instead of ${asked.years}`, why: "Changed by you." });
  if (counter.fee !== asked.fee) {
    const rate = cardValue(asked, lots, r) > 0 ? asked.fee / cardValue(asked, lots, r) : 0;
    const repriced = counter.fee === counterFee(asked, counter, lots, r);
    out.push({
      what: `Fee ${usd(counter.fee)} instead of ${usd(asked.fee)}`,
      why: !repriced ? "Set by you." : rate >= 1
        ? `Same price level: the buyer offered ${rate.toFixed(2)} times your rate card, and still does.`
        : `The offer was ${rate.toFixed(2)} times your rate card. The counter asks for the card.`,
    });
  }
  return out;
}
