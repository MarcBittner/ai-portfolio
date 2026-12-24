# Webhooks

- A signature older than 300 seconds is stale.
- A failed delivery is tried again after 2, 4, 8 seconds and so on, 60 seconds at most, eight attempts in all.
- Only 408, 429 and 5xx are tried again.
