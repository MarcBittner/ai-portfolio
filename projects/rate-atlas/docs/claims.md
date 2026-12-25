# Claims

For the reviewer: each line is a sentence of the README, where the code backs it, and what was run.

- "Press **Office visit (99213)**. The cards show a lowest price of $92.40, a median of $133.25 and a highest of $151.00." | src/rate_atlas/store.py:80 | live demo: $92.40, $133.25, $151.00
- "Pick code 70450 in the list and press **Compare →**. The prices run from $488.00 to $1,950.00." | src/rate_atlas/store.py:80 | live demo: $488.00 to $1,950.00
- "**The model names fields, not values.** Its answer can only assign the seven known field names to columns, and code builds the rows, filling some blanks with defaults." | src/rate_atlas/assist.py:184 | live demo mapping by the gateway model; pytest
- "**A model is optional.** With no provider reachable, a table of column synonyms does the mapping, and it scores 1.0 on its small labelled set." | src/rate_atlas/assist.py:264 | ./run.sh eval: precision 1.0 recall 1.0 (offline); ./run.sh demo 4/4 rows
- "**Outliers are arithmetic.** On the sample data, a price 2.0 standard deviations or more from its code's average is flagged." | src/rate_atlas/outliers.py:22 | live demo: one flag at z -2.03, none for the 1,950 head scan
- "**Three layouts, one record.** Nested JSON, flat JSON and pipe-separated text each have a reader that gives the same seven fields." | src/rate_atlas/normalize.py:51 | ./run.sh eval invariants ok
- "With a model provider, mapping sends the column names and the first three rows to each provider it tries." | src/rate_atlas/assist.py:121 | read in code

## Not run

./run.sh smoke and the Run benchmark button were not run.

## Pictures

Pending: added later by a script.

## Unsure

None.
