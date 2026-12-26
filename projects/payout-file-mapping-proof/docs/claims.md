# Claims

- "It tries 288 readings." | src/fileproof/search.py:10 | tests/test_proof.py:177, and pressed in the browser
- "31 rows are posted and 1 is left out." | src/fileproof/ledger.py:106 | tests/test_proof.py:177, and pressed in the browser
- "22 rows are posted." | src/fileproof/ledger.py:106 | tests/test_proof.py:177, and pressed in the browser
- "The transaction number is the primary key of the ledger." | src/fileproof/schema.sql:2 | test_loading_posts_once and test_a_resent_row_with_another_amount_stops_the_file
- "CSV up to 3,000 rows and 800 KB, 8 loaded files, currencies from a fixed list." | src/fileproof/main.py:38 | test_the_largest_file_is_searched_in_time
