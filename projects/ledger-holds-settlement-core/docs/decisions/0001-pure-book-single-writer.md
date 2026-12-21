# 0001 The ledger is a pure value behind one writer

Status: accepted

The book (`Core.Book`) is a plain struct; every operation returns `{:ok, book, result}` or `{:error, reason}`, and an error never changes the book. `Core.Ledger` is the only process that writes, so concurrent requests are serialized without locks and a rejected request cannot leave half a posting behind. Reads come from an ETS snapshot that the writer replaces after each commit.

Consequence: the property tests exercise the same code the server runs, with no process or database in the way. Cost: one writer is a throughput ceiling; the PostgreSQL version in `priv/schema.sql` would use row locks and `SERIALIZABLE` retries instead.
