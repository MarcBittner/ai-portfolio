threads 5, 5
# Larger than any log that is accepted, small enough that a few at once fit in memory.
http_content_length_limit 3_000_000
port ENV.fetch("PORT", 8080)
workers 0
