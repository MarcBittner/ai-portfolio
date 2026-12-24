# Where the README's numbers come from

- "The agents reach 28% in week 5. The team did in week 11, and random order needs 5.4 weeks on average.": `tests/test_api.py`, `test_the_numbers_of_the_readme`. The 5.4 is `chance` in the answer of `/api/open`, 200 orders from a fixed seed.
- "The agents now need 2 weeks.": the same test, with `guard=False`.
- "The agents save weeks in one campaign and cost weeks in another.": the same test. Means of eight starts: Front electrode 3.5 weeks with agents and 5.0 without, Buffer layer growth 4.25 and 3.25.
- "four campaigns of 96 runs, six a week": the CSV files in `src/replay/data/`.
