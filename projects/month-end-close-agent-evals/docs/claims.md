# Claims

- "The release gate runs known answers." | src/close_evals/evaluate.py:26 | live and pytest: unticking reference matching blocked the release, 8 of 9 pass
- "Nine tasks each have an expected outcome, most also have items the agent must find, and one failing task blocks the release." | src/close_evals/evaluate.py:33 | python -m close_evals.evaluate printed nine passes; pytest test_dropping_a_habit_blocks_the_release
- "Accounting judgement is written as checks." | src/close_evals/agent.py:139 | live journal showed the checks table with five rows for a reconciliation
- "Code does the sums." | src/close_evals/memo.py:28 | memo.unsourced on wrong amount returned it; on swapped amounts, "nine thousand dollars" and "[$999,999]" returned nothing, so the limit is stated
- "The write tool is refused over MCP." | src/close_evals/tools.py:38 | tools.mcp tools/call of post_journal_entry with an approver argument added: isError, "needs a named approver"
- "Five habits you can switch off to make a worse agent" | src/close_evals/agent.py:12 | counted the fields; pytest drops each in turn
- "Large items: with all habits on, a bank line that is missing from the books and is $5,000 or more is flagged for review." | src/close_evals/agent.py:83 | read the code; pytest ask_over_materiality case
- "Run the eval gate on all tasks" | src/close_evals/evaluate.py:26 | live report listed 9 tasks; the words are the page's own heading

## Not run

- None of the Try it steps. All were run on the live address on 2026-12-25, step 3 by reading the table.

## Pictures

pending

## Unsure

none
