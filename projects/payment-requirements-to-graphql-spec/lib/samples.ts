export interface Sample {
  id: string;
  title: string;
  text: string;
  note: string;
}

export const SAMPLES: Sample[] = [
  {
    id: "retainer",
    title: "1. Retainer flow (fully specified)",
    note: "Every rule is stated. All six attack scenarios should be ENFORCED.",
    text:
      "Clients pay retainers by card or ACH. Retainer money belongs to the client, so it must land in the firm's trust account and never mix with operating funds. Money moves to operating only up to the amount of an approved invoice. A client's trust balance can never go below zero. Card processing fees are paid from the operating account, never from client funds. Refunds are limited to the client's unearned trust balance. Retrying a request with the same key must not post twice.",
  },
  {
    id: "online-invoice",
    title: "2. Online invoice payments (silent on fees and refunds)",
    note: "Three rules are missing. Their attack scenarios succeed: that is the gap list to take back to the product owner.",
    text:
      "Clients pay invoices online. Deposits go to the firm's trust account until the invoice is approved. Funds move to operating after the invoice is approved. Processing fees come out of the operating account. Refunds go back to the original payment method.",
  },
  {
    id: "paraphrase",
    title: "3. Same intent, plain wording",
    note: "The keyword baseline misses most of it. A model tier proposes the rest; you tick what you accept.",
    text:
      "A client's advance is held apart from the firm's own money until the work is billed and signed off. Whatever the card network takes as its cut is the firm's cost, not the client's. If the client cancels, they get back only what was not yet billed. If the connection drops and the app tries again, nobody should be charged a second time.",
  },
];
