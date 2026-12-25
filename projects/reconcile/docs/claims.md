# Claims checked for README.md

- "**Lines over** shows 3 and **Recoverable** shows $45,400.00." | src/reconcile/data.py:80 | pressed Overcharged change order on the live page; cards read 3 and $45,400.00
- "The model reads lines, code judges prices." | src/reconcile/variance.py:60 | posted rows to /analyze; verdicts came from the two tables
- "On a first visit the page uses no model: a fixed pattern reads lines laid out like those in the samples." | src/reconcile/static/index.html:505 | live page analysed with method table
- "The claim-back figure is conservative." | src/reconcile/variance.py:78 | overcharged sample: masonry $52 against ceiling $42 gave $24,000
- "An unknown code goes to a person." | src/reconcile/variance.py:58 | pressed Ambiguous change order on the live page: 09 99 99 read unknown and was in the queue
- "Lines of $1,000 or more in recoverable money are reviewed." | src/reconcile/variance.py:30 | read of the constant and the needs_review rule
- "The extraction score covers only those samples, and only the pattern reader." | src/reconcile/evaluate.py:19 | GET /eval on the live site listed the three samples
- "units are not compared" | src/reconcile/variance.py:54 | read of _classify, no unit comparison except the LS rule

## Not run

- Step 5 (editing a price by hand) was run as a POST of edited text, not by typing in the page.
- **Use LLM extraction** was not switched on in the page.

## Pictures

Pending.

## Unsure

None.
