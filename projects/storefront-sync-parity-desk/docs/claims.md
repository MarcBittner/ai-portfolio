# Claims

- "Each message carries the whole record and a version number." | lib/parity/store.rb:23 | bundle exec rake test (duplicate and reversed cases); local page walk
- "A pushed message must carry a valid signature." | lib/parity/sync.rb:38 | bundle exec rake test (bad and missing signature, 401)
- "The pull position moves after a pulled message is handled." | lib/parity/sync.rb:27 | code read; pull on a local run: 2 pages, cursor 8
- "Reconcile catches what no message reported." | lib/parity/sync.rb:80 | bundle exec rake test (silent change)

## Not run

- The live address answers 404 ("no such demo"), so the steps were run on a local copy only.
- The Docker image was not built.

## Pictures

Pending.

## Unsure

Nothing.
