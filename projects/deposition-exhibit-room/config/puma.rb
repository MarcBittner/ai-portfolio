# One process: the live channel uses the in-memory cable adapter.
threads 5, 5
port ENV.fetch("PORT", 8080)
workers 0
