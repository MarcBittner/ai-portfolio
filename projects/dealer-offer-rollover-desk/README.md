# Dealer Offer Rollover Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://dealer-offer-rollover-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![C#](https://img.shields.io/badge/C%23-.NET_8-512BD4)
![React 18](https://img.shields.io/badge/React-18-149ECA?logo=react&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)

When a car maker changes its incentives mid-month, the prices and payments on every dealer's website can be wrong by the evening. This desk shows which live numbers are wrong and why, holds back the new ones that look like a mistake, and gets the rest onto the dealer sites even when a site stops answering halfway.

**Live demo: [dealer-offer-rollover-desk-demo.tanglement.dev](https://dealer-offer-rollover-desk-demo.tanglement.dev)**

The brand, dealers, vehicles and programs are invented, and the dealer sites are simulated.

![Live offers that are too low after a bulletin change](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/dealer-offer-rollover-desk/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The headline reads *97 vehicles on your dealers' sites are advertised too low*. Open the first vehicle to see which program stopped counting and the payment worked out line by line.
2. Press **Close**, then the blue **Publish** button. It says 135 cleared updates. Eleven sites confirm. Orchard Row stops answering halfway, so it is unknown which of its 15 offers are live.
3. Press **Read the site back and finish**. The site already had 8, which are not sent again. The 7 that never arrived go out now.
4. Press **Open the bulletin**, then **Load the factory's correction**. A lease cash amount of $7,500 becomes $750. The preview says 15 holds clear, and that 16 live offers are really too low.
5. Press **Apply as revision** 3, then **Publish**. This time it says 16 cleared updates. Five holds remain, each with its reason and a way to settle it.

## Screens

| Screen | What it does |
|---|---|
| Offers | Each dealer site, and its vehicles sorted into too low, on hold, too high, fine print, not shown yet, sold and right, with what a wrong number could cost |
| Offer detail | Programs used and not used with the reason, the calculation, the fine print, and forms to approve or correct |
| Factory bulletin | Edit, paste or open a bulletin, and see its effect before it is applied |
| Dealer feeds | The same for one dealer's inventory, with a warning when a file looks cut off |
| History | The last 30 changes, publishes and answers from a site |

## Why it is built this way

- **Each number is the best combination the bulletin allows.** Programs that exclude each other are searched, not added up. An offer that needs proof, such as owner loyalty, stays in the fine print. Payments are rounded up. State rules are not checked.
- **A big jump waits for a person.** A number that moves more than 20% from the last one shown is held. A smaller typing error passes. An approval covers those exact numbers only, and lapses when they change.
- **A hold does not leave a wrong price online.** If the live number is too low while someone decides, publishing switches it to "Call for price", unless you untick that box. Until you publish, the old number stays.
- **No answer is not the same as failed.** After a timeout the desk asks the site what it holds before it sends anything. Each write has a version, and a site refuses an older one. Real sites would have to support that check.
- **The second of two people is stopped.** A publish, approval or edit names the version it was based on. If the desk has moved on, it is refused and told what happened. This works inside one desk; each browser has its own.

![An offer on hold with its reason and calculation](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/dealer-offer-rollover-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React app] -->|REST| A[ASP.NET Core API]
  A --> P[Pricing and hold rules]
  A -->|job rows| D[(PostgreSQL)]
  D --> W[Delivery worker]
  W -->|HTTP, versioned writes| S[Simulated dealer sites]
  A -->|read back| S
```

## Stack

| Layer | Choice |
|---|---|
| API and worker | C#, .NET 8, ASP.NET Core minimal API, a hosted background service |
| Data | PostgreSQL through Npgsql and Dapper |
| Front end | React 18, TypeScript, Vite |
| Tests | xUnit with a real PostgreSQL, Vitest |

## Run it

Needs Docker.

```bash
docker build -t dealer-offer-rollover-desk .
docker run -p 8080:8080 dealer-offer-rollover-desk
```

## Technical details

- **Privacy:** each browser gets its own desk under a random id. No sign-in. A pasted bulletin or feed is stored as rows in that desk and goes with it: after 3 hours without use, on reset, or on restart.
- **Limits:** 40 desks at once, the one unused for longest goes first. 40 programs per bulletin, 16 of them in exclusions. 500 vehicles per feed. 512 KB per request.
- **Data:** the image carries its own PostgreSQL 15, or uses `DATABASE_URL` when set. A restart brings back the sample.
- **Tests:** payment amounts were worked out outside the app. The delivery tests run the real queue, worker and site endpoints: half a delivery, a late old write, a site that is down, a restart, a reset in mid-delivery, and eight people publishing at once.
- **Simplified:** one car brand, three regions, 10% down on finance, a fixed lease down payment and fee, no state taxes. The fine print is an example, not legal advice.
- **Not included:** real website platforms, user accounts, credit tiers, and bulletins in PDF form.
