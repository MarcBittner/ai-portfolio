BACK 10

Three of the ten projects have no false line (aws-paved-road-desk, interview-practice-api, wholesale-storefront-order-guides). A browser (Chromium) was used, but only on local copies: this session's network refuses the live addresses.

Read at commit 1b289417865a37d46dea06c7d5b716fe655260ad.

| project | false lines | vague lines | Try it | check |
|---|---|---|---|---|
| agency-data-onboarding-workbench | 1 | 2 | Try it not walked (local copy: ok) | pictures missing |
| aws-paved-road-desk | 0 | 3 | Try it not walked (local copy: ok) | pictures missing |
| course-content-drift-review-desk | 3 | 2 | Try it not walked (local copy: fails at step 1 in 5 of 8 runs) | pictures missing |
| hospital-ops-agent-workbench | 1 | 0 | Try it not walked (local copy: ok) | pictures missing |
| interview-practice-api | 0 | 1 | Try it not walked (local copy: ok) | pictures missing |
| offline-first-device-sync-lab | 2 | 1 | Try it not walked (local copy: buttons and numbers ok, step 1 explanation false) | pictures missing |
| research-index-cost-planner | 1 | 2 | Try it not walked (local copy: ok) | pictures missing |
| sensor-telemetry-platform | 1 | 2 | Try it not walked (local copy: ok) | pictures missing |
| service-case-triage-desk | 1 | 1 | Try it not walked (local copy: ok) | pictures missing |
| wholesale-storefront-order-guides | 0 | 1 | Try it not walked (local copy: ok) | pictures missing |

"check" is /tmp/check.py. It reports the two missing pictures for each project. It also reports web addresses it could not open; those come from this session's network, so they say nothing about the links. It reports nothing else.

Every install and start block ran. No model was connected, so model answers were seen only through a stand-in (hospital) or by reading the code. Tests: all pass except one in aws-paved-road-desk and one in sensor-telemetry-platform. Both READMEs say so.

## Findings

FALSE

- projects/agency-data-onboarding-workbench/README.md:41 | FALSE | "The record stays in the list as "unmapped" until the agency decides." | The record stays, but its status cell in Unified records is blank (seen for A1006 and B-80; src/onboard/page.html:37 prints an empty status). "UNMAPPED" appears only in the count line above (src/onboard/pipeline.py:111).
- projects/course-content-drift-review-desk/README.md:25 | FALSE | "The app reads seven lessons and scripts and puts nine corrections in the review queue." | Reset and scan, eight times: the page said "Scan finished." with 9, 5, 8, 9, 5, 8, 6 and 9 pending. The scan runs in the background (src/desk/jobs.py:49), the page reads the queue at once (frontend/src/App.tsx:55-62, 84) and does not refresh again. The stored queue does reach nine; the screen shows it only after a reload or another action. Step 5 (line 29) uses the same path. Fix the page, or tell the reader to reload.
- projects/course-content-drift-review-desk/README.md:37 | FALSE | "Shows the lesson text as it is now, with a count of stale sentences" | It counts pending cards (src/desk/schema.py:87-95). Before the first scan it says "0 stale" three times while nine sentences are stale. Reject lowers it although the sentence stays stale, as line 93 says.
- projects/course-content-drift-review-desk/README.md:46 | FALSE | "It is correct but can read less naturally." | One of the nine rule-based corrections is wrong. It turns the line into "SSO is included on the Business plan, so no upgrade is needed." The fact changed because a Team customer now does need an upgrade (src/desk/seed.py:30).
- projects/hospital-ops-agent-workbench/README.md:39 | FALSE | "A summary with a new number is dropped." | The check looks for the digits anywhere inside the facts (src/opsbench/api.py:28), and the facts contain "P-101". With a stand-in model on C1, "Held 10 beds for the patient." and "Held 1 bed after 10 days for 101 dollars." were both kept. "Held 9 beds." was dropped. The line names other limits, not this one.
- projects/offline-first-device-sync-lab/README.md:21 | FALSE | "the table under 5 · Failures grouped by root cause shows why others did not" | 22 devices did not confirm. 15 are listed as firmware too old. 7 are still waiting, and 5 of those (dev-013, dev-051, dev-058, dev-069, dev-089) have no entry in the table at all; they have not been online yet.
- projects/offline-first-device-sync-lab/README.md:40 | FALSE | "so a cut link delays a command and does not lose it" | A cut longer than the time limit loses it (src/devsync/sim.py:93-96). Cut apac, queue with the default 12 steps, wait 20, restore: all 24 devices there dropped the command as expired and none ran it. The bullet names only a restart as its limit.
- projects/research-index-cost-planner/README.md:41 | FALSE | "An outage gives a weaker answer, not an error." | True for Search. With the index down, Compare strategies shows "search index is not answering" in two of three rows (src/rdplan/planner.py:61-65). docs/claims.md:7 knows this; the README does not say it.
- projects/sensor-telemetry-platform/README.md:91 | FALSE | "Events more than 7 days old or from the future are set aside." | Age is measured from the arrival time that the sender gives, not from now (src/sensor_platform/telemetry.py:107-110, 155-158). A 9-day-old event with an arrival time 5 seconds later was accepted, and the app's own sample holds ten days. An event 4 minutes in the future was accepted too: the first 300 seconds are allowed.
- projects/service-case-triage-desk/README.md:86 | FALSE | "The server keeps 200 sets and drops the oldest." | It drops the set unused for longest (src/casedesk/api.py:23-30). The oldest set, used again just before set 201 arrived, was kept, and the second one was dropped.

