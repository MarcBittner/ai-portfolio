# Licence sales cutover desk

[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![C#](https://img.shields.io/badge/C%23-512BD4)
![ASP.NET Core](https://img.shields.io/badge/ASP.NET_Core-.NET_8-512BD4?logo=dotnet&logoColor=white)
![Angular](https://img.shields.io/badge/Angular-DD0031?logo=angular&logoColor=white)
![SQL](https://img.shields.io/badge/SQL-SQLite-003B57?logo=sqlite&logoColor=white)

An old licence system is replaced while it keeps selling. This app prices made-up hunting,
fishing and boat licence sales with the old code and the new code, names the mistake behind each
difference, moves one product at a time once it matches, and replays repeated payment notices.

**Live demo: [license-sales-cutover-desk.demo.tanglement.ai](https://license-sales-cutover-desk.demo.tanglement.ai)**

All sales, people, fees and rules are made up.

## Try it

1. Press **Run both on 240 sales** and tick the four fixes until all match.
2. **Move fishing** before a fix: the API answers 409. After it: 200, and it can be rolled back.
3. **Replay the morning** without the guard, then with it.

## What is in it

- `src/Licence.Api`: ASP.NET Core 8 API, the old and new fee rules, and `ledger.sql`.
- `web`: Angular front end with a guided tour.

SQLite stands in for SQL Server. Which products have moved is held by the page, so one visitor's
choices do not change another's.

## Tests

```
dotnet test tests/Licence.Tests
```

The `Dockerfile` builds the app and serves it on port 8080.
