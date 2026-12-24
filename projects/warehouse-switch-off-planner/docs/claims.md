# Claims and where they are backed

- "Moving 34 of 46 tables switches the old warehouse off 3 days before the license renews." | tests/test_api.py:33 | opened the page in the container: 34 of 46, May 31 against June 3
- "Moving everything would miss that date and cost one more license." | tests/test_api.py:33 | same page: June 17, $874,561 with the license in it
- "The date looks better, but four tables that finance reads once a year would be lost." | tests/test_api.py:48 | pressed the button: May 21, red notice with 4 tables (one of them fills another)
- "The table comes back with the two big ones that fill it, and the plan is one day late." | tests/test_api.py:41 | pressed the button: 37 tables, June 4
- "It follows each query in the log back through views and jobs to the first table." | src/switchoff/plan.py:102 | worked out by hand for six tables, a view, a procedure and a circle in tests/test_plan.py
- "Only lines marked as readers count, so a monitor that touches each table does not keep it alive." | tests/test_api.py:53 | the sample's monitor counts 46 tables each month, and 12 of them stay behind
- "What the log cannot show becomes a question." | tests/test_plan.py:125 | the sample's pricing analysts run SQL built as text, and are named on each table that stays behind
- "Code refuses names and numbers that are not in the SQL, and words about whether the table is needed." | src/switchoff/question.py:50 | eight wrong sentences in tests/test_api.py:148, each refused. Names are found by a dot or an underscore; the words come from a list
- "It cannot tell a wrong description made of right names." | src/switchoff/question.py:50 | read the code
- "With up to 12 readers the planner finds the best of all orders." | src/switchoff/plan.py:275 | tests/test_brute_force.py tries each order of random warehouses and finds none better
