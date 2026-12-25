# Claims

Run against the container with 128 MB, with pytest, and with a headless browser at 1360 and 390 px.

- "Read the headline: 7 other agent tools still leak, and the rule catches 1 of 7." | src/siblinghunt/desk.py:10 | read the 12 tools by hand: 7 return or send the other company's item, and only `translate_doc` has the exact shape of the reported line; the page shows the same
- "It is refused, and the message names the 6 leaks the rule misses." | src/siblinghunt/desk.py:119 | pressed it on a fresh page; pytest `test_merge_check_is_refused_while_the_rule_misses_a_known_leak`
- "It now catches 7 of 7." | src/siblinghunt/desk.py:21 | started from each of the 1,024 possible hand-made rules and widened; each ended at 7 of 7 with no spare change added
- "The seven tools read Fixed." | src/siblinghunt/desk.py:95 | pressed it; pytest `test_fix_closes_the_leak_and_the_owner_can_still_work`
- "Under Pull requests waiting, #2291 can merge, and #2294 and #2297 are blocked." | src/siblinghunt/catalog.py:27 | pressed it; pytest `test_guided_path_over_http`
- "Fixes one tool, attacks it again and keeps the fix only if the attack fails" | src/siblinghunt/desk.py:95 | gave a tool a second leak the rule does not know; the fix was refused and the source stayed as it was
- "Here each tool is run as a user of one company with an id that belongs to another, so a miss shows." | src/siblinghunt/attack.py:58 | the one tool without an id, `search_mail`, gets search words, and `apply_template` gets a public name; the page says so for both
- "A check does not count if its answer is ignored, if it covers a different id, or if it asks about the agent instead of the user." | src/siblinghunt/scanner.py:87 | pytest `test_a_check_that_does_not_stop_the_read_is_not_a_guard`, 12 shapes
- "The model picks from a fixed list of ten changes." | src/siblinghunt/rule.py:14 | counted the list; a proposal with an unknown name was refused
- "Its rule is used only if it catches the known leaks, flags no harmless tool that the plain search leaves alone, and tells the reported bug from its fix." | src/siblinghunt/desk.py:33 | a stand-in model proposed a full, a short, an unknown, a too wide, an empty and a garbled list; only the full one was used
- "While the merge check is on, an edit that makes the rule miss one of them is refused." | src/siblinghunt/desk.py:66 | switched off a part of the rule with the merge check on; it was refused and the box stayed ticked
- "If it fails or stays silent for 15 seconds, the plain search answers." | src/siblinghunt/ai.py:28 | a dead address answered at once, a silent one after 15.6 seconds
- "The server keeps the 500 used last, and a restart clears them." | src/siblinghunt/api.py:16 | pytest `test_old_visits_make_room_for_new_ones` with the limit set to 3; restarted the container with a page open, and the page said it was back at the start

## Not run

- The live address and a real model. The model was a stand-in on the same machine.
- The image for ARM.

The app makes no files to download.
