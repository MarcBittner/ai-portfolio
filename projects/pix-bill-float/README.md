# pix-bill-float

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://pix-bill-float-demo.tanglement.dev

![an approved supplier bill with the cash forecast for 14 days](docs/screenshot.png)

A small business in Brazil has a supplier to pay today and the sales that cover it arrive over the next week. This demo pays the bill by Pix (instant bank transfer) now and collects within 10 days, showing why each request is approved or refused. All businesses, codes and money are invented.

## Try it
1. Press **Padaria Aurora**, then **Check the bill**. You see the decision, each rule it passed, the fee and a 14-day cash chart.
2. Press **Pay with one tap**, then **Tap again (simulate a double tap)**. There is still one payment.
3. Press **+7 days**, then **Repay by Pix**. The bank notice arrives twice, the money moves once and the limit goes up.
4. Press **Start over**, drag **Repay in** to 4 days, press **Check the bill**, **Pay with one tap** and **+7 days**. The payment goes overdue and new credit pauses.
5. Press **Studio Lia**, then **Check the bill** to see a refusal and the rule that failed. Change one digit in the code and check again: it is rejected as altered.

## Why it is built this way
- **Rules decide, the model only rewords.** Amounts are hidden from the model behind tags; if it drops one or adds a number, its text is discarded.
- **A tap is safe to repeat,** because phones on bad networks retry. Each payment and each bank notice carries its own key.
- **Money is whole centavos in a double-entry ledger,** so rounding cannot create or lose any.
- **A refused or overdue business is told why,** and reminders follow a set schedule instead of repeating.

## Technical details
- TypeScript on Node 22, no runtime dependencies. A static page talks to a small JSON API.
- `brcode.ts` reads and builds Pix codes, `credit.ts` holds limit, fee and checks, `session.ts` payments, repayment notices and reminders, `ledger.ts` postings, `cashflow.ts` the forecast.
- **Explain in plain words** uses an OpenAI-compatible endpoint set by `LLM_GATEWAY_URL`; without it the rules text is shown.
- Tests cover codes, decisions, repeated taps and notices, the ledger and the API.
- Not included: real Pix or bank links, signature checks on bank notices, a database. The fee and limit formulas are made up. State resets on restart.

```sh
docker build -t pix-bill-float . && docker run -p 8080:8080 pix-bill-float
```
