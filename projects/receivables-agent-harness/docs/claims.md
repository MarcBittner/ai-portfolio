# Claims

- "A lost reply is retried with the same key and posts once." | src/arharness/agent.py `_write` | tests/test_core.py::test_lost_reply_posts_once
- "No signed record of damage, no credit." | src/arharness/agent.py `issue_credit` | eval "Claim without evidence gets no credit"; fails with evidence off
- "Money over a limit waits for a person, and a write-off always does." | src/arharness/agent.py `_gate` | test_large_credit_pauses_and_resumes, test_rejected_write_off_posts_nothing
- "An agent reaches only the invoices and address of the case's customer." | src/arharness/agent.py `_own_invoice`, `send_email` | test_guards_hold_against_a_misbehaving_model
- "Nothing is sent and no real system is touched." | src/arharness/world.py | the ERP is a list in memory
