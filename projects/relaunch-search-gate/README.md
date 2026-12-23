# relaunch-search-gate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://relaunch-search-gate-demo.tanglement.dev

![launch check with eleven faults and the visits at risk](docs/screenshot.png)

A company is about to replace its website. Pages have moved, some settings were copied over from the test copy, and the AI answer engines are still shut out. This demo crawls the new WordPress site before launch, shows which old addresses would lose visitors and why, fixes each fault, and refuses to approve the launch until none is left. The company, pages, visit numbers and server log are invented.

## Try it

1. Press **Reset**, then **Run crawl**. The status reads **11 faults** and **7 of 8** old addresses are at risk.
2. Press **Approve launch**. It is refused because faults are still open.
3. On **/kubernetes-optimization/** press **Add a permanent redirect**. **Server answers** changes from **404** to **301 → 200**. Click the old address to land on the new page, then go back.
4. Under **AI and search crawlers** press **Allow OAI-SearchBot** and **Allow PerplexityBot**. Open **robots.txt as served** to see the two rules gone.
5. Press every remaining button in **What is wrong**, then **Approve launch**. The status reads **Launch approved**.

The sandbox is shared by all visitors. A free server that has been idle can take about a minute to wake.

## Why it is built this way

- Every verdict comes from fetching the served pages, redirects, sitemap and robots.txt, not from reading the database. What a crawler sees is what gets judged.
- Fixes change real WordPress content and settings, then the crawl runs again. A button cannot mark its own fault as solved.
- Search crawlers and answer engines must get in. Training crawlers are reported but do not block the launch, because that is the owner's decision.
- The canonical address is the public site, never the server that happens to render the page, so a test copy cannot claim the ranking.

## Technical details

- WordPress on PHP 8.3 and Apache, with SQLite through the official SQLite integration plugin so one container is enough.
- A custom plugin (audit rules, redirects, sitemap, robots.txt, REST routes) and a small custom theme (canonical, robots and JSON-LD tags).
- Two server-rendered Gutenberg blocks: an FAQ that emits `FAQPage` data and a savings calculator on the pricing page.
- Redirects and the crawler log are SQL tables queried through `$wpdb`. The desk is plain JavaScript and CSS.
- Tests: unit tests for the page parser, robots.txt rules and fault rules, and an end-to-end run against the built container that fixes every fault.
- Not included: WordPress sign-in (switched off in this public sandbox), live analytics, and measured Core Web Vitals. The speed check reads the main image's markup only.

```sh
docker build -t relaunch-search-gate . && docker run -p 8080:8080 relaunch-search-gate
```
