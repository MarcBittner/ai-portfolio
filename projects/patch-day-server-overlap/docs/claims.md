# Claims in the README and where they are proven

- "Raising the node limit to 50 still leaves 5,100 players waiting." | src/patchday/plan.py:91 | pytest tests/test_plan.py::test_more_nodes_stop_at_the_quota, and the row in the running app
- "The verdict turns to Go, on one condition: 303 more new servers must start before the PC release." | src/patchday/sim.py:160 | 453 needed less 150 ready, pytest tests/test_sim.py::test_a_store_release_needs_more_servers_than_stand_ready
