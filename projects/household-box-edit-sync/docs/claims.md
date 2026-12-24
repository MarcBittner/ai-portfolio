# Computed numbers in the README and how each was checked

- "The two devices now show different totals, $52.75 and $38.30." | tests/test_domain.py:49 | pytest; by hand 2 x 13.95 + 8.95 + 2 x 7.95 and 8.95 + 3 x 7.95 + 5.50; read on the page after step 1
- "Both devices say what changed, and the total stays at $60.70." | tests/test_domain.py:95 | pytest; by hand 2 x 13.95 + 8.95 + 3 x 7.95; read on the page after step 3
- "The bill is $60.70." | tests/test_domain.py:97 | pytest; read on the page after step 4
- "Next to it, the same changes are computed with a plain "last write wins" save: $55.75, and three faults." | tests/test_domain.py:153 | pytest; by hand 2 x 15.95 + 3 x 7.95; read on the page after step 4
- "This holds for the 400 operations a box can have before it must be reset." | src/boxsync/main.py:19 | pytest test_limits: a known id is still answered at the limit, a new one is refused
- "400 random boxes check that the charge stays at or below the shown total." | tests/test_domain.py:237 | pytest
- "300 random evenings with lost requests and replies check that both devices and a small stand-in for the server end up equal." | web/src/core/sync.test.ts:127 | vitest
- "The server keeps at most 500 boxes, or 20,000 operations in all, and drops the box unused for longest." | src/boxsync/main.py:20 | pytest test_the_oldest_box_makes_room and test_many_long_boxes_make_room_too; a container with 128 MB was filled with long boxes and kept answering
