# Claims

- "The arithmetic is checked, and a failed check means review. Item rows are multiplied and added up, subtotal plus tax is compared with the total, a check's words are compared with its figures, and W-2 boxes 4 and 6 are compared with their rates. An invoice due before its date is flagged too. Limit: item and total sums allow a difference of 1 cent and W-2 boxes 2 cents, and a W-2 with a changed box 1 still reads OK." | src/document_to_json/parsers/w2.py:23 | the check and W-2 samples gave needs_review with the expected figures; receipt with Total 16.30 gave needs_review; a corrected W-2 with box 1 set to 1.00 read ok
- "A document of unclear type is rejected. The type is picked by signature words such as "pay to the order of". Text that matches no type, or two types, gets no fields. Limit: a receipt that does not say "receipt" is unknown." | src/document_to_json/transform.py:29 | receipt plus an INVOICE line gave rejected with both types; receipt with the RECEIPT line removed gave "unknown document type"
- "Money is handled as a decimal. Amounts are read as Python Decimal values and sent back as strings such as "61.30". Limit: item quantities are whole numbers." | src/document_to_json/transform.py:52 | transform() of the receipt sample returned total '61.30' as str, unit_price '9.49', quantity 2 as int
- "Fill the text box with one of five invented documents" | src/document_to_json/samples.py:3 | counted the sample buttons on the live page and in SAMPLES
- "Press Run batch of 500." | src/document_to_json/static/app.js:79 | pressed it on the live page: 500 documents, 300 OK, 200 need review, 0 rejected
- "Known failures: some input passes these limits and gets a 500 error, such as an item quantity of 5,000 digits." | src/document_to_json/parsers/items.py:25 | second reader sent the receipt sample with such a row to the running app: HTTP 500
- "In a batch, the whole batch then fails." | src/document_to_json/app.py:89 | only BadDocument is caught for one batch item; second reader saw a batch with a lone surrogate return 500

## Not run
- `docker build`: not printed under Run it, not run.
- Try it: the earlier session ran the steps on the live address; this session could not reach it, and a second reader walked all five steps in a headless browser on a local copy. Upload PDF was run only by the tests.
- Run it block: run in a copy of the folder; gunicorn was started with `-b` rather than `--bind=`, the same setting.

## Pictures
pending: docs/main.webp and docs/after.webp are added by a script later.

## Unsure
none
