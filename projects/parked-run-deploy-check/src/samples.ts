export interface Sample { id: string; title: string; why: string; source: string }
export interface SampleWorkflow { name: string; source: string; version: number; events: Record<string, unknown>[]; drafts: Sample[] }

const REFUND = `workflow: refund-request
prefix: RF
trigger:
  source: linear
  event: issue.labeled
  when: { label: refund }
  key: issue
price: { in: 3, out: 15 }   # USD per million tokens

steps:
  - id: order
    tool: orders.get
    with: { order: "{{ event.order }}" }

  - id: reply
    model: Tell the customer in two short sentences that the refund is on its way.
    with: { name: "{{ order.name }}", order: "{{ order.id }}", amount: "{{ order.total | usd }}" }
    must_include: ["{{ order.id }}", "{{ order.total | usd }}"]
    fallback: "Hi {{ order.name }}, your refund of {{ order.total | usd }} for order {{ order.id }} is on its way."

  - id: lead_ok
    approval: support lead
    for: refund

  - id: goodwill
    if: order.days_late > 7
    tool: credits.issue
    with: { order: "{{ order.id }}", amount: 10 }

  - id: finance_ok
    if: order.total > 200
    approval: finance
    for: refund

  - id: refund
    tool: payments.refund
    with: { order: "{{ order.id }}", amount: "{{ order.total }}" }

  - id: tell
    tool: linear.comment
    with: { issue: "{{ event.issue }}", text: "{{ reply.text }}" }
`;

const RISK_STEP = `  - id: risk
    if: order.total > 150
    tool: orders.risk
    with: { order: "{{ order.id }}" }

  - id: reply
`;

const MERGE = `workflow: dependency-merge
prefix: DM
trigger:
  source: github
  event: pull_request.labeled
  when: { label: dependencies }
  key: pull
price: { in: 3, out: 15 }   # USD per million tokens

steps:
  - id: pull
    tool: github.pull
    with: { pull: "{{ event.pull }}" }

  - id: summary
    model: Say in one sentence what a reviewer should look at before merging this update.
    with: { package: "{{ pull.package }}", bump: "{{ pull.bump }}", files: "{{ pull.files }}" }
    must_include: ["{{ pull.package }}"]
    fallback: "{{ pull.package }}: {{ pull.bump }} update, {{ pull.files }} files changed, checks {{ pull.checks }}."

  - id: owner_ok
    approval: code owner
    for: merge

  - id: merge
    tool: github.merge
    with: { pull: "{{ pull.id }}", sha: "{{ pull.sha }}", method: squash }

  - id: tell
    tool: slack.post
    with: { channel: "#releases", text: "Merged {{ pull.id }}. {{ summary.text }}" }
`;

export const SAMPLES: SampleWorkflow[] = [
  {
    name: 'refund-request', source: REFUND, version: 3,
    events: ['A-2001', 'A-2002', 'A-2003', 'A-2004', 'A-2005', 'A-2006', 'A-2007']
      .map((order, i) => ({ issue: `SUP-${410 + i}`, label: 'refund', order })),
    drafts: [
      {
        id: 'shipping', title: 'Stop refunding shipping, check risk over $150',
        why: 'Refunds cover goods only, orders over $150 get a risk check, and the late-order credit goes from $10 to $15.',
        source: REFUND
          .replaceAll('order.total | usd', 'order.goods | usd')
          .replace('amount: "{{ order.total }}"', 'amount: "{{ order.goods }}"')
          .replace('amount: 10 ', 'amount: 15 ')
          .replace('  - id: reply\n', RISK_STEP),
      },
      {
        id: 'comment', title: 'Post the closing message with a thank you',
        why: 'Only the last step changes. No waiting run has reached it.',
        source: REFUND.replace('text: "{{ reply.text }}"', 'text: "{{ reply.text }} Thank you for your patience."'),
      },
      {
        id: 'threshold', title: 'Ask finance only above $300',
        why: 'The finance limit goes from $200 to $300. Some runs are already waiting for finance.',
        source: REFUND.replace('order.total > 200', 'order.total > 300'),
      },
    ],
  },
  {
    name: 'dependency-merge', source: MERGE, version: 2,
    events: ['PR-311', 'PR-312', 'PR-313'].map((pull) => ({ pull, label: 'dependencies' })),
    drafts: [
      {
        id: 'security', title: 'Security signs off major updates',
        why: 'Major version updates need a second approval, before the code owner is asked.',
        source: MERGE.replace('  - id: owner_ok\n', '  - id: security_ok\n    if: pull.bump == "major"\n    approval: security\n    for: merge\n\n  - id: owner_ok\n'),
      },
      {
        id: 'method', title: 'Merge commits instead of squash',
        why: 'The merge call itself changes, so what the code owner was asked is no longer what would run.',
        source: MERGE.replace('method: squash', 'method: merge'),
      },
    ],
  },
];
