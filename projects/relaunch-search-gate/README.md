# Relaunch search check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://relaunch-search-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![PHP](https://img.shields.io/badge/PHP-777BB4?logo=php&logoColor=white)](https://www.php.net/)
[![WordPress](https://img.shields.io/badge/WordPress-21759B?logo=wordpress&logoColor=white)](https://wordpress.org/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A company is about to replace its website. Pages moved, test settings came along, and some
AI answer engines are still shut out. This app fetches the new site, shows which old
addresses would lose visitors and why, fixes them, and approves the launch when no fault is left.

**Live demo: [relaunch-search-gate-demo.tanglement.dev](https://relaunch-search-gate-demo.tanglement.dev)**

The company, pages, visit numbers and server log are invented.

![The launch check with faults listed against old addresses](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/relaunch-search-gate/docs/main.webp)

## Try it

1. Press **Reset**, then **Run crawl**. The status reads "Not ready: 11 faults", and the cards show 7 of 8 old addresses at risk.
2. Press **Approve launch**. It is refused because faults are still open.
3. In the row for /kubernetes-optimization/ press **Add a permanent redirect**. Server answers changes from 404 to 301 → 200.
4. Under **AI and search crawlers**, press "Allow OAI-SearchBot" and then "Allow PerplexityBot". Open **robots.txt as served** to see their two rules gone.
5. Press the remaining fix buttons under **What is wrong** one at a time, then **Approve launch**. The status begins "Launch approved".

The sandbox is shared by all visitors.

## What it does

| Part of the page | What it does |
|---|---|
| Run crawl and Approve launch | Checks the site, then approves or refuses it |
| Old addresses | Visits, what the server answers and the faults for each of 8 addresses |
| AI and search crawlers | A 14 day log for 7 crawlers, with an allow or block button for each |
| robots.txt as served | The file the crawl read |

## Why it is built this way

- **Page faults come from what the server sends.** The crawl fetches pages, redirects, the sitemap and robots.txt, then judges the markup. Limit: it reads a fixed list of old addresses and new pages, and it does not discover others.
- **A fix is followed by a new crawl.** A fix button changes a redirect or WordPress content, then the site is fetched again. Limit: the fixes are written for this sample site.
- **Search and answer crawlers must be let in.** Training crawlers are listed but do not block approval, as that is the owner's choice. Limit: the robots check looks only at rules for the site root.
- **The canonical address must be the public one.** A page whose tag points at the test copy is a fault. Limit: the public address is a constant in the code.

![The status after the last fix, ready for approval](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/relaunch-search-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  Desk[Launch check page] -->|REST| Plugin[WordPress plugin]
  Plugin --> Audit[Crawl and fault rules]
  Audit -->|HTTP| Site[Redesigned site]
  Plugin --> DB[(SQLite)]
  Site --> DB
```

## Stack

| Part | Used |
|---|---|
| Site | WordPress with a custom plugin and a small theme |
| Language | PHP, plain JavaScript and CSS |
| Server | Apache |
| Database | SQLite through the SQLite integration plugin |
| Blocks | FAQ and savings calculator blocks, rendered on the server |

## Run it

You need Docker and a network connection. From this folder:

```sh
docker build -t relaunch-search-gate .
docker run -p 8080:8080 relaunch-search-gate
```

Then open http://localhost:8080.

## Technical details

- **Checks:** a missing page, a temporary or chained redirect, a no-index tag, a wrong canonical address, missing structured data on a page that needs it, a page absent from the sitemap, and a main image that loads late or has no set size.
- **Speed:** the image check reads the markup. It does not measure load times.
- **Access:** there is no sign-in; anyone can run, fix or reset. The WordPress log-in and admin pages are refused by the web server.
- **One at a time:** a second check waits for the first, and gets a "try again" message if the wait runs long.
- **Tests:** unit tests cover the page reader, the robots rules and the fault rules. An end-to-end script runs the crawl, the fixes and the approval against a running container.
- **Not included:** live analytics, a real server log and measured page speed.
