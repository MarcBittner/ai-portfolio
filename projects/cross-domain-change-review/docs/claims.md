# Claims and how they were checked

- "`scripts/make_plans.py` runs `terraform plan` for the 96 combinations of settings and the app serves the recorded result." | scripts/make_plans.py:41 | ran it, "96 plans recorded"; test_every_setting_has_a_recorded_plan
- "It reads **All 8 rules passed** and **Approve** turns on." | src/changereview/gate.py:124 | walked in a browser at 1360 and 390 px
- "Three rules fail, and **If one availability zone fails now** shows the database and the guard service in red." | tests/test_gate.py:28 | pytest and the same browser walk
