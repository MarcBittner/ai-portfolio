BACK 8

4 of 10 projects have no false line. A browser was used, but only on local copies: this network refuses all ten live addresses.

Read: `claude/readme-w2-16-cpdiuy` at 3aff0db2. Each of the ten changes only README.md and docs/claims.md.

| Project | False lines | Vague lines | Try it | check |
|---|---|---|---|---|
| drug-price-lookup-api | 0 | 0 | Try it not walked (local copy: ok) | ok |
| maintenance-alert-work-orders | 0 | 1 | Try it not walked (local copy: ok) | ok |
| azure-care-change-review | 1 | 0 | Try it not walked (local copy: ok) | ok |
| floorplan-review-portal | 3 | 1 | Try it not walked (local copy: ok) | ok |
| gtm-stack-routing-desk | 1 | 0 | Try it not walked (local copy: ok) | ok |
| survey-weighting-desk | 0 | 2 | Try it not walked (local copy: ok) | ok |
| bathroom-sensor-pipeline | 0 | 0 | Try it not walked (local copy: ok) | ok |
| ecs-delivery-migration-desk | 1 | 1 | Try it not walked (local copy: ok) | ok |
| cloud-skills-coverage-planner | 1 | 0 | Try it not walked (local copy: ok) | ok |
| student-outcomes-pipeline | 1 | 0 | Try it not walked (local copy: ok) | ok |

- "check: ok" is with `--no-net --pictures-pending`. Without `--pictures-pending`, every project fails on both pictures.
- The Run it blocks work: install, build and tests pass for all ten, and each app starts. Run on Python 3.13, Node 22 and PostgreSQL 16, not on the Python 3.11 and PostgreSQL 15 the READMEs name. The apps ran on other ports than 8080.
- No language model was connected. Reply checks were tested by calling the check functions with chosen replies.

## Back to the writer

FALSE

- `projects/azure-care-change-review/README.md:43` | FALSE | "a public-access setting that depends on a variable counts as open" | True for `public_network_access_enabled` only. `allow_nested_items_to_be_public = var.x` on the storage account passes: the review said "Ready for a second engineer to approve" (src/carereview/checks.py:23 looks for a literal true). Name the one setting.
- `projects/floorplan-review-portal/README.md:39` | FALSE | "The page shows the warnings only after you have rated both plans" and "the page enforces this order" | **Check your own drawing** is open from the start. In a fresh session, downloading solution A and uploading it there listed its three warnings with no rating given (src/floorplan_review/static/index.html:75). Add this to the limit.
- `projects/floorplan-review-portal/README.md:42` | FALSE | "Make the living room 1,000 mm wide and it is flagged as too narrow for a wheelchair to turn." | Only with the barrier-free prompt chosen. With the laneway house the same edit gives no such result (src/floorplan_review/checks.py:58, `task.barrier_free`). Name the prompt.
- `projects/floorplan-review-portal/README.md:42` | FALSE | "A drawing with doors or windows on those layers but without that data is refused." | Only circles are read. Doors drawn as arcs on `DOORS`, without the data, were accepted and ignored: 4 rooms read, and all four reported as having no way in (src/floorplan_review/drawing.py:50 and :54). Only circles without the data are refused.
- `projects/gtm-stack-routing-desk/README.md:87` | FALSE | "the time to a first call is a fixed number of hours per rule times a random factor" | Not for the fourth rule. A lead that passes its SLA gets the SLA plus 2 hours times the factor (src/gtmdesk/routing.py:53). With the four rules on, this sets the time of 12 of 45 leads.
- `projects/ecs-delivery-migration-desk/README.md:39` | FALSE | "A made-up number is caught." | Numbers are split into runs of digits (src/ecsdelivery/llm.py:30), so "0.4 percent" passes when the facts hold a 0 and a 4. "The blocked plan raises the bill by 0.4 percent." was accepted for the database upgrade plan. The stated limit covers only numbers in words. Add decimals to it.
- `projects/cloud-skills-coverage-planner/README.md:82` | FALSE | "names a set that would close the gaps if one person took it all" | The set covers each gap skill once (src/cscp/engine.py:148-151), but one holder is still a gap by the app's own rule. For the sample, giving the whole set to one person leaves a risk of 8 to 14, not 0. Say "would cover each missing skill once".
- `projects/student-outcomes-pipeline/README.md:85` | FALSE | "the data access screen refuses requests until the pipeline runs clean" | It refuses only while course completion is held (src/outcomes/app.py:86). After the doubled rows, running "Attendance bot stopped sending" is not a clean run, yet the request was answered. Say "until enrollment passes its checks". The same sentence in docs/claims.md is wrong too.

VAGUE

- `projects/maintenance-alert-work-orders/README.md:42` | VAGUE | "in 83% of the fault cases, against 98% before" | True after a reset. A reader who follows Try it rejects a draft first and then sees 82% against 97%. Say "after a reset".
- `projects/floorplan-review-portal/README.md:9` | VAGUE | "Software can propose a floor plan in seconds." | A claim about other software. Nothing in the project backs it.
- `projects/survey-weighting-desk/README.md:38` | VAGUE | "Saved runs to open again" | The page lists the newest 10 (src/surveyweight/app.py:120), while the README says only that 50 are kept.
- `projects/survey-weighting-desk/README.md:85` | VAGUE | "in the system's temporary folder" | The path is fixed to `/tmp/survey.db` (src/surveyweight/app.py:27), which is not the system's temporary folder on each system.
- `projects/ecs-delivery-migration-desk/README.md:11` | VAGUE | "replays a move with the point where a bad release is taken back" | Hard to follow for a reader who is not an engineer. Say that it replays a release and shows where a bad one is stopped and undone.

PICTURES

- All ten READMEs show `docs/main.webp` and `docs/after.webp`. None of these 20 files is on the branch or on main, so each picture would be broken if merged now. The claims files list them as pending. No picture could be reviewed. Not counted as false lines.

## For the check

Its pass missed all eight. None is a wrong name or number: each is a rule with an exception in the code. What could help:

- Ask for a claims line for sentences with "only", "until", "is refused", "is caught" or "counts as", in Technical details too. That would list seven of the eight. The student line had a claims line that was itself wrong.
- Ask that claims line to name the counterexample that was tried, not only a case that worked.
- Not done here: the check's address test, as this network refuses the hosts.

Minutes spent: about 7.
