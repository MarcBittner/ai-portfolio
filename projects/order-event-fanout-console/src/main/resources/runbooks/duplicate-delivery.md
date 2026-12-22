# Duplicate delivery and idempotency
SNS and SQS deliver at least once, so a consumer can see the same event again. Each consumer records a key of queue and order id after success and skips a repeat.
What to do: nothing. A skipped duplicate is expected behaviour.
