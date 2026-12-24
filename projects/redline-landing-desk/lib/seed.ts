import { numbers } from "./engine/numbering";
import { parseContract } from "./engine/parse";
import { bind } from "./engine/refs";
import type { Doc, DraftOp } from "./engine/types";

export const TITLE = "Document hosting services agreement";

export const FIRST_DRAFT = `This Agreement is made between the company that provides the hosting (the "Supplier") and the company that uses it (the "Customer").
1. Definitions
1.1 "Business Day" means a day other than a Saturday, a Sunday or a public holiday.
1.2 "Charges" means the sums payable under clause 4.
1.3 "Confidential Information" means information one party gives the other that is marked confidential or is plainly so.
1.4 "Customer Data" means every document and record the Customer keeps in the Services.
1.5 "Losses" means losses, damages, costs and expenses.
1.6 "Service Credit" means a reduction in the Charges given under clause 3.3.
1.7 "Services" means the document hosting described in clause 2.
1.8 "Term" means the period set by clause 7.1.
2. The Services
2.1 The Supplier shall provide the Services to the Customer during the Term.
2.2 The Supplier shall use reasonable skill and care in providing the Services.
3. Service levels
3.1 The Supplier shall keep the Services available for 99.5% of every calendar month.
3.2 If the Services fall below the level in clause 3.1, the Supplier shall report the cause to the Customer within five (5) Business Days.
3.3 For each full hour below that level the Customer receives a Service Credit of two per cent (2%) of the Charges for the month.
3.4 Service Credits are the Customer's only remedy for a failure to meet clause 3.1.
4. Charges and payment
4.1 The Supplier shall invoice the Charges monthly in arrears.
4.2 The Customer shall pay each invoice within thirty (30) days of receipt.
4.3 If the Customer disputes an invoice in good faith, it shall pay the undisputed part and give its reasons.
4.4 The Supplier may raise the Charges once a year by no more than three per cent (3%), on sixty (60) days' notice.
5. Confidentiality
5.1 Each party shall keep the other's Confidential Information secret and use it only to perform this Agreement.
5.2 Clause 5.1 does not apply to information that is public or that the law requires a party to disclose.
6. Liability
6.1 Nothing in this Agreement limits liability for fraud, or for death or injury caused by negligence.
6.2 Subject to clause 6.1, each party's liability in each year of the Term is limited to one hundred per cent (100%) of the Charges paid in that year.
6.3 Neither party is liable for indirect Losses.
6.4 The Supplier shall compensate the Customer for Losses caused by a breach of clause 5.
7. Term and termination
7.1 This Agreement starts when both parties have signed it and runs for thirty-six (36) months.
7.2 The Supplier may end this Agreement on ninety (90) days' written notice.
7.3 Either party may end this Agreement at once if the other commits a serious breach and does not put it right within thirty (30) days of being told.
7.4 When this Agreement ends the Supplier shall return the Customer Data within thirty (30) days.
7.5 Clauses 5, 6 and 7.4 continue after this Agreement ends.
8. General
8.1 A notice under this Agreement must be in writing.
8.2 Subject to clause 3.4, the remedies in this Agreement are in addition to those given by law.
8.3 The law of England and Wales governs this Agreement.`;

export interface SeedVersion {
  author: string;
  note: string;
  doc: Doc;
}

export const COLLEAGUE = "Colleague";

export function seedVersions(): SeedVersion[] {
  const v1 = parseContract(FIRST_DRAFT).doc;
  const n = numbers(v1);
  const swap = (doc: Doc, number: string, from: string, to: string): Doc =>
    doc.map((c) => (n.get(c.id) === number ? { ...c, text: c.text.replace(from, to) } : c));

  const at = v1.findIndex((c) => c.heading === "Confidentiality");
  const services = v1.find((c) => c.heading === "The Services")!.id;
  const v2: Doc = [
    ...v1.slice(0, at),
    { id: "dp", depth: 1, heading: "Data protection", text: "" },
    { id: "dp1", depth: 2, heading: "", text: "Each party shall follow the data protection law that applies to it." },
    { id: "dp2", depth: 2, heading: "", text: bind("The Supplier shall handle personal data in the Customer Data only to provide the work in clause 2.", new Map([["2", services]])) },
    ...v1.slice(at),
  ];
  const v3 = swap(v2, "4.2", "thirty (30)", "forty-five (45)");
  const v4 = swap(v3, "6.2", "one hundred per cent (100%)", "one hundred and twenty-five per cent (125%)");
  return [
    { author: "You", note: "First draft, sent for redlining", doc: v1 },
    { author: COLLEAGUE, note: "Put in a new clause 5, Data protection", doc: v2 },
    { author: COLLEAGUE, note: "Clause 4.2: payment moved from 30 to 45 days", doc: v3 },
    { author: COLLEAGUE, note: "Clause 7.2: liability cap raised to 125%", doc: v4 },
  ];
}

export const SEED_REDLINES: { title: string; instruction: string; draft: DraftOp[] }[] = [
  {
    title: "Interest on late payment",
    instruction: "Let the Supplier charge interest of 4% a year on late payments, inside the liability cap.",
    draft: [{ kind: "insert", after: "4.4", heading: "", text: "If the Customer pays late, the Supplier may charge interest of four per cent (4%) a year on the late sum. That interest counts towards the limit in clause 6.2." }],
  },
  {
    title: "Raise the liability cap",
    instruction: "Raise the liability cap to 150% of the yearly charges.",
    draft: [{ kind: "replace", clause: "6.2", find: "one hundred per cent (100%)", replace: "one hundred and fifty per cent (150%)" }],
  },
  {
    title: "Remove the sole remedy",
    instruction: "Service credits must not be the Customer's only remedy. Take that clause out.",
    draft: [{ kind: "delete", clause: "3.4" }],
  },
  {
    title: "Pay from the invoice date",
    instruction: "Payment time should run from the invoice date, not from receipt.",
    draft: [{ kind: "replace", clause: "4.2", find: "of receipt", replace: "of the date of the invoice" }],
  },
  {
    title: "Mutual right to terminate",
    instruction: "Make the right to end the agreement on notice mutual.",
    draft: [{ kind: "replace", clause: "7.2", find: "The Supplier may end this Agreement on ninety (90) days'", replace: "Either party may end this Agreement on thirty (30) days'" }],
  },
  {
    title: "Refund of prepaid sums",
    instruction: "When the agreement ends, the Supplier should also refund what was paid in advance.",
    draft: [{ kind: "replace", clause: "7.4", find: "return the Customer Data", replace: "refund any prepaid Subscription Fees and return the Customer Data" }],
  },
  {
    title: "Faster outage report",
    instruction: "The Supplier should report the cause of an outage within two Business Days.",
    draft: [{ kind: "replace", clause: "3.2", find: "within ten (10) Business Days", replace: "within two (2) Business Days" }],
  },
  {
    title: "Higher standard of care",
    instruction: "Hold the Supplier to the standard of a specialist.",
    draft: [{ kind: "replace", clause: "2.2", find: "reasonable skill and care", replace: "the skill and care expected of a specialist supplier" }],
  },
];
