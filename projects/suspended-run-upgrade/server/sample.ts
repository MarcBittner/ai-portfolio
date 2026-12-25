export const V3 = `workflow: commission-fix
version: 3
triggers:
  - on: slack.message
    where: { channel: commission-help }
    input: { order: "{{event.order}}", text: "{{event.text}}" }
  - on: linear.issue
    where: { label: underpaid }
    input: { order: "{{event.order}}", text: "{{event.text}}" }
  - on: http
    input: { order: "{{event.order}}", text: "{{event.text}}" }
steps:
  - id: order
    tool: orders.get
    with: { id: "{{input.order}}" }
  - id: claim
    model: small
    task: Find the commission rate the creator says they should get.
    with: { text: "{{input.text}}" }
    returns: { rate: percent }
  - id: sum
    tool: commissions.difference
    with: { total: "{{order.total}}", paid_rate: "{{order.paid_rate}}", rate: "{{claim.rate}}" }
  - id: pay_ok
    approval: finance
    show: { creator: "{{order.creator}}", order: "{{order.id}}", pay: "\${{sum.amount}}" }
  - id: window
    wait: "{{order.returns_until}}"
  - id: pay
    tool: payouts.send
    with: { creator: "{{order.creator}}", order: "{{order.id}}", amount: "{{sum.amount}}" }
  - id: bill_ok
    approval: brand team
    show: { brand: "{{order.brand}}", order: "{{order.id}}", charge: "\${{sum.amount}}" }
  - id: bill
    tool: invoices.add
    with: { brand: "{{order.brand}}", order: "{{order.id}}", amount: "{{sum.amount}}" }
  - id: tell
    tool: slack.post
    with: { channel: commission-help, text: "Order {{order.id}} is corrected, \${{sum.amount}} paid." }
`;

const swap = (text: string, from: string, to: string) => {
  if (text.split(from).length !== 2) throw new Error(`"${from}" is not there exactly once`);
  return text.replace(from, () => to);
};

/** Version 3 believed the rate in the message. Version 4 looks it up in the contract and holds the money first. */
export const V4 = swap(
  swap(
    swap(V3, "version: 3", "version: 4\nnote: it pays the rate in the contract instead of the rate the creator claims, and holds the money first."),
    `  - id: sum\n`,
    `  - id: contract\n    tool: contracts.rate\n    with: { creator: "{{order.creator}}" }\n  - id: sum\n`,
  ),
  `rate: "{{claim.rate}}" }\n`,
  `rate: "{{contract.rate}}" }\n  - id: hold\n    tool: payouts.hold\n    with: { creator: "{{order.creator}}", order: "{{order.id}}" }\n    if_missed: skip\n`,
);

export type SampleEvent = { source: string; event: { [key: string]: string } };
const slack = (order: string, text: string): SampleEvent => ({ source: "slack.message", event: { channel: "commission-help", order, text } });
const linear = (order: string, text: string): SampleEvent => ({ source: "linear.issue", event: { label: "underpaid", order, text } });
const http = (order: string, text: string): SampleEvent => ({ source: "http", event: { order, text } });

export const FEBRUARY = "2027-02-24T10:00:00.000Z";
export const TODAY = "2027-03-09T09:00:00.000Z";

/** Approved and paid by today, now waiting for the brand team. */
export const PAID = [
  slack("A-7102", "This order paid 10% but we agreed 15% in January."),
  linear("A-7115", "Got 8%, my contract says 14%."),
  slack("A-7121", "Paid 10%, should be 18%."),
];
/** Approved by finance, asleep until the return window closes. */
export const APPROVED = [
  http("A-7140", "Paid 10%, agreed 14%."),
  slack("A-7148", "I was promised 20% on this one, I got 12%."),
  linear("A-7153", "Paid 10% instead of the agreed 15%."),
  slack("A-7160", "It shows 9%, the deal was 14%."),
];
/** Waiting for finance. */
export const ASKED = [
  slack("A-7171", "Paid 10%, my contract has 15%."),
  linear("A-7174", "Got 8%, agreed 12%."),
  slack("A-7180", "This paid 12% and I was promised 18%."),
  http("A-7186", "Paid 9%, contract 12%."),
  slack("A-7189", "Paid 15%, should be 20% for the spring launch."),
];
