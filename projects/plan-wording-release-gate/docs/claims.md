# Claims checked

- "16 of 30 callers would hear a wrong benefit" | src/wordinggate/check.py:110 | browser walk of the first screen in the container; the 16 were counted by hand against the plan documents: P2 P3 P4 P7 P9 P10, H2 H3 H5 H8 H9, E2 E5 E7 E8 E9
- "The build may go live with 29 of 30 right." | tests/test_check.py:49 | pytest, and the browser walk after the third press
- "A test that expected silence stops too, once a document uses all its subject words." | tests/test_check.py:153 | pytest; an amendment about LASIK eye surgery makes P10 stale, on the page too
- "the server keeps nothing between requests" | tests/test_api.py:24 | pytest; two browsers at once with different builds, then a restart of the container with an added document still in the first tab
- "Four questions are repaired and 12 are still misquoted, 11 of them because the cut splits tables and sections." | src/wordinggate/check.py:123 | browser walk: the second press repairs P2 P4 P7 H2, the third repairs 11 more and leaves P10
