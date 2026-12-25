# Receipt to card charge matcher

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://receipt-card-matcher-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![PHP](https://img.shields.io/badge/PHP-777BB4?logo=php&logoColor=white)](https://www.php.net/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)

A company pays by card, and somebody has to prove what each charge was for. This app
reads the text of scanned receipts and attaches each one to its card charge. When the
match is not clear, it says why and asks a person.

**Live demo: [receipt-card-matcher-demo.tanglement.dev](https://receipt-card-matcher-demo.tanglement.dev)**

All cardholders, merchants and receipts are invented.

![Receipts with their match status and one receipt under review](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/receipt-card-matcher/docs/main.webp)

## Try it

1. Press **Reset sample data**. The counters read 4 matched, 5 need you, 6 charges with no receipt and 4 ready for accounting.
2. Press receipt R4 in the list. It waits because the card was charged 16.74 more than the printed total. Press **Read with AI**. The message says whether the model's reading was accepted, or why the old one stays.
3. In **Test a wrong reading: total** type 48.00 and press **Check it**. It is blocked, because the receipt's total line says 84.74.
4. In **Why** type "Tip written on the slip". If the **Card charge** box is empty, choose TX-1004. Press **Attach to charge**. R4 reads **Approved by you** and 5 charges are ready for accounting. Press **Import card feed**: 0 charges are added and 10 are already there.
5. Press **Export to accounting**. A journal appears with a debit and a credit for each of the 5 charges. Press it again and nothing new is exported.

## What it does

| Part of the screen | What it does |
|---|---|
| Totals | Matched, waiting for you, charges without a receipt, ready to export |
| Receipts and the open receipt | The scanned text, the fields read from it, and why it waits |
| Card charges | Imported transactions with their account code and receipt |
| Import card feed | Takes comma-separated rows, up to 200 at a time |
| Scan a receipt | Takes pasted receipt text and tries to match it |
| Accounting export | Makes a journal you can download |

## How the AI is kept honest

- **A model reading must be backed by the receipt.** The total must equal the total line, and the date must appear in the text. The currency is compared with the plain parser's, after a model currency other than EUR, GBP or CAD is taken as USD. Limit: the merchant check is loose and can pass a name that is not on the slip as a word.
- **Automatic matching needs one clear charge.** Amount and currency must agree, the dates be at most 3 days apart and the merchant's first word, cut to the letters a to z and digits and at least 4 long, be in the card line cut the same way. Limit: it counts charges still without a receipt, so a twin is clear once the other is taken.
- **Attaching by hand needs a written reason.** A receipt that waits can be attached to a charge without a receipt once a reason is typed. Limit: the reason is not judged, the amounts may differ, and rejecting a receipt needs no reason.
- **An exported charge is locked.** It is left out of later exports and its receipt can no longer be changed. Limit: resetting the sample data clears this.

![A wrong total being blocked on the receipt under review](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/receipt-card-matcher/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  UI[React page] -->|JSON| API[PHP API]
  API --> Reader[Text reader and checks]
  API --> Match[Matching rules]
  API --> Books[Journal export]
  API -->|optional| Model[Language model]
  Reader --> DB[(Database file)]
  Match --> DB
  Books --> DB
```

## Stack

| Part | Used |
|---|---|
| API | PHP, `>=8.3`, with no framework |
| Database | A file, through `pdo_sqlite` |
| Page | React 18, TypeScript, Vite |
| Tests | PHPUnit, Vitest |
| Model | A chat completions endpoint that needs no key, if one is set |

## Run it

You need PHP `>=8.3` with `pdo_sqlite`, Composer and Node 22. From this folder:

```sh
bash -c "composer install"
bash -c "php src/seed-cli.php"
cd web && npm ci && npm run build && cd ..
bash -c "php -S 127.0.0.1:8080 -t public public/index.php"
```

Then open http://127.0.0.1:8080. To use a model, set `LLM_GATEWAY_URL` before the last
command. Without it, or when it gives no usable answer, the reading stays as it was.

## Technical details

- **Input:** receipts arrive as the text a scanner produces. Taking pictures of receipts and reading text from them are not included.
- **First reading:** the merchant is the first line, the total comes from a line that starts with a total word, and the currency is USD unless EUR, GBP or CAD stands as a separate word.
- **Second copies:** when a receipt is matched and a lower-numbered one already has the same merchant name, date, total and currency, it is held for a person.
- **Privacy:** there is no sign-in, visitors of the live demo share the data, and the receipt text is sent to the model when **Read with AI** is pressed.
- **Tests:** they cover matching, the reading checks, import, export, locking and the counters.
- **Not included:** several companies, and a live bank or accounting connection.
