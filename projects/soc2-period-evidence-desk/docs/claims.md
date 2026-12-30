# Claims and checks

| Claim | Check |
|---|---|
| Three of eight controls have an exception | tests/test_desk.py::test_period_verdicts |
| Fixing today keeps the exception | test_fixing_today_does_not_erase_the_exception |
| An answer cannot claim a control with an exception | test_customer_answer_never_claims_a_control_with_an_exception |
| Ranking uses exposure and customer impact | test_vulnerabilities_rank_by_exposure_and_customer_impact |
| The brief follows the state | test_brief_follows_the_state |
