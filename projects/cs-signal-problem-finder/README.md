# cs-signal-problem-finder

A customer-success platform has the answer to "what should we build next" sitting in its own usage data, long before anyone files a ticket. This app reads 40 sample customer accounts (usage, exports, playbooks, contact changes, hand-edited health scores) and does three jobs a product engineer has to do without waiting to be asked.

**Live demo:** https://cs-signal-problem-finder-demo.tanglement.ai

## Try it (about 3 minutes)

1. Open the page. The four problems are already ranked by ARR at risk, how many accounts show it and how little work it takes to fix. Each shows how many tickets were filed about it: almost none, which is the point.
2. Read the evidence under the top problem. It is counted from the account data, not written by hand.
3. In step 2 press **Check against the data** on each of the three product requests. Two are pushed back with the numbers that contradict them and a smaller alternative; the third (alert on a contact change) is supported.
4. In step 3 press **Pilot on 3 accounts** under a problem. The result gives the metric before and after, how confidence moved, and a decision: ship wider, iterate or kill. The playbook digest ends as **kill**: the demo stops work that did not move the number.

## What is real and what is simulated

- Real: the problem detection, the ranking, the request checks and the decision rule, all plain TypeScript functions over the account list, covered by tests.
- Simulated: the 40 accounts are generated from a fixed seed with invented company names, and the pilot results are fixed numbers per problem, not measurements from live customers.

## Why it is built this way

- Each problem needs a stated "stop if" condition up front, so a call made on incomplete information can be reversed cheaply.
- A request is checked against counts, so a disagreement with a product manager carries numbers rather than opinion.
- No dependencies and no database: Node 22 runs the TypeScript directly, the page is one file, and the container needs about 128 MB.

## Technical details

- Node 22 with type stripping, `node:http`, TypeScript 5.7 for `tsc --noEmit`. The front end is plain browser JavaScript (no React).
- Routes: `GET /health`, `GET /api/problems`, `GET /api/requests`, `GET /api/requests/:id`, `POST /api/pilot/:id`.
- Run: `npm install && npm start` (port 8080, or `PORT`). Test: `npm run typecheck && npm test`.
