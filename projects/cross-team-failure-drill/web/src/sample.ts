export const SAMPLE = `# One customer request, across five teams. Every time is in milliseconds.
journey:
  name: "Draft a title commitment for a new order"
  entry: closing-portal
  promise_ms: 25000        # the customer has an answer, full or fallback, by then
  requests_per_s: 3        # at the Friday afternoon peak
  cost_limit_usd: 6.00     # vendor cost for one request
  eval_floor_pct: 90       # a fallback that scores lower may not reach a customer

services:
  closing-portal:
    team: "Customer apps"
    does: "Shows the draft to the settlement agent"
    work_ms: 40
    calls:
      - to: order-api
        timeout_ms: 30000
        attempts: 2
        backoff_ms: 500
        forwards_key: false

  order-api:
    team: "Orders"
    does: "Opens the order and gathers the draft"
    work_ms: 60
    calls:
      - to: commitment-agent
        timeout_ms: 20000
        attempts: 2
        backoff_ms: 500
        forwards_key: false
      - to: fee-quote
        timeout_ms: 1000
        attempts: 2
        backoff_ms: 100
        forwards_key: false
        parallel: true
        fallback: { gives: "fees to follow", ms: 10, live: true }

  commitment-agent:
    team: "Title automation"
    does: "Orders the search, then has a model read the exceptions"
    work_ms: 120
    calls:
      - to: records-adapter
        timeout_ms: 9000
        attempts: 2
        backoff_ms: 500
        forwards_key: false
        fallback: { gives: "draft without the county search, marked for an examiner", ms: 100, live: false }
      - to: model-gateway
        timeout_ms: 10000
        attempts: 2
        backoff_ms: 500
        forwards_key: false
        fallback: { gives: "exceptions left for an examiner to read", ms: 100, live: false }

  records-adapter:
    team: "Data partners"
    does: "Talks to the county search vendor"
    work_ms: 40
    calls:
      - to: county-search
        timeout_ms: 4000
        attempts: 2
        backoff_ms: 500
        forwards_key: false

  model-gateway:
    team: "AI platform"
    does: "Routes model calls, with a smaller model in reserve"
    work_ms: 30
    calls:
      - to: model-provider
        timeout_ms: 8000
        attempts: 3
        backoff_ms: 500
        forwards_key: false
        fallback: { gives: "exceptions read by the smaller model", ms: 900, eval_pct: 93, live: true }

  model-provider:
    team: "Outside vendor"
    does: "Hosted language model"
    p99_ms: 6000
    error_ms: 200
    cost_usd: 0.04
    capacity_rps: 12

  county-search:
    team: "Outside vendor"
    does: "Paid search of county records"
    p99_ms: 3200
    error_ms: 80
    cost_usd: 4.50
    capacity_rps: 10
    effect: "paid county search"
    dedupes: true          # honours a repeated request key

  fee-quote:
    team: "Pricing"
    does: "Premium and recording fees"
    p99_ms: 300
    error_ms: 20
    capacity_rps: 200
`;
