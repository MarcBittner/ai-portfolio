# What the README says, and where it was checked

- "Orders without an account all carry `customer_key` = -1, so one red bar holds 23.1% of the order lines." | tests/test_bench.py:212 | pytest; by hand 34.7 M of 150 M rows, of which customer -1 has 32,842,000
- "The week falls from 1,313 GB of work to 108 GB." | tests/test_bench.py:216 | pytest; the five weeks on the page add up to 1,313: 801 + 345 + 57.1 + 104 + 5.82
- "Now `fact_card_payment` matters: its order number is text, so it does not sit with the orders." | tests/test_bench.py:53 | pytest
- "The order lines now stay on the customer." | tests/test_bench.py:219 | pytest
- "The sample has 300,000 order lines, and one row of a large table stands for 500." | src/hashkey/sample.py:9 | read; the page's row counts are these times 500
- "A further rebuild is listed only if it saves 1% of today's week for each table it adds." | src/hashkey/search.py:50 | pytest, with two tables that only pay together and with a week without runs
- "The script rebuilds the column as `BIGINT`, says how many values are no numbers, and keeps their text." | tests/test_bench.py:62 | pytest; 90,000 payments / 400 = 225 sample rows, times 500 = 112,500
- "One SELECT with up to 5 tables" | tests/test_bench.py:152 | pytest, and twelve such queries in a container with 256 MB: 16 s on half a CPU, no kill
- "Offered up to 2 GB." | src/hashkey/model.py:8 | pytest, a fact table as REPLICATE is refused
- "Up to 20,000." | src/hashkey/counts.py:12 | 20,000 and 21,000 keys pasted in the browser
