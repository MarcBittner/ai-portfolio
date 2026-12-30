| Claim | Check |
| --- | --- |
| Without guards records are lost, doubled and left out of date | `test_unguarded_flow_loses_doubles_and_goes_stale` |
| With all guards the warehouse reconciles and the bad record is parked | `test_all_guards_reconcile_and_park_the_bad_record` |
| Leaving out any one guard breaks reconciliation | `test_each_guard_is_needed` |
| Two exports are compared for missing, doubled, extra and changed records | `test_compare_finds_missing_doubled_extra_and_changed` |
| Wrong input names the field | `test_bad_input_names_the_field` |
| Lineage lists dependent columns; a role sees only what it may | `test_lineage_and_role_masking` |
| Nothing is stored; no model is called | `api.py` writes no file and imports no client |
