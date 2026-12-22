# Payments.Timeout: payment gateway did not answer
ChargePayment retries three times with backoff of 2, 4 and 8 seconds. The charge uses the order id as its idempotency key, so a retry cannot charge twice.
What to do: nothing if a retry succeeded. If all retries fail the reserved stock is released and the order is cancelled.
