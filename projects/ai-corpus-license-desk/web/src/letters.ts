import type { Offer } from "./data";
import { cellStatus, clearanceOf, decide, evaluate, explainChanges, keptShare, lotName, usd, USE_LABEL, USES, type HouseRules, type Lot, type Terms } from "./engine";

const weeks = (n: number) => `${n} week${n === 1 ? "" : "s"}`;
const years = (n: number) => `${n} year${n === 1 ? "" : "s"}`;
const uses = (t: Terms, id: string) => USES.filter((u) => t.scope[id]?.includes(u)).map((u) => USE_LABEL[u]).join(", ");
const picked = (t: Terms, lots: Lot[]) => lots.filter((l) => t.scope[l.id]?.length);

/** The page for the person who signs. Built from the sums on the screen, not by a model. */
export function brief(offer: Offer, counter: Terms | null, lots: Lot[], rules: HouseRules, otherOffers: number): string {
  const { asked, buyer, deadlineWeeks } = offer;
  const d = decide(asked, lots, rules, deadlineWeeks, otherOffers);
  const drafted = `As drafted: fee ${usd(asked.fee)}, left for the society ${usd(d.offer.net)}.`;
  if (!counter && d.verdict === "sign")
    return [`RECOMMENDATION: SIGN the ${buyer} offer.`, "", d.reason, drafted].join("\n");
  if (!counter)
    return [`RECOMMENDATION: DECLINE the ${buyer} offer.`, "", d.verdict === "decline" ? d.reason : "The draft breaks our rules and no counter was chosen.", drafted, "",
      "Why it cannot be signed:", ...d.offer.stops.map((s) => `- ${s.title}. ${s.why}`)].join("\n");
  const r = evaluate(counter, lots, rules, otherOffers);
  const kept = keptShare(asked, counter, lots, rules);
  const allowed = Math.max(deadlineWeeks, r.weeks);
  return [
    r.stops.length ? `NOT READY: the ${buyer} counter still breaks ${r.stops.length === 1 ? "a rule" : `${r.stops.length} rules`}.` :
      kept < rules.minKept ? `NOT ADVISED: this ${buyer} counter breaks no rule, but it grants only ${kept.toFixed(0)}% of the request. Our rules say stop under ${rules.minKept}%.` :
        `RECOMMENDATION: COUNTER the ${buyer} offer.`,
    ...r.stops.map((s) => `- ${s.title}. ${s.why}`), "",
    drafted,
    `Our counter: fee ${usd(counter.fee)} over ${years(counter.years)}, left for the society ${usd(r.net)}. It grants ${kept.toFixed(0)}% of the request.`, "",
    "How the money breaks down:",
    `- Paid for rights we do not hold: ${usd(r.notHeld)}`, `- To partners: ${usd(r.partnerPaid)}`, `- Clearing permissions: ${usd(r.clearing)}`,
    `- Subscriptions at risk (our estimate): ${usd(r.atRisk)}`, `- Set-up: ${usd(r.setup)}`,
    ...(r.shutOut ? [`- Other offers shut out: ${usd(r.shutOut)}`] : []), "",
    "What we change, and why:", ...explainChanges(asked, counter, lots, rules, allowed).map((c) => `- ${c.what}. ${c.why}`), "",
    r.weeks ? `Permissions still to clear: up to ${weeks(r.weeks)}. The buyer's deadline is ${weeks(deadlineWeeks)}.` : "Nothing has to be cleared first.",
    ...(r.breakEven !== null && r.breakEven >= 1 ? [`This still leaves our minimum of ${usd(rules.minNet)} until the subscription loss is ${r.breakEven.toFixed(1)} times our estimate.`] : []),
  ].join("\n");
}

/** The letter to the buyer. It leaves out costs, estimates and limits, which are for the inside only. */
export function reply(offer: Offer, counter: Terms | null, lots: Lot[], rules: HouseRules, otherOffers = 0): string {
  const { asked, buyer, deadlineWeeks } = offer;
  const open = `To ${buyer},\n\nThank you for your offer.`;
  const d = decide(asked, lots, rules, deadlineWeeks, otherOffers);
  if (!counter && d.verdict === "sign")
    return `${open} We accept it: ${usd(asked.fee)} over ${years(asked.years)}, on the terms in your letter. We will send the contract.`;
  if (!counter)
    return `${open} We cannot license these articles for the uses you ask for. ${d.offer.stops.some((s) => s.id === "not-ours") ? "Some of the rights are not ours to grant. " : ""}We would be glad to look at a smaller request.`;
  const lines = picked(counter, lots).map((l) => {
    const later = counter.clear.includes(l.id) ? clearanceOf(l, counter.scope[l.id], asked.commercial, rules).weeks : 0;
    const free = counter.scope[l.id].every((u) => cellStatus(l, u, asked.commercial, rules).status === "free");
    return `- ${lotName(l)}: ${uses(counter, l.id)}${free ? " (openly licensed; delivery only)" : ""}${later ? ` (after permission is cleared, up to ${weeks(later)})` : ""}`;
  });
  const training = picked(counter, lots).some((l) => counter.scope[l.id].includes("training"));
  const terms = [
    counter.exclusive ? "The license is exclusive." : "The license is non-exclusive.",
    ...(training ? [counter.anyModel ? "Training covers your present and later models." : "Training covers one named model. A later model needs a new agreement."] : []),
    counter.keepCopy ? "You may keep the articles after the term." : "You delete all copies of the articles when the term ends.",
    ...(counter.audit ? ["We may audit your use once a year."] : []),
    ...(counter.namedHosts ? ["The contract names each outside company that stores the articles."] : []),
    ...(counter.usageReports ? ["You send us usage reports."] : []),
    ...(counter.corrections ? ["You apply our feed of retractions and corrections."] : []),
    ...(counter.credit ? ["Answers built on an article credit it and link to it."] : []),
    ...(counter.figures ? [] : ["We deliver text without figures."]),
  ];
  return [
    `${open} We cannot accept it as drafted. We can offer this instead:`, "",
    `Fee: ${usd(counter.fee)} in total, for ${years(counter.years)}.`, "", "Articles and uses:", ...lines, "", "Terms:", ...terms.map((t) => `- ${t}`), "",
    "Articles and uses not listed are not part of this offer.",
  ].join("\n");
}
