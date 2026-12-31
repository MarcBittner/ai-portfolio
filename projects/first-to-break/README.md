# What breaks first

[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)

A platform team hears that traffic will grow tenfold. Which part of the service gives out
first, at what multiple, and in which order should the limits be moved?

**Live demo: [first-to-break.demo.tanglement.ai](https://first-to-break.demo.tanglement.ai)**

All numbers are made up. It is a planning model, not a measurement.

## Try it

1. Press **Take the tour**, or read the default service: the first limit is Postgres connections, at 2.66x.
2. Press **Apply the next change**. A connection pooler goes in and the next limit comes to the top.
3. Press **Apply all**. Nothing gives out before 10x.
4. Press **Event ingest** or **Policy check**, or type your own numbers.

## What it does

| Part of the page | What it shows |
|---|---|
| The service | Traffic, pods, nodes, Postgres and background jobs, and the growth target |
| In plain words | One paragraph for a reader who does not read dashboards |
| What gives out, in order | Each limit, today's load, the load at the target and the multiple where it gives out |
| Changes to reach the target | The change for the first limit, then the next one |
| Warnings to set | Prometheus rules at 80% of each limit |

## The model

Pods are sized for 70% of their load-tested rate, at least 3. Postgres CPU is kept under 70%.
15 connections are held back for administration and 0.5 CPU per node for the system. A pooler
uses 60 server connections. Loads grow in a straight line with traffic, so it does not see lock
contention, cache misses, hot keys or latency that rises before a limit.

## Stack

| Layer | Choice |
|---|---|
| Server | Go 1.22, standard library only, JSON logs |
| Metrics | a request duration histogram at `/metrics` in Prometheus text format |
| Page | one embedded HTML file with an inline script |
| Image | static binary on distroless |
| Data | none stored |

## Run it

```bash
cd projects/first-to-break
go test ./...
go run .          # port 8080 unless PORT is set
```

`POST /api/analyze` takes the fields of the form as JSON and answers a wrong value with the field's name.
