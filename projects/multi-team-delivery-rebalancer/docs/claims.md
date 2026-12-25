# Claims

- "The findings show two teams over capacity, a late handover and a short testing window." | src/rebalance/domain.py:52 | live page: four findings
- "It is marked BLOCKED and the reasons are listed." | src/rebalance/domain.py:102 | live page: BLOCKED with four failed checks
- "**Code does the sums.**" | src/rebalance/domain.py:52 | read analyze(): no model call
- "**A proposed change is checked.**" | src/rebalance/domain.py:102 | read validate(); ./evaluate guard 6/6
- "A lender keeps capacity about 10% or more above its committed work, a cut is at most 30% of a loaded team's work, testing starts at most two weeks early, and the result must have no blocking finding." | src/rebalance/domain.py:102 | read validate()
- "The limit: a team loaded to exactly 100% passes." | src/rebalance/domain.py:57 | rule plan passes with Platform API at 100%
- "**The rules answer when the model cannot.**" | src/rebalance/kit.py:61 | read propose()
- "No gateway, no reply or two unreadable replies lead to the rule planner, and the page says so." | src/rebalance/kit.py:61 | tests/test_app.py fallback test and read propose()
- "The limit: some oddly shaped replies fail the request." | src/rebalance/domain.py:163 | a change with cut team none and cut weeks 5 on the fitting case raised KeyError
- "a change that failed a check is refused." | src/rebalance/api.py:90 | live page: approve of the risky change refused
- "There is no login and no approver name, and the audit line records only an ID, the source and the change." | src/rebalance/api.py:93 | read approve()
- "**The rule planner:** it is a simple step-by-step rule, and it can produce a change that fails the checks on numbers you type in." | src/rebalance/domain.py:124 | read rule_proposal(): greedy, one lender
- "**A failed model change gets a second try.**" | src/rebalance/kit.py:65 | read propose(): loop of two
- "There are two tries in all, and a second readable change that fails is shown as blocked." | src/rebalance/kit.py:78 | tests/test_app.py: blocked, tries 2

## Not run

- A model change that passes: the live model change tried was blocked.

## Pictures

- docs/main.webp and docs/after.webp: pending, added later by script.

## Unsure

- None.
