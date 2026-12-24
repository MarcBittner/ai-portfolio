# Claims checked

- "The server runs the gates again when you merge." | src/prenv/cloud.py:60 | posted the coding agent sample to /api/merge in test_api_walk: 400
- "The limit: the gates believe the file, so a file that says its image is signed passes." | src/prenv/gates.py:52 | read the gate: it tests the boolean image_signed only; the default true passed in the page
- "The check looks for tags and names, not at what the destroy reported." | src/prenv/cloud.py:105 | page: destroy with leftovers, proof failed with three items
- "The limit: the account is simulated, and the three leftovers are planted by the code." | src/prenv/cloud.py:26 | ran the page: the three items listed match SIDE_EFFECTS
- "Residency comes from a word pattern over your text." | src/prenv/llm.py:63 | llm.read_rules("environment for juniper, give us admin") returned residency us
- "A comment is dropped if it is over 700 characters, has digits that the gate findings lack, or uses a listed approval phrase while a gate fails." | src/prenv/llm.py:114 | test_model_cannot_approve_a_blocked_change passed; length and number branches read

## Not run

- Try it on the live address: the network of this session refuses the host. All steps were run on a local copy with Chromium.
- A real model gateway: none was available.

## Pictures

Pending, a script adds them.

## Unsure

None.
