# Claims

Sentences of the README that carry a number or an absolute word, with the code behind them and what was run.

- "The verdict is "Do not list Unit Readiness yet": three groups read protected columns without an approval for them." | tests/test_review.py:16 | counted by hand: data_consumers holds SELECT on the gold schema and has three groups, each with at least one open column; pytest
- "For `full_name`, five of six fixes are rejected." | tests/test_planner.py:20 | pytest: the only option with ok is own_mask; six rows counted on the page
- "Revoking on the table changes nothing, because the right comes from the schema." | tests/test_access.py:33 | pytest; the option row names line 40 of the SQL file
- "Press **Make the plan again**, set **Run up to step** to 2 and run." | web/src/PlanPanel.tsx:139 | walked in Chromium at 1360 and 390 px
- "Four open reads are left." | src/listinggate/planner.py:282 | by hand: after step 2 only limiting_condition is open, to three groups and the late one; read on the page in Chromium
- "Plan and run once more, and the product is ready to list." | tests/test_planner.py:42 | pytest; walked in Chromium with the late grant in place
- "Set **Review date** to 1 April 2027." | tests/test_planner.py:108 | pytest; typed by keyboard at six speeds in Chromium
- "Each group against each protected column: approved, not approved, masked or blocked" | src/listinggate/review.py:9 | read the grid of the five sample products
- "Columns built from protected ones that nobody has labelled, with two buttons to decide" | web/src/App.tsx:141 | pressed Accept as PHI in Chromium; pytest for the other answer
- "Five files to edit, paste or load from disk" | src/listinggate/case.py:29 | counted; edited and refused files in Chromium
- "It passes only if it closes the reads, opens nothing elsewhere and cuts no approved reader." | src/listinggate/planner.py:197 | pytest: tag, widen and revoke are each turned down for one of these reasons
- "Two different masks on one column make the read fail." | tests/test_access.py:89 | pytest, for a policy and a mask of its own
- "In **Personnel Master**, one person reads home addresses by combining two groups that are harmless alone." | tests/test_review.py:47 | pytest: neither group opens the table, u-3310 does
- "Each request carries its files, which stay in the browser tab, so a server restart loses nothing." | web/src/view.ts:45 | restarted the container; reloaded with the server away, then again with it back, and the edit was still there
- "hashes and pieces of up to four characters count as masked." | src/listinggate/access.py:14 | pytest: right(v, 4) is masked, right(v, 9) is clear
- "Unity Catalog SQL, plus four CSV files for groups, column lineage, catalog labels and access requests." | src/listinggate/case.py:20 | counted
- "a view may read one table." | src/listinggate/sqlread.py:478 | a view with a JOIN is refused with its line
- "A mask takes one parameter." | src/listinggate/sqlread.py:544 | a mask with two parameters is refused with its line
