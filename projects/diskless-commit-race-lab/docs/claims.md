# What backs the README

Each line: the sentence, where the code or test is, what was run.

- "Checked with librdkafka 2.16 and kafka-python 3.0." | clients/check_client.py:1 | the image with KAFKA_PORTS=9092,9093 and confluent-kafka 2.16.0: 5000 acknowledged, 0 errors, 5000 read back, in order; kafka-python 3.0.13 wrote 500 gzip records and read them back
