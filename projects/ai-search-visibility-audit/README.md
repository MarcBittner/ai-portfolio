# ai-search-visibility-audit

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://ai-search-visibility-audit-demo.tanglement.dev

![audit screen with fourteen customer questions, the action for each and who each AI engine cites](docs/screenshot.png)

People now ask ChatGPT, Perplexity, Claude and Google AI Overviews what to buy, and a company's site is often missing from the answer. This audit takes the questions customers ask and shows which ones the engines can answer from the site, what stops them, and what to tell the developer and the copywriter. The shop (it sells home water filters), its pages and the citations are invented.

## Try it

1. Read the three numbers at the top: **2 of 14** questions can be read by every answer engine, **9** are lost to a robots.txt rule or JavaScript rendering, and the shop holds **8 of 56** citations.
2. In the row **does my tap water have lead**, press **Write brief**. The brief says which robots.txt rule shuts out PerplexityBot, what the writer should cover, and gives JSON-LD to add.
3. Under **Technical check**, replace the **robots.txt** text with the two lines `User-agent: *` and `Disallow: /cart`, tick **Pretend all page text is sent in the server HTML**, and press **Run audit**. The first number becomes **11 of 14** and the second **0**. Citations stay at 8, because a fix to the site does not show what the engines will cite next.
4. Under **Structured data**, keep the page `/products/under-sink-filter` and press **Validate JSON-LD**. It reports that the block is not valid JSON.
5. In that box, change `"price": "189", }` to `"price": "189", "priceCurrency": "USD" }` and press **Validate JSON-LD** again. It now reports a valid Product.

## Why it is built this way

- Pages are judged twice: by the text in the server HTML and by the text after JavaScript runs. Most AI crawlers do not run JavaScript, so an answer that appears only in the browser is invisible to them.
- robots.txt is read by its published rules (RFC 9309): a named bot's group replaces the `*` group, and the longest rule wins. A guess here would send a developer after the wrong line.
- Blocking GPTBot changes no action. It gathers training data, while other bots fetch pages for live answers, so it is a separate choice for the client.
- The brief is assembled from the audit results by fixed rules. Every line in it can be traced to a finding, and it never invents a product claim.

## Technical details

- JavaScript throughout: Node's built-in HTTP server and a plain HTML, CSS and JavaScript page. No packages.
- `src/robots.js` reads robots.txt, `src/jsonld.js` checks structured data, `src/audit.js` picks each question's landing page and action, `src/data.js` holds the invented site.
- JSON API: `POST /api/audit`, `/api/brief`, `/api/jsonld`. Nothing is stored.
- Page matching is by shared words, not meaning. JSON-LD checks cover a short list of required fields for a few types, not all of schema.org.
- Tests (`node --test`) cover the robots.txt rules, the JSON-LD checks, the action chosen for each case, the brief and the HTTP errors.
- Not included: crawling a real site, asking the engines for real citations, traffic data from analytics or Search Console, sign-in.

```sh
npm start   # then open http://localhost:8080
```
