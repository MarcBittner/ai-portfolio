# What backs the README

Each line: the sentence, where the code or test is, what was run.

- "Checked with librdkafka 2.16 and kafka-python 3.0." | clients/check_client.py:1 | the image with KAFKA_PORTS=9092,9093 and confluent-kafka 2.16.0: 5000 acknowledged, 0 errors, 5000 read back, in order; kafka-python 3.0.13 wrote 500 gzip records and read them back
- "The search goes through 44,661 states and no promise is broken." | tests/explore.rs:36 | cargo test --release; the same number on the page
- "Three engines take 1,200 records over TCP while connections break and two engines are killed." | src/load.rs:19 | 6 producers x 40 batches x 5 records; tests/engines.rs checks the count and the two kills
- "Records get lost or are stored twice." | tests/engines.rs:20 | five runs for each cleared rule in a container with half a CPU and 256 MB: each of the 20 runs broke a promise
- "This tool searches for the shortest order of events that does damage, then tests the repair on running servers." | src/explore.rs:188 | a copy without the shortcut in events(), 16 rule sets with 12 settings each: the same kind of damage after the same number of steps in all 192
- "Larger settings can reach the limit of 250,000 states, and the screen then says so." | src/explore.rs:10 | the largest setting in a 256 MB container: 2 seconds, 146 MB at most, "the search is not complete"
