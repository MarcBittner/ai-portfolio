# ad-breakeven-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://ad-breakeven-desk-demo.tanglement.dev

![ad breakeven desk screen](docs/screenshot.png)

A merchant who sells straight from ads has to know two things fast: is this ad safe to run, and does it make money. This desk drafts ad copy from a product sheet, blocks claims the sheet does not support, and marks each ad Scale, Stop or Keep testing against the real margin of the offer. The product and every ad result are invented.

## Try it

1. Read ads **A6** and **A7**. Both are marked **Blocked** with the words that broke a rule. Press **Rewrite blocked drafts** and both become **Ready**.
2. Press **Run 5 days**. Each ad gets spend, orders, cost per order and a call. A3, the first order offer, reads **Scale**. A1 and A5 read **Stop** and spend no more.
3. Press **Write next batch from winners**, then **Run 5 days** again. A new ad from the winning angle joins the table.
4. Change **Price ($)** to 29. **Breakeven cost per order** falls from $28.27 to $14.04 and every ad turns to **Stop**.
5. Under **Check your own line**, press **Check line** on the sample, or type your own **Headline** and **Ad text**.

## Why it is built this way

- Ads are judged against margin after product cost, shipping, card fee and expected upsell, because revenue per ad spend can look healthy while each order loses money.
- A call is made only when the whole likely range of cost per order sits on one side of breakeven. A few lucky orders do not move budget.
- Claim checks are plain rules in code, not a model, so the same line always gets the same answer and the reason can be shown.
- The writer assembles copy from the product sheet. A language model could replace it without changing the check or the test.

## Technical details

- TypeScript on Node 22, standard library HTTP server, React 18 bundled with esbuild.
- The server stores nothing: the page sends its ads and results with each request, so visitors do not affect each other.
- The simulator has a hidden order rate per angle and is seeded, so a run repeats exactly. The judging code never reads those rates. The range is a 90 % Wilson interval. Checking it every day makes early calls less reliable than 90 %.
- Tests cover the margin arithmetic, the claim rules, rewrites, each call, the next batch, and a five day run over the API.
- Not included: a language model, a live ad account, image or video, saved history.

```sh
docker build -t ad-breakeven-desk . && docker run -p 8080:8080 ad-breakeven-desk
```
