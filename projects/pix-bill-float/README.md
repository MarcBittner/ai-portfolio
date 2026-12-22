# pix-bill-float

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://pix-bill-float-demo.tanglement.dev

Pay a small business's bill by Pix now, repay within 10 days. A working-capital (*capital de giro*) flow for micro and small businesses in Brazil, where a supplier is due today and the sales that cover it arrive over the next week.

All businesses, codes and money are synthetic. Nothing is sent anywhere. The fee and limit formulas are invented for the demo.

## Try it (about three minutes)

1. Choose **Padaria Aurora**. Its supplier invoice is already in the Pix *copia e cola* box. Press **Check the bill**.
2. Read the decision: every rule it passed, the fee, and the cash-flow chart. Paying from cash today goes below zero; repaying within 10 days does not.
3. Press **Pay with one tap**, then **Tap again**. There is still one Pix and one ledger entry.
4. Press **+7 days**, then **Repay by Pix**. The bank notice arrives twice, the money moves once, and the limit rises.
5. **Start over**, pay with a 4-day term and press **+7 days** without repaying: the payment goes overdue and new credit pauses.
6. Try **Studio Lia** to see a decline, with the rule that failed. Change a digit in any code to see it refused.

## Why it is built this way

- **The rules decide, the model only rewords.** "Explain in plain words" sends the finished decision to a language model. Amounts are swapped for tags before the model sees them; if it drops a tag or adds a number, its answer is thrown away and the rules text is shown. The screen says which one you are reading.
- **A tap is safe to repeat.** Phones on bad networks retry. Each payment carries a request key, and each bank notice an end-to-end id.
- **Money is whole centavos in a double-entry ledger**, so rounding cannot create or lose any.
- **A declined or overdue business is told why**, and collection sends a set reminder before the due day instead of repeated messages.

## Technical details

TypeScript on Node 22, no runtime dependencies. A static page talks to a small JSON API.

| File | What it does |
| --- | --- |
| `src/brcode.ts` | Pix BR Code (EMV fields, CRC16) parse and build |
| `src/credit.ts` | Limit, fee, 10-day terms, explainable checks |
| `src/session.ts` | Idempotent payment, repayment webhook, reminders, overdue |
| `src/ledger.ts` | Balanced double-entry postings |
| `src/cashflow.ts` | 14-day projection with and without credit |

```
npm ci && npm run typecheck && npm run build && npm test
PORT=8080 npm start
```

`LLM_GATEWAY_URL` (optional) points at an OpenAI-compatible endpoint; without it the rules text is used. State is in memory, per visitor, and resets on restart. A real service would keep the request keys and ledger in a database and verify the bank's webhook signature.
