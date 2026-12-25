# Claims

- "Code decides each verdict." | src/hpct/engine.py:25 | live: Re-collect EV-04 turned Q5 to Yes
- "A draft must cite evidence." | src/hpct/engine.py:123 | verify_draft: All good [EV-01] rejected for another answer
- "Unmatched questions are marked for a person." | src/hpct/engine.py:97 | live ISO question sent to a person; a FedRAMP card question routed to Q1
- "Counts controls whose evidence is all current, for SOC 2, PCI DSS 4.0 and GDPR or CCPA" | src/hpct/engine.py:85 | live scores 7 of 8, 7 of 9, 4 of 4
- "Answers nine customer questions from the controls, and marks those that need review" | src/hpct/data.py:77 | live: Q1 to Q9
- "All three framework scores drop." | src/hpct/data.py:38 | live Expire EV-02: -1, -1, -1

## Not run
- Nothing: the Run it block was run in a clean copy on Python 3.11 with the port changed; the page answered 200.

## Pictures
pending

## Unsure
none
