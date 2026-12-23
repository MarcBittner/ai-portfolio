# storage-command-tracker

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://storage-command-tracker-demo.tanglement.dev

![storage command tracker: one unit has not answered and the cloud disagrees with the meter](docs/screenshot.png)

A company runs batteries and flywheels at customer sites so the site draws less from the grid at peak times. The software tells a unit to discharge. The network in between can drop the message, delay it, or lose the reply. This console shows what was asked, what the unit confirmed, and what is really happening, so an operator never has to guess. The sites, units and numbers are invented.

## Try it

1. Press **Reset**. The first tile reads **1,340 kW**, over the site's 1,000 kW demand limit.
2. Click **BAT-1** in the unit table, leave **Mode** on Discharge and **Power (kW)** on 200, press **Send command**, then **Advance 10 s**. CMD-1 reads **Applied** and grid draw is 1,140 kW.
3. Click **FW-1**, set its **Link** to **Replies lost**, set **Power (kW)** to 150, press **Send command**, then **Advance 10 s** five times. CMD-2 reads **No answer** after 3 attempts. The meter is at 990 kW but the cloud has confirmed only 200 kW. Its history shows the unit ran it once. Press **Check unit state** and it reads **Applied**.
4. Press **Send same request again**. A message says it was already accepted as CMD-2 and nothing was sent twice.
5. Click **BAT-2**, set **Power (kW)** to 100, press **Send command**, then **Advance 10 s**. It reads **Rejected**: its charge is 8%, below the 10% reserve. **Write site note with AI** explains it in words.
6. Click **BAT-1**, set its **Link** to **Offline**, set **Mode** to Standby, press **Send command**, then **Advance 10 s** seven times. Set the link back to **Healthy**. CMD-4 reads **Expired** and BAT-1 did not run the old order.

## Why it is built this way

- The cloud keeps what it wants and what the unit last reported as two separate values. A command is **Applied** only when the unit says so, never because it was sent.
- Every command has a version number. A unit ignores an older one that arrives late and does not run a repeat twice, so retrying is safe.
- The send request carries a request key and the version the operator was looking at. A double click sends once, and a command from a stale screen is refused.
- A language model writes the site note and code checks it: the unit is named, every number is in the log, and no success is claimed that the unit has not confirmed. Otherwise a fixed sentence is shown and the screen says why.

## Technical details

- TypeScript, Next.js 15 (App Router route handlers as the REST API), React 19, Tailwind CSS, Node 22.
- `src/lib/fleet.ts` holds the command rules as plain functions over one state object. Units and the network are simulated, and time moves only when you press **Advance 10 s**, so every failure can be repeated.
- The desired and reported pair follows the device shadow idea used by AWS IoT Core. Nothing here runs on AWS: there is no broker, database or device.
- State is in memory, shared by all visitors and cleared on restart or **Reset**.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the fixed sentence is used.
- Tests: Vitest on the command rules, request checks and note checks, run in CI with the type check and build.
- Not included: sign-in, persistence, real device messaging, scheduling by tariff.

```sh
docker build -t storage-command-tracker . && docker run -p 8080:8080 storage-command-tracker
```
