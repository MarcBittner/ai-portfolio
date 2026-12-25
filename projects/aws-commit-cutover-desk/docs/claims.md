# Claims and how each was checked

- "Press **Reset sample data**. Contract year 2 is $96,858 short on plan. Set **Slip open cutovers by** to **3 months**: it is now $537,858 short, and a banner reports the Oracle renewal of $640,000." | src/desk/model.py:101 | live page in Chromium
- "The year 2 shortfall falls to $461,858." | src/desk/model.py:107 | live page
- "It is refused, because one bank client has no error budget left." | src/desk/model.py:45 | live page refusal message
- "The renewal banner goes away and year 2 reads $150,142 over." | src/desk/model.py:101 | live page
- "It is $693,000 on paper and $546,142 off the total bill, and year 2 is short again." | src/desk/model.py:129 | live page
- "A saving counts only if the bill falls." | src/desk/model.py:108 | pytest test_saving_under_commitment_is_worth_less_than_on_paper (7 passed)
- "A missing check cannot be overridden by a reason." | src/desk/model.py:55 | pytest test_spent_error_budget_needs_an_exception_but_gates_never_waive
- "The server refuses a cutover while one of the four boxes is empty." | src/desk/model.py:55 | pytest test_cutover_needs_every_gate
- "If a client of the service has below 25% left, its cutover needs a written reason of at least 10 characters." | src/desk/model.py:55 | local API: 9 characters refused, 10 accepted; pytest
- "The cutover month is paid twice." | src/desk/model.py:88 | read the code
- "An accepted change returns the whole recalculated state from the server." | src/desk/api.py:28 | read the code
- "**Time:** months run from 1 to 36, the sample sits at month 16 and the Oracle term ends at month 24. A service still on Oracle after that adds the renewal to year 3." | src/desk/model.py:107 | read the code
- "**Rollback:** only a cutover made in the current month can be rolled back." | src/desk/model.py:62 | pytest test_only_this_months_cutover_rolls_back

## Not run

- "live page" results in this file come from the earlier session of this batch. In the later session the network refused the live address; a second reader checked the Try it steps on a local server, clicked through in a headless browser.
- All Try it steps were run on the live address. The uvicorn command and the Dockerfile were not run. venv, install and pytest were run on a copy.

## Pictures

- Pending. A script adds docs/main.webp and docs/after.webp.

## Unsure

- Nothing kept that could not be tried or read in the code.
