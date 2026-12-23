# Student loan program desk

[![ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg?branch=main)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://student-loan-program-desk-demo.tanglement.dev

![An approved application with its lending disclosure, and a disbursement refused because the borrower can still cancel](docs/screenshot.png)

A college that lends to its own students needs one place where its finance team can decide applications, pay out loans, take payments, follow up late borrowers and report on the whole book. This demo is that desk, from application to collections. It refuses the steps lending rules forbid, such as paying out while the borrower can still cancel. All people, schools, loans and figures are invented.

## Try it

The first visit after a quiet spell can take up to a minute. **Reset demo data** puts everything back.

1. Press **Reset demo data**. On **Applications**, click **Dana Whitfield**, then **Run decision**. You see each rule with its evidence, an approval for $18,000.00 and the Truth in Lending disclosure.
2. Press **Record borrower acceptance**, then **Send final disclosure**. It is refused because self-certification is missing. Press **Record self-certification**, then **Send final disclosure** again.
3. Press **Disburse**. It is refused and names the first allowed date, 2026-12-07. Put that in **Disbursement date** and press **Disburse** again.
4. Open **Servicing and collections** and click **Eli Brandt**. Press **Post payment**, then press it again. The second press changes nothing because the processor reference was already posted.
5. Open **Program settings**, set **Minimum credit score** to 705 and press **Preview impact**. It lists the two undecided applications that would change, before anything is published.

## Why it is built this way

- **Balances are rebuilt from the ledger.** Principal, interest, days past due and the report all come from the same payment rows, so they cannot drift apart. The report shows the tie-out difference.
- **Program settings are versioned.** Each decision records the version it was made under, so publishing a new credit floor never rewrites why an earlier borrower was approved or declined.
- **Decision rules read a fixed list of facts.** Age, sex, marital status and other protected traits are not on the list, and a test checks that adding them changes nothing. Declines carry at most four specific reasons.
- **Refusals live in the server.** Self-certification, the cancel period, duplicate payments and the call attempt limit are enforced where the data is written, not by hiding a button.

## Technical details

Django 5 JSON API and a React 18 + TypeScript front end built with Vite, served by one Gunicorn process. SQLite, reset and reseeded at each start. Money is held in whole cents.

- `src/loandesk/rules.py`: decisions, APR (actuarial method), business days and ledger replay, with no database access.
- `src/loandesk/service.py`: the state changes and what blocks them.
- `web/src/`: one file per screen.

Tests cover the decision rules, reason limits, protected traits, APR and finance charge, business days, payment allocation and ageing, forbearance, the path from application to loan, duplicate payments, the call limit, program preview and versioning, and the report tie-out.

Not included: sign-in and roles, credit bureau, loan servicer and payment processor connections, document delivery, late fees, the 30 day acceptance expiry, and state-specific notice wording. The legal citations show where a rule comes from. This is a demo and not compliance advice.

Run it:

```
docker build -t loan-desk . && docker run --rm -p 8080:8080 loan-desk
```
