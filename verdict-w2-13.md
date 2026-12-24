BACK 1

Second reading of README batch w2-13, branch `claude/readme-batch-w2-13-correct-ry249t` at `07c86d34a`. Nine of the ten projects have no false line. A browser was used: Chromium, on local runs of all ten apps. The network here refuses the live addresses, so no live app was walked.

| Project | False lines | Vague lines | Try it | Check |
|---|---|---|---|---|
| alert-triage-response-agent | 0 | 0 | live: not walked; local: ok | ok |
| analytics-platform-enablement-desk | 0 | 0 | live: not walked; local: ok | ok |
| bill-deadline-slo-desk | 0 | 0 | live: not walked; local: ok | ok |
| cat-exposure-warehouse | 1 | 1 | no live address given; local: ok | ok |
| city-feed-quality-desk | 0 | 0 | live: not walked; local: ok | ok |
| finops-action-lake-desk | 0 | 0 | live: not walked; local: ok | ok |
| identity-abuse-decision-desk | 0 | 1 | live: not walked; local: ok | ok |
| lakehouse-model-promotion-desk | 0 | 0 | live: not walked; local: ok | ok |
| reparable-asset-rice | 0 | 1 | live: not walked; local: ok | ok |
| road-condition-model-gate | 0 | 0 | live: not walked; local: ok | ok |

"ok" under Check means `check.py --no-net --pictures-pending`. Without `--pictures-pending`, all ten fail, because `docs/main.webp` and `docs/after.webp` do not exist yet. Each `docs/claims.md` says they are pending.

## Findings

- `projects/cat-exposure-warehouse/README.md:45` | FALSE | "A cut-off file has no faulty rows, so row checks alone would pass it." | In the app's own cut-off file, four claims point to partner policies that were cut away: CL-7012, CL-7018, CL-7024 and CL-7036 (`src/catwarehouse/feeds.py:47-55`, `:71-72`). I ran the same dbt build on that delivery without the premium check. "Every claim matches a policy" (`dbt/models/schema.yml:37`) failed with 4 rows, and the load would be blocked. The page shows one failed check only because the premium check fails first and the other nine are not run. Possible wording: "A row that was cut away cannot fail a check of its own, so the total is compared too."
- `projects/cat-exposure-warehouse/README.md:3` and `:16` | VAGUE | "Live demo: no public address is given here, run it on your own machine" | A live demo badge and a bold live demo line that lead to no live demo. The standard asks for a live address. Give it, or drop the words "Live demo".
- `projects/identity-abuse-decision-desk/README.md:40` | VAGUE | "A score from a trained classifier and a block line decide between allow, step up and block." | One more rule decides: an AI agent without a valid permission is raised from allow to step up, whatever its score (`src/abusedesk/agent.py:34-35`).
- `projects/reparable-asset-rice/README.md:46` | VAGUE | "The interface looks up the message number in its log. [...] A second part sent under a used number is answered DUPLICATE and skipped." | Only numbers of applied messages count (`db/04_package.sql:28`, `src/rar/local.py:78`). A number whose message was refused can be used again: M-101 is refused, then applied (`tests/scenario.py:4`, `:11`). Say "a number that was already applied".

## The six false lines of the earlier verdict

All six are fixed: identity-abuse-decision-desk (55.4% and 12.2% now read at cost 0.5, before the cost change), reparable-asset-rice (the button now opens "the Oracle version of the rule"), cat-exposure-warehouse (load history), bill-deadline-slo-desk (incident commander), analytics-platform-enablement-desk (spike rule) and finops-action-lake-desk (who computes what).

## Run it and tests

Installed and tested each project with Python in a fresh environment, and started each app. Passed: alert-triage 20, analytics 5, bill 6, cat 6, city 7, finops 27, identity 15, lakehouse 7, reparable 2 with 1 skipped, road 6.

Not verified here:

- The live addresses and the badge pictures.
- The Oracle test of reparable-asset-rice. There was no Oracle database, so the lines about Oracle were read against the PL/SQL, not run.
- Answers written by a language model. No gateway was set, so the walks saw the notes written by code.
- The two pictures of each README, which do not exist yet.

Seen in an app, not in a README: the page of reparable-asset-rice says of the conversion "Running it again changes nothing" (`web/index.html:24`). It clears the audit trail and the applied updates, as README line 45 correctly says.

## What the check should have caught

- cat-exposure-warehouse:45. The false sentence sits in the mechanism of a bold claim, and `docs/claims.md:11` quotes only the bold title. The check looks for absolute words only in the bold sentence itself. It could ask for a line in `claims.md` for each mechanism sentence with "no", "none", "only" or "alone", with the test or run that shows it.

Minutes spent: about 6.
