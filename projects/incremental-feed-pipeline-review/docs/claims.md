# Claims

- "All data is fictional." | src/feedreview/loader.py:1 | read the generator and samples
- "In the table, the old job reads 444 source rows over three days and the corrected job reads 170." | src/feedreview/loader.py:118 | headless browser: 444 and 170
- "Both end with 126 rows." | src/feedreview/loader.py:120 | headless browser: 126 and 126
- "The old job ends with 40 duplicate keys and a retry of day 3 changes its table." | src/feedreview/loader.py:121 | headless browser: 40, retry NO
- "Loads one of five pipeline configs, which you can edit" | src/feedreview/domain.py:144 | counted SCENARIOS
- "Findings come from code, not the model." | src/feedreview/engine.py:37 | stub model reply did not change findings
- "Nine checks read the config's settings." | src/feedreview/domain.py:22 | counted FIX_TEXT: nine
- "Limit: they ask whether a setting is filled in or holds an expected word." | src/feedreview/domain.py:62 | read check
- "A quality check list naming checks that do not exist passes, and bad rows stay in the table." | src/feedreview/loader.py:67 | checks = nonsense: no finding, 3 bad rows
- "A code in its plan that is not a finding is rejected and listed, and the rule table repairs what the plan leaves open." | src/feedreview/engine.py:23 | stub plan with bogus_code: listed as rejected, result clean
- "Limit: the note is shown as the model wrote it." | src/feedreview/engine.py:52 | stub note appeared on the page as written
- "With no gateway, or an answer from its offline tier, the rule table makes the fixes and the page says so." | src/feedreview/llm.py:48 | ran with no gateway: "no model: rule table used"; offline branch read
- "Limit: a reply with empty content gets a server error." | src/feedreview/engine.py:13 | stub content null: 500
- "SQLite loads three days of files and then repeats day 3 from the day 2 mark." | src/feedreview/loader.py:115 | read run
- "Limit: the run always tracks the file day and keys on account and security, whatever column names you type." | src/feedreview/loader.py:84 | key and watermark set to banana: no finding, no duplicates
- "For a config that parses, the model gets the finding codes and descriptions, not the config." | src/feedreview/domain.py:105 | read the body the stub received
- "A visitor id taken from the forwarding header is sent along." | src/feedreview/api.py:45 | read the route and headers
- "Limits: the config may be up to 8000 characters." | src/feedreview/api.py:18 | 8001 characters gave 422
- "Text that is not a valid INI file gets a server error, and the page stays on "Running..."." | src/feedreview/engine.py:65 | typed hello: 500, page still Running

## Not run

- The live address: this session's network refuses the host. Try it was walked against a local server.
- A real model gateway: a local stub stood in.

## Pictures

- pending

## Unsure

- none
