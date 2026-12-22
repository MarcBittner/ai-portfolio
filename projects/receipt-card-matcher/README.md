# receipt-card-matcher

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://receipt-card-matcher-demo.tanglement.dev

![receipts, their match status, and the receipt under review](docs/screenshot.png)

A company pays with cards, and somebody has to prove what each charge was for. This app imports the card transactions, reads the scanned receipts and attaches each receipt to its charge. It does that alone only when the match is certain. Tips, foreign currency, twin charges and second copies go to a person with the reason written out. The data is invented.

## Try it

1. Press **Reset sample data**. The counters read 4 matched, 5 need you, 6 charges with no receipt and 4 ready for accounting.
2. Click receipt **R4**. It is waiting because the card was charged 16.74 more than the printed total. Press **Read with AI**. The app says the model's reading was checked against the receipt and accepted, or why it was not used.
3. In **Test a wrong reading: total** type `48.00` and press **Check it**. It is blocked, because the receipt's total line says 84.74.
4. In **Why** type `Tip written on the slip` and press **Attach to charge**. R4 reads **Approved by you** and 5 charges are ready for accounting. Press **Import card feed**: 0 charges are added and 10 are already there.
5. Press **Export to accounting**. You get a journal with a debit and a credit for each of the 5 charges. Press it again: there is nothing new to export.

## Why it is built this way

- A language model reading is a suggestion. It replaces the current reading only when the total, date, merchant and currency are all backed by the receipt text.
- Automatic matching needs the same amount, currency and merchant within three days, and exactly one such charge. Anything less is a person's decision, and that person has to write a reason.
- Card feeds get retried, so a charge is keyed by its transaction id and importing it twice adds nothing.
- An exported charge is locked, so accounting never receives it twice and nobody edits it afterwards.

## Technical details

- PHP 8.3 JSON API with no framework, SQLite through PDO with prepared statements.
- React 18 and TypeScript, built with Vite.
- Receipts arrive as the text a scanner produces. Image capture and OCR are not included.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it, or when it does not answer, the plain line parser's reading stays.
- Tests: PHPUnit covers matching, the reading checks, import, export and locking. Vitest covers the counters. Both run in CI.
- Not included: sign-in, several companies, a live bank or accounting connection. Data resets on restart and visitors share it.

```sh
docker build -t receipt-card-matcher . && docker run -p 8080:8080 -e LLM_GATEWAY_URL receipt-card-matcher
```
