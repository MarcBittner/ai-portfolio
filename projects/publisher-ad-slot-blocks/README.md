# News pages that do not jump when the ads arrive

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://publisher-ad-slot-blocks-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![PHP](https://img.shields.io/badge/PHP-777BB4?logo=php&logoColor=white)](https://www.php.net/)
[![WordPress](https://img.shields.io/badge/WordPress-21759B?logo=wordpress&logoColor=white)](https://wordpress.org/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A news site earns money from ads, but an ad that arrives late pushes the story down while someone
is reading. This small WordPress site holds the space for each ad in advance. You can switch that
off, load the page again, and compare the two readings.

**Live demo: [publisher-ad-slot-blocks-demo.tanglement.dev](https://publisher-ad-slot-blocks-demo.tanglement.dev)**

The publication, stories, ad companies and prices are invented.

![News article with the ad slot bench above it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/publisher-ad-slot-blocks/docs/main.webp)

## Try it

1. Open the page. The line **Layout shift (CLS) on this load** reads close to 0. The table shows one bidder as **won**, and why the other three did not win.
2. Untick **Reserve ad space** and press **Load ads**. The story jumps when the ads arrive and the reading goes up. Both readings are shown side by side.
3. Open **Slot settings**, set **Bidder timeout (ms)** to 1500 and press **Load ads**. The slowest bidder, which was too late before, now wins. The ads are placed after 1400 ms.
4. Open **Slot settings** again, set **Floor price ($)** to 5 and press **Load ads**. No bid is high enough, so the slots show a house ad.
5. Scroll to **More for you** and press Business. Two business stories move to the top of the list.

## What it does

| Part | What it does |
|---|---|
| Layout shift | The reading for this load, next to the last one with the other setting |
| Slot settings | Ad size for phone, tablet and desktop, bidder timeout and floor price |
| Bidder table | Price, answer time and result of each bidder |
| Advertisement | The slots in the article, filled by the winner or a house ad |
| More for you | Three other stories, the reader's section first |

## Why it is built this way

- **The space is there before any script runs.** The server prints the height of each slot for phone, tablet and desktop widths with the page. In Chromium the reading was 0.001 with it and 0.066 without. It works because the ad has the size that was reserved. A taller ad would still move the page.
- **A slow bidder does not hold the page for long.** The auction ends at the timeout, which is kept between 200 and 2000 ms. The price is a lost bid: at the default of 800 ms the highest offer arrives too late. If one bidder is late, the ads wait for the full timeout.
- **Slot sizes come from a fixed list.** A size in the web address that is not on the list is replaced by the default, so it does not reach the page as free text. A new ad size needs a code change.
- **Changing a story needs the admin password.** The sign-in page, the admin area and remote publishing answer with "forbidden" at their usual addresses. The rule has a gap: with a slash at the end, `/wp-login.php/` still shows the sign-in form, `/xmlrpc.php/` still takes remote publishing calls and `/wp-comments-post.php/` still stores a comment without a password. The block editor is not part of the demo. The WordPress data address still answers.

![The same page without reserved space, with both readings and the bidder table](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/publisher-ad-slot-blocks/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Article in WordPress] --> B1[Block: ad-slot]
  P --> B2[Block: more-stories]
  B1 --> R[slots.php: sizes and reserved height]
  B2 --> K[stories.php: ranking]
  R --> H[Page with space held]
  H --> A[auction.js: timeout, floor, winner]
  A --> S[slots.js: fills slots, reads layout shift]
```

The two blocks are rendered by PHP on the server. The rules in `slots.php` and `stories.php` are plain functions without WordPress calls.

## Stack

| Layer | Choice |
|---|---|
| Site | WordPress on PHP and Apache |
| Database | SQLite |
| Browser | JavaScript with jQuery |
| Tests | Plain PHP checks and the Node.js test runner |

## Run it

Needs Docker, and Node.js for one test file. Run from this folder, then open http://localhost:8080.

```sh
docker build -t ad-slot-blocks .
docker run -p 8080:8080 ad-slot-blocks
```

The tests:

```sh
docker run --rm -v "$PWD:/app" -w /app php:8.3-cli php tests/slots.test.php
node --test tests/auction.test.js
```

## Technical details

- **Privacy:** no visitor accounts and no ad tracking. The last readings stay in the browser tab's session storage. The settings travel in the web address.
- **Limits:** the reading needs a browser that reports layout shift, such as Chrome. Others show **not measurable in this browser**. The exact value depends on the screen.
- **Auction:** four invented bidders with fixed prices and answer times, inside the page. It does not call Prebid or a real ad server.
- **Data:** the site is installed again on each start, with a new random admin password.
- **Tests:** PHP checks for sizes, limits, reserved height and story order, and Node.js tests for the auction. The project's CI script also starts the image and checks the article.
- **Not included:** real ads, consent handling, reader history. The section in **More for you** is the one you press.
