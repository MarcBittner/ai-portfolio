# Claims in the README and what backs them

- "Read the advice: 6 of 7 divisions can load, up to 58 of 68 people, and Rigging waits." | web/test/sample.test.ts:91 | `npm test`, and added up by hand: 7 + 19 + 10 + 6 + 8 + 8 = 58
- "Below it, the HR sheet says 64 people, payroll 56, the contractor ledger 11, logins 68." | web/test/sample.test.ts:91 | `npm test`, and the sheet by hand: 68 lines, less 1 copy, less 3 with an end date before 9 March
- "All seven fit, with three people held out and paid by hand." | web/test/sample.test.ts:91 | `npm test`, and the change made on the page
- "Payroll now says $85,000, so your answer is open again and the card says why." | web/test/sample.test.ts:31 | `npm test`, and the button pressed on the page
- "Asking again would push a division out, so Tessa's card says to hold out." | web/test/sample.test.ts:46 | `npm test`, and the button pressed on the page
- "It holds 14 people from Finance and Admin and from Sound." | web/test/sample.test.ts:91 | `npm test`, and the rows counted in the downloaded file
- "Paste, open or edit any of the five CSV files, with the line number of a value that could not be read" | web/src/Exports.tsx:21 | each of the five files opened on the page; an unreadable amount, an empty file, wrong columns, a repeated number and 1,000,001 characters tried on payroll
- "Three days a week at $95,000 is $57,000 in payroll, and $100,800 is $90,000 with 12% super." | web/test/roster.test.ts:61 | `npm test`, and by hand: 95,000 x 0.6 and 90,000 x 1.12
- "At most one in ten of a division may be held out, and nobody who may have left." | web/test/sample.test.ts:82 | `npm test`, and 150 random weeks of changed files, answers and holds
- "Staff data stays in the browser." | src/loaddesk/main.py:12 | `pytest`, and the server log read after a full walk: page files and `/health` only
- "The plan is compared with trying every combination on 300 random weeks." | web/test/plan.test.ts:37 | `npm test`
