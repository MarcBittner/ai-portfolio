# What stands behind the README

Sentence, where it is in the code, and what was run. "Page" means the container in Chromium at 1360 and 390 px.

- "One workspace at a time costs 14 minutes, the best order 7." | tests/test_sample_change.py:105 and tests/test_sample_change.py:53 | By hand: 14 = 1 + (2+2) + (2+3) + (2+2) and 7 = (2+2) + (2+1), minutes from site.yaml. pytest and page.
- "The app says **Go back now** and lists three steps to undo, in order." | tests/test_sample_change.py:138 | By hand: 12 = (2+1) + (2+2) + (2+3). pytest and page.
- "Two edits bring the outage to 0 minutes: the route is split into two halves, and the firewall skips its state check during the move." | tests/test_sample_change.py:64 | pytest for each combination, and page.
- "The headline stays **This order drops nothing.**" | tests/test_sample_change.py:165 | pytest with the plan Terraform made from the edited files, and page.
- "The headline becomes **Do not start**: the plans remove the rule this traffic needs." | tests/test_api.py:49 | pytest and page.
- "Solves the combinations of the offered edits, three at most, and shows the minutes each one leaves" | src/applyorder/report.py:80 | pytest: four single-step edits offered, three used.
- "The arrows move a step. The app scores your order, or names the step that has to come first" | tests/test_api.py:92 | pytest, and a step moved on the page.
- "A stateful firewall drops TCP when it sees only half of a connection." | src/applyorder/model.py:364 | pytest: test_the_reason_names_the_firewall_and_both_paths. UDP and a state bypass are let through if a rule allows the reply.
- "The app reads that from the plan and counts the minute in which neither route exists." | tests/test_sample_change.py:124 | pytest, also with create_before_destroy, where the minute is not counted.
- "A test compares its answer for the sample with 400 random legal orders." | tests/test_rules.py:161 | pytest. None was better.
- "A search that needs more than 15 seconds stops and says so." | src/applyorder/report.py:11 | Two plans with 14 replaced rules at once in a container with 0.5 CPU: both answered 422 after 15.0 s, /health in 0.02 s meanwhile.
- "If it adds a route next to one that moves listed traffic, both go in the window together." | src/applyorder/model.py:700 | pytest: test_the_half_no_listed_traffic_uses_moves_with_the_other_one, also with the plan Terraform made.
- "Unknown resource types, missing security groups and ids known only after apply appear under **Not checked**." | src/applyorder/model.py:781 | pytest: test_a_security_group_nobody_showed_us_is_named_not_guessed.
- "Going back leaves such steps alone." | tests/test_sample_change.py:158 | pytest.
- "Nothing is stored or logged from a plan." | src/applyorder/main.py:78 | Read the code: no file is written. The container log holds paths and status codes only.
- "Before sending, the page drops sensitive values, variable defaults and most constants." | src/applyorder/static/app.js:14 | Page: a plan with five marked secrets was sent, and none was in the request.
- "At most 12 steps may affect one kind of traffic, with 40 kinds of traffic, 3 edits and 8 MB of input in all." | src/applyorder/model.py:27 | Read the code; pytest sends more than 8 MB.
