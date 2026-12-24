# Late Cleaner Route Replan

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://late-cleaner-route-replan-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![Django](https://img.shields.io/badge/Django-092E20?logo=django&logoColor=white)
![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)

A laundry delivery service promises each customer an evening window. When a partner cleaner is
two hours late, the dispatcher must choose: leave without the bags, wait, or come back for them.
This page works out all three, sends one to the vans, and keeps the night right while customers,
the cleaner and the vans go on changing it.

**Live demo: [late-cleaner-route-replan-demo.tanglement.dev](https://late-cleaner-route-replan-demo.tanglement.dev)**

The town, customers and cleaners are invented.

![Three ways to run the night, with the routes of the best one](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/late-cleaner-route-replan/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. **Northside Cleaners** is 2 h 10 min late. Leaving on time delivers 8 of 12 orders in full, holding the vans 10, and coming back for the bags 12. Press an option's name to see its routes.
2. On **The customer's phone**, Grace Lin is chosen. Press **Not home, bring it tomorrow**. Then press **Send to the vans** on the best option. It is refused, and the page names what changed.
3. Press **Work out again**, then **Send to the vans**. It now covers 11 orders.
4. On **The van's phone**, choose Van 2 and press **Lose signal**, **Bags loaded** and **Delivered** for 201. On the customer's phone choose Marcus Bell and press **Not home, bring it tomorrow**. Press **Signal is back**. The delivery stands and tomorrow's visit is cancelled.
5. Press **Reset sample data**, change the time of Northside Cleaners to 20:00 and press **Set**. Now two customers get only their ready bags. **Use my own orders** takes your own list.

## What it does

| Part | What it does |
|---|---|
| Tonight's options | Compares the ways to run the night: orders in full, in part, moved |
| Routes | Each stop against the window promised to the customer |
| The customer's phone | The message the customer gets, and the choice to postpone |
| The van's phone | The route, and scans that wait while there is no signal |
| What happened | Who changed what, and when |

## Why it is built this way

- **An on-time customer is not dropped to rescue a late order.** The search scores a kept window far above a rescued one, so with up to 24 orders the late ones cannot outweigh it.
- **A route is checked again when it is sent.** Options store the version of each order and the cleaner's time they were made from. Sending locks the night in PostgreSQL and compares. If something differs, nothing is written.
- **What happened at the door wins.** A delivery scanned without signal beats a later wish from the customer. The phone gives each scan an id, so a batch that arrives twice counts once.
- **The search takes no lock.** Customers can still change orders while routes are worked out. The check at sending catches it.

![A delivery made without signal, after the customer had asked for tomorrow](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/late-cleaner-route-replan/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  D[Dispatcher] --> A[Django JSON API]
  C[Customer's phone] --> A
  V[Van's phone, keeps scans without signal] --> A
  A --> R[Route search]
  A --> P[(PostgreSQL: orders, bags, steps, scans)]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, Django 5.2, Gunicorn, WhiteNoise |
| Data | PostgreSQL 15 through psycopg, Django models and migrations |
| Page | TypeScript, React 19, Vite |
| Tests | pytest on a real PostgreSQL, Vitest |

## Run it

Needs Docker.

```bash
docker build -t late-cleaner-route-replan .
docker run -p 8080:8080 late-cleaner-route-replan
```

Then open `http://localhost:8080`. The image starts its own PostgreSQL. Set `DATABASE_URL` to use another.

## Technical details

- **Search:** each van's stops are tried in the orders that keep the windows, with one return to the hub at any point. The sample night is searched completely. A test compares 60 small nights with trying everything. Larger nights keep the 1,500 best routes at each length, and the page says so.
- **Travel time:** straight-line distance times 1.3 at 24 km/h, 4 minutes a stop, 5 to load. There is no street map and no traffic.
- **Privacy:** each visitor has a night of their own, without a sign-in. Nights unused for 3 hours are deleted when a new one starts. Use invented names.
- **Restart:** the server forgets nights when it restarts. The browser keeps the list of actions and repeats them on a new night, up to 80.
- **Limits:** 24 orders, 3 vans, one return for each van. Routes are fixed once a van has loaded. With more than 8 late orders, each stays on its own van.
- **Tests:** routes were worked out by hand first. One test sends routes and a customer's change at the same moment.
- **Not included:** pickups, prices, real text messages, a native phone app and sign-in. Both phones are parts of the page.
