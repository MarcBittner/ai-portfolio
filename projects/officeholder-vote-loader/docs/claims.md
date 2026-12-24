# Claims, checked against the code

Each quoted sentence is followed by the place in the code and by what was run. "Local run" means the commands under Run it, in a clean copy.

- "An unclear name waits for a person. A name matches only within its district, after case, accents, suffixes, initials and five common nicknames are evened out." | src/voteloader/names.py:8 | Browser: two spellings held after the first load. name_key gives one result for Robert Tran, BOB TRAN, Róbert Tran, "Tran, Robert J." and "Robert Tran, Jr.". The district is part of the lookup in store.py:72
- "A surname written first is turned round only if a comma follows it." | src/voteloader/names.py:11 | Read in the code: the words are swapped at the first comma, and otherwise left in order
- "The limits: "Tran, Bob" matches Robert Tran, but "Tran Robert" does not." | src/voteloader/names.py:11 | name_key: "Tran, Bob" gives "robert tran", "Tran Robert" gives "tran robert" and "TRAN BOB" gives "tran bob"
- "A father and son with one name and one district would look the same, because "Jr." and "Sr." are both removed." | src/voteloader/names.py:5 | name_key gives the same result for "Samuel Whitfield Jr." and "Samuel Whitfield Sr."
- "A person's answer is kept as data. A link is stored by district and simplified name, so later loads reuse it. The limit: initials are not part of that name, so another person in the district with the same surname and only initials would match too." | src/voteloader/store.py:112 | Browser: one link settles both spellings, and the next load passes. Break attempt: a row "B. Ruiz" in HD-01 was matched to the linked person
- "Publishing is blocked on the server. The publish call runs the five checks again and refuses if one fails. The limit: if both feeds hold the same two swapped votes, the totals still add up and the checks pass." | src/voteloader/store.py:143 | POST /api/publish before the fixes answers 409. Break attempt: two votes swapped in both feeds left no check failing
- "Loading twice adds no duplicates. A row with the same source, bill, district and name is skipped. The limit: a corrected vote sent under the same name is skipped as well." | src/voteloader/store.py:95 | Third press of Load new feeds: 7 rows read, 0 new. Break attempt: the same row with the opposite vote was ignored
- "The banner says 5 of 5 checks fail, and Publish voting records stays grey." | src/voteloader/static/index.html:107 | Browser: "Not ready to publish: 5 of 5 checks fail", publish button disabled
- "A new bill brings 7 new rows, the short name matches by itself, and the load waits to be published again." | tests/test_loader.py:69 | Browser: "7 vote rows read, 7 new", then "Ready to publish"

## Not run

- The live address: the network of this session refuses the host. The Try it steps were done in Chromium against a local run.
- The container image: no container engine was running here. The README prints no container command.
- The badge and link addresses outside the repository were not opened, for the same network reason.

## Pictures

- `docs/main.webp`: pending
- `docs/after.webp`: pending

## Unsure

- That the live address serves this version of the code. It is taken from the old README.
