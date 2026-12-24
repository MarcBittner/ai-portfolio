# Claims: dealer-prequal-desk

Run on a local copy with PostgreSQL 16: 13 Python tests and 3 Vitest tests passed. The page was walked in Chromium.

- "Ten copies of one request make one application." | src/desk/services.py:32 | "Send it 10 times at once": "Applications created: 1". Pressing "Get offers" twice made two applications, so the README says so
- "One deal gets one payment." | src/desk/models.py:54 | "Fund 10 times at once": "Payments made: 1", then 0 when pressed again. Eight parallel calls with the row lock removed: one funding row. Eight with the unique constraint dropped: one funding row
- "The server holds back funding until the documents are in." | src/desk/services.py:87 | `tests/test_api.py` posts to the fund address without documents: 409 naming "Proof of income"
- "A decline can come with a way to yes." | src/desk/credit.py:49 | Score 640: Flex Recreation answers "It would approve with $3,400 down", the two programs with a score problem give no amount. The test shows that $100 less is refused
- "All three programs decline and give a reason, and one names the down payment that would get a yes." | src/desk/credit.py:30 | Seen on the page with score 640
- "Set **Credit score** to 640 and press **Get offers**." | web/src/App.tsx:10 | An input to type. Declined, as described
- "A deal with the answers of three lending programs" | src/desk/credit.py:75 | Ran the rules on the seeded deals: Casey Holloway gets three offers. The deal in Try it gets two offers and one refusal. The words fit both, so either can be the picture

## Not run

- The live address: this network refuses it. The Try it steps were done on a local copy.
- The Docker image: no Docker daemon here. The printed commands were run against a local PostgreSQL instead.

## Pictures

Pending. `docs/main.webp` and `docs/after.webp` are linked and are taken later by a script.

## Unsure

Nothing left. Sentences that could not be shown were deleted.