MISSING PICTURES (all ten projects, not counted as false lines)

- projects/<each of the ten>/README.md, both picture lines | docs/main.webp and docs/after.webp are not on the branch, so both pictures are broken. docs/claims.md says they are "pending, taken later by the script". Size and content could not be checked.

VAGUE

- projects/agency-data-onboarding-workbench/README.md:36 | VAGUE | "Shows which differences between agencies became settings instead of code" | Three of the four notes are settings. The fourth, the match on name and birth date, is fixed in code (src/onboard/samples.py, FIELD_NOTES).
- projects/agency-data-onboarding-workbench/README.md:44 | VAGUE | "It does not check the name and sentence columns" | It does not check the location column either. A wrong name there gives no error and no finding, only an empty place.
- projects/aws-paved-road-desk/README.md:9 | VAGUE | "Teams that set up cloud services by hand end up with open databases, missing backups and alerts nobody trusts." | A general claim that nothing here can prove. "can end up with" would do.
- projects/aws-paved-road-desk/README.md:41 | VAGUE | "An edited audit entry breaks the chain." | By reading: the newest entry can be edited and its hash worked out again, and the check still passes (src/paveroad/audit.py:33-34). The bullet names only dropping it.
- projects/aws-paved-road-desk/README.md:83 | VAGUE | "the first words of the request become the name" | It is the first 24 characters, so a word can be cut in half (src/paveroad/scaffold.py:16).
- projects/course-content-drift-review-desk/README.md:44 | VAGUE | "A lesson changes only after someone presses Approve." | Reset demo rewrites the lessons too. Only line 96 says so.
- projects/course-content-drift-review-desk/README.md:91 | VAGUE | "so that the gateway can limit use" | The code sends the address. What the gateway does with it is not in this project.
- projects/interview-practice-api/README.md:38 | VAGUE | "so a curious user does not learn which numbers are in use" | The reply gives nothing away, but numbers are handed out in order. A learner who starts a session and gets number 2 knows that 1 is in use. Name this limit.
- projects/offline-first-device-sync-lab/README.md:43 | VAGUE | "A fleet view is more useful than a list of single errors." | An opinion that nothing in the app shows.
- projects/research-index-cost-planner/README.md:86 | VAGUE | "a row read counts 1 unit, an index entry 0.1 and a fetched record 1" | A fourth price is missing: 0.02 for each matching number passed to the index (src/rdplan/store.py:209). Without it, step 1 adds up to 91.4 and not the 99.7 on the page.
- projects/research-index-cost-planner/README.md:87 | VAGUE | "slow answers above 150 ms" | It is the 95th percentile for one address, and only after five requests (src/rdplan/metrics.py:60). One slow answer gives no alert.
- projects/sensor-telemetry-platform/README.md:22 | VAGUE | "A chart shows ten days of one gas at one station, by hour." | The chart draws every third hour and says "(sampled)" (src/sensor_platform/static/index.html:144). The hourly values are in the table and the export.
- projects/sensor-telemetry-platform/README.md:91 | VAGUE | "A failed delivery is tried 3 times." | Only the tests can cause a failed delivery (fail_attempts, src/sensor_platform/telemetry.py:189). It does not happen in the running app.
- projects/service-case-triage-desk/README.md:24 | VAGUE | "The page notes that text addressed to the AI was ignored" | The page does say this, but the note is added as soon as a known phrase is found, before a model is asked (src/casedesk/ai.py:57-58). It does not show that the model ignored it.
- projects/wholesale-storefront-order-guides/README.md:41 | VAGUE | "A suggestion is not in the cart until you press Add to cart." | For an unclear phrase the choices are buttons with the product name, and pressing one adds it at once (src/storefront/static/index.html, ask()).

## What the check should have caught

- A README picture that is on the branch in no project: it does catch this. The batch should not be handed over with those faults open.
- Limits known in docs/claims.md but not in the README (research-index :41; offline-first :40, where the claims file mentions expired commands). The check could flag a claims line that says "error", "expired", "kept" or "break attempt" when the README bullet has no matching limit.
- A count promised in a Try it step ("nine corrections"): run the step several times and compare the number on the first screen.
- Number filters: send one test number that is part of a longer one in the facts, such as 10 against P-101.
- Words such as "oldest", "correct", "does not lose" and "count of" should need their own claims line, as "never" and "all" do.

Minutes spent: about 11.
