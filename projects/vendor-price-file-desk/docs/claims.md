# Claims of the README and what backs them

- "Nothing is loaded while a question is open." | src/pricefile/store.py:88 | test_load_refuses_while_a_question_is_open posts a load past the page with one question open: 409, prices unchanged
- "The old cost column is gone. Press Use Stocking Dealer: 82 prices would fall, and the page says how much 30 days of sales would lose." | tests/test_readme_walk.py:10 | test_guided_path; pressed in a browser: 36 up, 82 down, $28,190 less
- "It repeats last month's cost to the cent in 22 rows." | tests/test_readme_walk.py:22 | test_guided_path
- "Runners are now priced per carton of 2." | tests/test_readme_walk.py:12 | test_guided_path; the page shows 30 of 30 runner rows at about twice last month's cost
- "Mats come in cartons of 6 but are still priced each." | tests/test_readme_walk.py:12 | test_guided_path; the page shows 29 of 29 mat rows moving like the rest
- "The email ends two collections." | tests/test_store.py:48 | test_october_file_opens_with_three_questions
- "The 60 latest are kept, and a restart starts them afresh." | src/pricefile/store.py:14 | test_oldest_stores_are_dropped; container stopped and started, the page said so and showed the first prices
- "5,000 rows, 40 columns and 3 MB a file." | src/pricefile/grid.py:11 | test_refusals_name_the_reason, test_five_thousand_rows_are_checked
- "An old page gets a 409." | src/pricefile/store.py:85 | test_old_page_cannot_load_over_a_newer_one

The engine's prices for the October file were also worked out a second time by a separate script from the downloaded
CSV: 143 rows, no difference, and the same $14,680 more in 30 days.
