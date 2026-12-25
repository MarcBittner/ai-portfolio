# Claims in the README and what backs them

- "Revenue comes from billing." | src/practice360/warehouse/models/marts/arr_tieout.sql:2 | tests/test_warehouse.py; sent both subscriptions to a wrong practice through the API: it published with a zero gap, which the README covers
- "A faulty load that fails a test is held back." | src/practice360/app.py:55 | tests/test_warehouse.py for the three failing loads and the late source; clicked through all four
- "The app and dbt run the same SQL files." | tests/test_warehouse.py:66 | the test passed here with a real dbt build for the clean, cents and stale loads
- "It says the view is not published, because $25,176 of yearly revenue in billing belongs to no practice." | tests/test_warehouse.py:26 | (899 + 1199) x 12 = 25,176, and read off the page

## Not run

- None. The five steps were clicked through on the live address.

## Pictures

Both pending, taken later by a script.

- `docs/main.webp`: the top of the page as it opens, with the red banner, the four figures and the two rows under "Needs a decision".
- `docs/after.webp`: step 4, the red banner about the failed load, the unchanged figures and the recovery steps.
