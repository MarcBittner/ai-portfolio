# VB.NET to .NET 8 cutover desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://vbnet-cqrs-cutover-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![VB.NET](https://img.shields.io/badge/VB.NET-512BD4)
![C#](https://img.shields.io/badge/C%23-512BD4)
![ASP.NET Core](https://img.shields.io/badge/ASP.NET_Core-.NET_8-512BD4?logo=dotnet&logoColor=white)
![Angular](https://img.shields.io/badge/Angular-DD0031?logo=angular&logoColor=white)

Before an old order service is switched off, someone has to show that the new code charges the
same. This app runs made-up orders through a VB.NET pricing class and its C# query handler,
names the porting mistake behind each difference, and holds the release until they are gone.

**Live demo: [vbnet-cqrs-cutover-desk-demo.tanglement.dev](https://vbnet-cqrs-cutover-desk-demo.tanglement.dev)**

All orders, people and prices are made up.

## Try it

1. Press **Run parity check**. 66 of 120 orders differ.
2. Tick the three fixes. All 120 orders match.
3. Press **Sign in as developer**, then **Approve release**: the API answers 403. Sign in as the release manager and approve again.

## What is in it

- `src/Legacy/OrderService.vb`: the legacy rules, with `Option Compare Text`, banker's rounding and `CInt`.
- `src/Cutover.Api`: ASP.NET Core 8 API with separate query and command handlers, and JWT bearer validation with a scope policy.
- `web`: Angular front end with a guided tour.

The sign-in is a stand-in that signs its own tokens with a key made at start; it is not an OAuth or OpenID Connect provider. There is no database and no WCF host.

## Run it

```
docker build -t cutover-desk . && docker run --rm -p 8080:8080 cutover-desk
dotnet test tests/Cutover.Tests
```
