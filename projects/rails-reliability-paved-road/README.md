# Reliability paved road for Rails and Sidekiq teams

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://rails-reliability-paved-road-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Ruby 3.3](https://img.shields.io/badge/Ruby-3.3-CC342D?logo=ruby&logoColor=white)](https://www.ruby-lang.org/)
[![Rails 8.1](https://img.shields.io/badge/Rails-8.1-D30001?logo=rubyonrails&logoColor=white)](https://rubyonrails.org/)
[![Sidekiq](https://img.shields.io/badge/Sidekiq-8-B1003E)](https://sidekiq.org/)
[![Prometheus rules](https://img.shields.io/badge/Prometheus-alert_rules-E6522C?logo=prometheus&logoColor=white)](https://prometheus.io/)

A company with many product teams cannot put a reliability engineer beside each one. This app
gives every team the same short standard for service targets, and lists the slow problems to
fix before someone is woken by them. The example is an accounting software product.

**Live demo: [rails-reliability-paved-road-demo.tanglement.dev](https://rails-reliability-paved-road-demo.tanglement.dev)**

All services, teams and traffic are invented.

![The review page listing reliability risks by how soon they bite](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rails-reliability-paved-road/docs/review.webp)

## Try it

1. Open the live demo. **Fix before it pages** lists risks with the days left before each one hurts.
2. Choose `Invoicing` under **Product team** and press **Show**. The list and the service table narrow to that team.
3. Click **E-invoice dispatch**. Leave **Old threshold alert** at `errors over 1.0%` and press **Replay 30 days**. Compare the two paging rules in the table: alerts raised, outages caught, alerts with no outage.
4. Change **SLO target** to `99.95%` and press **Replay 30 days**. The budget and the generated rules change with it. Press **Download Prometheus rules** to take the file.
5. Press **The standard** to see the three tiers, which team has met which item, and the lines a team adds to join.

## Screens

| Screen | What it does |
|---|---|
| Review | Ranked risks (latency creep, queue saturation, slow budget leak, unused capacity) and the 30-day error budget of each service |
| Service | Target in one sentence, budget, daily failures, alert replay, generated rules, five-item checklist |
| The standard | Three tiers, adoption by team, the Ruby lines that join a service |
| `/metrics` | The app's own request counters in Prometheus text format |

## Why it is built this way

- **A team picks a tier, not a target.** `critical`, `standard` or `internal` sets the success target, the latency limit and the job start limit. It stops working for a service whose users need something in between.
- **Paging follows the error budget.** A page needs a long and a short window to burn fast together, so a spike that heals in five minutes stays quiet. The limit: a mild, long failure does not page, and relies on the ticket rule.
- **Risks come from arithmetic, not from incidents.** Busy threads are job rate times job time over thread count; six weeks of growth projects the date it passes 85%. A sudden change in traffic breaks the projection.
- **The rules are generated.** The page builds the Prometheus file from the same tier and target it displays. It assumes your metrics use the names the middleware exports.

![The alert replay comparing a fixed threshold with burn rate rules](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rails-reliability-paved-road/docs/alerting.webp)

## Architecture

```mermaid
flowchart LR
  C[Service catalog and tiers] --> R[Rails controller]
  T[Seeded 30 day request series] --> S[Error budget and alert replay]
  S --> R
  C --> O[Opportunity detectors]
  T --> O
  O --> R
  R --> P[Pages and Prometheus rule file]
  M[Rack middleware] --> X[/metrics/]
```

## Stack

| Part | Choice |
|---|---|
| Web | Ruby 3.3, Rails 8.1, Puma, server rendered |
| Jobs | A Sidekiq 8 server middleware for queue latency and job outcomes |
| Metrics | Rack middleware and a small in-memory registry, Prometheus text format |
| Data | No database; a seeded generator |
| Charts | Inline SVG |

## Run it

Needs Docker.

```
docker build -t rails-reliability-paved-road .
docker run -p 8080:8080 rails-reliability-paved-road
```

Then open http://localhost:8080. Tests: `bundle install && bundle exec rails test`.

## Technical details

- Privacy: no accounts, tracking or stored input. Choices travel in the address.
- Data: each service has 8,640 five-minute buckets, 14 one-off error spikes and, for some, planted outages. The replay scores alerts against those outages, so its counts say how the rules behave on this data, not on yours.
- Alert windows: 1h/5m at 14.4x and 6h/30m at 6x page; 3d/6h at 1x opens a ticket, after the Google SRE Workbook chapter on alerting on SLOs.
- Cost figures use an assumed EUR 18 per thread a month.
- Not included: a real Sidekiq process or Redis. The middleware is tested through Sidekiq's middleware chain, and the demo's own requests are what `/metrics` shows. Queue names, latency and job volumes on the pages are invented.
- Tests: the budget arithmetic, the paging rules against a spike and an outage, every planted outage at its service target, rule file contents, the middleware and the pages.
- Health: `GET /health`.
