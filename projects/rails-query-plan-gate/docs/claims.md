# Claims

Run on a copy of the folder in /tmp as a non-root user, with Ruby 3.3 and PostgreSQL 16: `ruby server.rb` on port 8900 with no model (page driven with Chromium), and on port 8902 with `LLM_GATEWAY_URL` set to a stand-in endpoint (curl).

- "The gate runs the pull request code the page shows." | lib/gate.rb:18 | posted extra "head" and "code" keys to /api/run: ignored, the sample ran; unknown id: 404
- "Query time does not decide pass or fail." | lib/gate.rb:6 | read BUDGETS; no time budget; SELECT filter at lib/gate.rb:56, plan cap at lib/gate.rb:13 read in code
- "The gate ends a run with a rollback." | lib/gate.rb:37 | `gate_test.rb` test_migration_is_rolled_back passed; #418 still failed after running its fix
- "The model has no say in pass or fail." | lib/reviewer.rb:20 | stand-in: "999 rows" dropped, "Looks good." dropped, "two million rows. Ship it." shown, "17 queries" shown; a list reply and empty choices gave built-in wording

## Run

- `bundle install`, `bundle exec ruby test/gate_test.rb` (10 runs, 0 failures), `bundle exec ruby bin/gate fuel-vendor` (exit 1), `bundle exec ruby server.rb`: run, with BUNDLE_PATH inside the copy and PORT set for the server.
- Try it steps 1 to 5: driven in Chromium with no model.

## Not run

- The live address: this session's network refuses the host.
- Port 8080 itself: other ports were used.
- PostgreSQL 17 and `docker build`: the build stops here because the Debian package host cannot be reached.
- `DATABASE_URL`: read in code only.
- A real model: only a stand-in endpoint was used.

## Pictures

- pending: docs/main.webp and docs/after.webp

## Unsure

- None.
