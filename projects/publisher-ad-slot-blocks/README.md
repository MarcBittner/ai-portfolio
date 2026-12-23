# Publisher ad slot blocks

[![ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg?branch=main)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://publisher-ad-slot-blocks-demo.tanglement.dev

![A news article with a slot bench above it: layout shift 0.001, four bidders with the winner highlighted, and a filled ad slot](docs/screenshot.png)

A sports, lifestyle or business news site earns money from ads, and ads that arrive late push the story down while someone is reading it. This is a small WordPress site with custom Gutenberg blocks that hold each ad's space in advance, so you can see the difference. The publication, stories, bidders and prices are invented.

## Try it

1. Open the page. **Layout shift (CLS) on this load** reads close to 0 and the table shows which bidder won and why the others did not.
2. Untick **Reserve ad space** and press **Load ads**. The story jumps when the ads arrive, the number goes up, and both readings sit side by side.
3. Open **Slot settings**, set **Bidder timeout (ms)** to 1500 and press **Load ads**. Slowpoke Network now gets in and wins, and the ads arrive 600 ms later.
4. The page reloaded, so open **Slot settings** again. Set **Floor price ($)** to 5 and press **Load ads**. No bid qualifies, so the slot shows a house ad.
5. Scroll to **More for you** and press **Business**. Business stories move to the top of the list.

## Why it is built this way

- Each slot prints its own CSS height for phone, tablet and desktop on the server, so the space exists before any script runs.
- Slot sizes come from a fixed list. A size from the address bar or the editor that is not on the list is replaced, so it can never become free text in CSS or HTML.
- Both blocks are rendered by PHP, so a change to the markup reaches old articles without editing them.
- The slot rules and story ranking are plain PHP functions with no WordPress calls, so they are tested without a running site.

## Technical details

- WordPress on PHP 8.3 and Apache. SQLite replaces MySQL, and the site is installed fresh on every start.
- `plugin/`: two blocks with `block.json` (`asb/ad-slot`, `asb/more-stories`), their editor script, the auction and the jQuery that fills slots and reads the browser's layout-shift entries.
- `theme/`: a mobile-first theme written for this demo, with escaped output, a skip link and a page description.
- The auction follows the header bidding pattern (ask all, time out, apply a floor) with invented bidders inside the page. It does not call Prebid.js or Google Ad Manager.
- Login, admin and XML-RPC are closed on the public site, so the block editor is not part of the live demo.
- Layout shift can be measured in Chrome and Edge. Other browsers say so on the page.
- Tests in CI: PHP syntax check, PHP tests for the slot rules and ranking, Node tests for the auction, then the built image is started and the article checked.

```sh
docker build -t ad-slot-blocks . && docker run -p 8080:8080 ad-slot-blocks
```
