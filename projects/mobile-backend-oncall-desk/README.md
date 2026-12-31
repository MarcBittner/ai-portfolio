# Mobile Backend On-Call Desk

**Live demo:** https://mobile-backend-oncall-desk.demo.tanglement.ai

One evening on call for the Node.js backend behind a retailer's shopper app and store associate app. Everything is made up; the commerce side is a stand-in shaped like Salesforce OCAPI's published product document. No Salesforce, AWS or real retailer is behind it.

- A burst of gift-card balance checks against sliding-window limits per device, card range and account. Change a rule, replay the same traffic, and compare bots blocked, shoppers wrongly blocked and answer times. All counted from the run.
- A deletion request across accounts, orders, push tokens, CMS preferences, payment vendor and logs, with retries, records kept for a reason and made anonymous, and a proof paper only once a search of every system finds nothing.
- A contract check that holds back a changed commerce answer an older app version cannot read (`CHANGE=price-object npm run contracts` exits 1).
- A client note written by fixed code from the run.

Node.js 22, no packages. The balance system is modelled as a queue (2 at once, 130 ms each); state is per visitor, in memory.

```
npm test && npm start   # http://localhost:8080
```
