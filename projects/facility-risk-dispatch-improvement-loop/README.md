# facility-risk-dispatch-improvement-loop

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/facility-risk-dispatch-improvement-loop-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/facility-risk-dispatch-improvement-loop-ci.yml)
[![.NET 8](https://img.shields.io/badge/.NET-8.0-512bd4.svg)](https://dotnet.microsoft.com)

A small working version of a facilities platform that serves hospitals, plants and stores at once. Three kinds of risk land in one ranked queue: unsafe equipment (workplace safety), sterilizer loads that missed their spec (healthcare sterilization), and machines drifting toward failure (predictive maintenance). A fourth screen is the weekly review a team lead runs: lead time, reopened tickets and AI-assisted changes, with a countermeasure for each metric trending the wrong way.

**Live:** https://facility-risk-dispatch-improvement-loop.demo.tanglement.ai

All data is invented. The ranking and the review use fixed rules; no language model is called, and the page says so.

## Try this (about 3 minutes)

1. Press **Hospital** and read why each item ranks where it does.
2. In the sterilizer table, see which cycles were released and which were quarantined, with the failed check named.
3. In the improvement review, read the three findings and the countermeasure for each.

## Technical details

- `src/FacilityDesk.Api`: C# / ASP.NET Core 8 minimal API (`/health`, `/api/dispatch`, `/api/sterilizer`, `/api/assets`, `/api/improvement`) and a static page.
- `Predictive`: least-squares slope over weekly readings, weeks to limit, bands act-now / plan / watch / stable.
- `Sterilizer`: temperature, hold time, pressure and indicator against a fixed spec.
- `Dispatcher`: score = severity, sector weight and band; ties break by reference.
- `Improvement`: trend rules plus a review-rate gate for AI-assisted changes.
- `tests/FacilityDesk.Tests`: xunit; run `dotnet test tests/FacilityDesk.Tests`.
- Docker: listens on `$PORT`, `GET /health`.
