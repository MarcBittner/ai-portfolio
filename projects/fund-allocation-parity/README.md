# fund-allocation-parity

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://fund-allocation-parity-demo.tanglement.dev

![capital call allocation screen](docs/screenshot.png)

A private markets fund asks its investors for money in capital calls. The calculation that splits each call often lives inside an old desktop program, and moving it into a new service can change amounts without anyone noticing. This demo runs the old and new calculations side by side, names the cause of every difference, and blocks the switch until each one has a written decision. Posted amounts can be traced and replayed later. The fund, investors and figures are invented.

## Try it

1. On **Capital call**, pick **Q2 2026 call: Project Birch**. Click the **Investment** amount for Northfield Teachers Pension. The **Trace** box shows the formula, the value before rounding and the penny adjustment.
2. Open **Old vs new**. Under **Excused investors**, type a reason of at least 10 characters and press **Keep desktop behaviour**. The blocker list says **Q2 2026 call does not reconcile** and how much it is short.
3. Under each of the three causes, type a reason and press **Adopt new behaviour**. The banner changes to **New service cleared**.
4. Open **Capital call** and press **Post this call**. The button changes to **Posted**.
5. Open **Posted runs**. Press **Correct commitment** (Okafor Family Office, 20000000), then **Replay**: the posted lines still match to the cent, and the lines that would differ today are listed. Press **Try to overwrite** and the database refuses.

## Why it is built this way

- Differences are split by switching one behaviour at a time, so the parts always add up to the whole difference. Nothing is left as "unexplained".
- Money is `decimal`, and leftover cents go to the largest remainders, so the lines of a call add up exactly and the same inputs always give the same result.
- A posted run stores its own inputs and rules, not just its amounts. It can be replayed after commitments change. Database triggers refuse updates and deletes, and each record is hashed with the one before it.
- The switch is a gate with reasons, not a flag. Keeping old behaviour is allowed when the fund agreement calls for it, but not when it leaves a call short.

## Technical details

- C# and ASP.NET Core 8 minimal API. SQLite through `Microsoft.Data.Sqlite` for posted runs.
- React 18 and TypeScript, built with Vite.
- The calculation is a pure function of fund data and three rule switches (`Engine.cs`). The "desktop" side is the same function with the switches off, not a real desktop program.
- Tests: xUnit for the calculation, the gate and the API, and Vitest for amount formatting. Both run in CI.
- One Docker image. Data resets on restart, and visitors share it.
- Not included: sign-in, a WPF client, fund waterfalls, equalisation, currencies, or a separately deployed calculation service.

```sh
docker build -t fund-allocation-parity . && docker run -p 8080:8080 fund-allocation-parity
```
