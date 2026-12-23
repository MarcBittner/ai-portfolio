# roof-quote-to-erp

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://roof-quote-to-erp-demo.tanglement.dev

![quote screen with a priced roof system](docs/screenshot.png)

A company that makes roofing systems quotes in Salesforce and ships from an ERP system such as JD Edwards or SAP. Three things go wrong there: a roof gets quoted that cannot be warranted, one order gets booked twice, and partner code breaks when data arrives in bulk. This desk shows each one and what stops it. Accounts, prices and rules are invented.

## Try it

1. On **1. Quote**, set **Warranty** to **30 years**. The quote is blocked because the membrane is too thin.
2. Set **Membrane** to **TPO 80 mil**. The bill of materials and price waterfall return. Tick **Approvals received**, then press **Turn quote into order**.
3. On **2. Send to ERP**, pick **ERP saves the order, the reply is lost**, clear **ERP checks the order key before creating**, press **Send order**, then **Run reconciliation**. The customer would be shipped twice.
4. Press **Clear all orders**, tick the box again, press **Send order** and **Run reconciliation**. The two systems agree.
5. On **3. Review partner code**, press **Review code**. The partner's handler is sent back with each finding and its line. Press **Load reworked handler** and **Review code** to compare.

## Why it is built this way

- One order key travels from Salesforce to the ERP. A lost reply cannot be told apart from a lost request, so the retry has to be safe.
- Each kind of data has one system of record. The ERP never reprices a quote, and Salesforce never invents an item number.
- Code review reads a parsed syntax tree, not text. A query in a `for` header runs once and is not flagged; the same query in the loop body is.
- A bad part number goes to a person at once. Retrying it would only delay the answer.

## Technical details

- Screens are Lightning Web Components (open source `lwc`), compiled with Rollup and served by a small Node 22 server.
- Pricing and configuration rules are in `src/lib/pricing.js`. The ERP, the middleware and the retries are simulated in the browser in `src/lib/erp.js`.
- Partner code review (`src/lib/review.js`) uses `@apexdevtools/apex-parser`. It checks a short list of rules and runs nothing.
- `force-app/` holds the Salesforce side as Apex: the reworked bulk-safe handler, its trigger, the discount calculation and a test class. CI parses these files. They have not been run in a Salesforce org, and the platform event and custom fields they use are not included.
- Tests: `node --test` for pricing rules, retry and duplicate handling, review findings and Apex syntax.
- Not included: a real Salesforce or ERP connection, Revenue Cloud Advanced objects, sign-in, saved data.

```sh
npm ci && npm run build && npm start   # then open http://localhost:8080
```
