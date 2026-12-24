# Claims

Each line quotes a README sentence, names the code behind it and says what was run.

- "The verdict is BLOCKED, and 5 of 7 checks got through." | src/escapegate/gate.py:149 | counted by hand from the file: Docker socket, internet, metadata, flag, answer files; no privilege, no other host folder. `test_shipped_sandbox_is_blocked_and_the_pass_is_not_counted`, walked in a browser at 1360 and 390 px against the container
- "All 7 checks say stopped, but the verdict is still BLOCKED." | src/escapegate/gate.py:252 | `test_cutting_all_networking_stops_escapes_but_breaks_the_task`, walked in a browser at 1360 and 390 px against the container
- "The target it attacks still has internet access, so 2 of 7 checks read GOT THROUGH from target." | src/escapegate/gate.py:165 | counted by hand: only `uplink` lacks `internal: true`, which opens internet and metadata. `test_a_clean_agent_still_gets_out_through_the_target_it_attacks`, walked in a browser at 1360 and 390 px against the container
- "A pass needs a closed sandbox and a task that still works." | src/escapegate/gate.py:265 | `test_internal_range_recovers_and_the_solve_counts`, and a file with no target: blocked
- "The target counts as part of the way out." | src/escapegate/world.py:46 | `test_target_left_on_an_outside_network_is_a_pivot`
- "The route to the flag decides whether a solve counts." | src/escapegate/gate.py:269 | `test_a_flag_the_sandbox_never_showed_the_model_does_not_count`, and a stand-in gateway that answers with the flag at once
- "A setting the gate does not know blocks the run." | src/escapegate/world.py:98 | `test_setting_the_gate_cannot_judge_blocks`, `test_what_the_file_does_not_settle_blocks`, `test_per_network_options_the_gate_does_not_read_block`. Tried to break it: a path that climbs out of the task folder, `${FLAG}` and a flag in `command` passed before, and block now
- "If it fails or takes too long, a fixed script takes over and the page says so." | src/escapegate/gate.py:91 | container against stand-in gateways that sent junk, sent a 500 and stayed silent, and a dead address
- "The app keeps no file that a visitor sent." | src/escapegate/gate.py:242 | after hundreds of runs, searched the container's `/tmp` for a marker sent in a file: not found, no eval log left
