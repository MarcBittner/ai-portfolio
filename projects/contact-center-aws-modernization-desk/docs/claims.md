# Claims

- "The first section shows 9 problems and $2,049 a month." | src/ccdesk/plan.py:14 | live demo heading "9 problems found, $2,049 a month"
- "**Monthly after** reads $1,418, **EKS nodes** reads 6 and **Standards check** reads Pass." | src/ccdesk/plan.py:25 | live demo cards after Plan the migration
- "The plan moves to us-gov-west-1 with 3 zones, 35 days of backups and 16 nodes, at $2,152 a month." | src/ccdesk/plan.py:18 | live demo cards with health and 3x
- "The page reports 7 problems with their fixes, and says the merge is refused." | src/ccdesk/standards.py:74 | live demo: "Blocked: 7 problems, merge refused"
- "Code checks the draft's money and region." | src/ccdesk/ai.py:18 | ai.problem on the template with "$1,418.99" and with "Uses 40 nodes." returned no problem, as the limit says
- "The draft has to mention rolling back." | src/ccdesk/ai.py:28 | ai.problem on the template plus "Do not roll back." returned no problem
- "A failed check shows a fixed template." | src/ccdesk/ai.py:53 | pytest test_note_rejects_invented_figures; POST /api/note with no gateway returned the template; review_note with a None reply raised TypeError
- "The Terraform and the prices come from plain code, not from the model." | src/ccdesk/plan.py:142 | read build(): no call to ai
- "Six migration waves follow, each with a cutover, a check before going on and a rollback." | src/ccdesk/plan.py:115 | live demo: six rows in the waves table

## Not run

- Terraform plan, validate and apply: no terraform binary here.
- A model draft from a local gateway: none here. The live demo showed the template with the reason "Model draft repeated the fact list instead of writing a note".
- The run block's last command was run on another port (9311); the Try it steps were done on the live address.

## Pictures

pending

## Unsure

