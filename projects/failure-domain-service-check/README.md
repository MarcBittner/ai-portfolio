# Failure domain check for a new service

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://failure-domain-service-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)

A product team asks a platform team for a new service. This app shows what a lost zone or a bad
release would do to it, offers the fix, and writes the Terraform and Kubernetes files.

**Live demo: [failure-domain-service-check-demo.tanglement.dev](https://failure-domain-service-check-demo.tanglement.dev)**

All data is invented, including the failure rates. Nothing is deployed to any cloud.

![A fixed request with one zone taken out](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/failure-domain-service-check/docs/main.webp)

## Try it

1. The sample request is held: one zone, one database copy, a wildcard permission.
2. Press **Lose zone a**. The service is down.
3. Press **Apply every fix**, then **Lose zone a** again. The service stays up.
4. Read the error budget table and the generated files.

## How it works

- The replicas needed are peak requests divided by what one replica serves, rounded up.
- The drill removes one zone and counts the replicas left, and whether the database has a standby.
- Expected downtime is invented failure rates times their length, compared with the minutes the
  target allows in 30 days.
- The files are a starting draft. They have not been run against a cloud account.
- No visitor data is kept: each check works only on what the form sends.

## Run

```
go test ./...
go run .
```
