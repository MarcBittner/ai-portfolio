BACK 4

6 of the 10 projects have no false line. A browser was used: Chromium against the live addresses, one fresh session per project.

Read: `claude/readme-batch-w2-10-m2kiyf` at d0ad1b3763b924b0a9803830caa7e91a953a52ce. Compared with the commit before the batch (998ade5f), only `README.md` and `docs/claims.md` of the ten projects changed.

| project | false lines | vague lines | Try it | check |
|---|---|---|---|---|
| ad-supplier-feed-desk | 1 | 1 | walked: ok | ok, pictures pending |
| agent-governance-roadmap-desk | 0 | 1 | walked: ok | ok, pictures pending |
| agreement-renewal-desk | 0 | 0 | walked: ok | ok, pictures pending |
| azure-private-path-troubleshooter | 1 | 0 | walked: ok | ok, pictures pending |
| engineering-deployment-kit | 0 | 3 | walked: ok | ok, pictures pending |
| gitlab-datadog-golden-path | 0 | 0 | walked: ok | ok, pictures pending |
| hospital-feed-etl-pipeline | 1 | 0 | walked: ok | ok, pictures pending |
| model-lifecycle-agent-desk | 0 | 0 | walked: ok | ok, pictures pending |
| poc-scoping-desk | 1 | 0 | walked: ok | ok, pictures pending |
| release-audit-evidence | 0 | 1 | walked: ok | ok, pictures pending |

"ok, pictures pending" means: ok with `--no-net --pictures-pending`. The plain run fails each project on the same four points: `docs/main.webp` and `docs/after.webp` do not exist, and the two github.com CI addresses answer 403. The 403 comes from this session's network, not from the README. The other addresses, the live ones included, answer 200.

## Findings: FALSE

- `projects/ad-supplier-feed-desk/README.md:39` | FALSE | "Limit: other faults are held without a proposed fix, for example a missing column with an unknown name." | The example is true, the general statement is not. Run on Paid search: a file with a client name that does not exist is loaded, 18 rows; a file dated the day before is loaded, with 0 rows for today; a row cut off after the client stops the load with an AttributeError. The five checks look at none of the first two (src/feeddesk/warehouse.py:31), and the cut-off row fails at warehouse.py:123. Say only what was tried, such as "a missing column with an unknown name is held without a proposed fix". The same sentence is quoted in docs/claims.md.
- `projects/azure-private-path-troubleshooter/README.md:85` | FALSE | "`terraform/main.tf` holds the resources the fixes attach to." | True for the four narrow fixes only. The quick fixes of INC-4182 and INC-4217 change `azurerm_key_vault.mission` and `azurerm_synapse_workspace.mission` (src/privpath/changes.py:76 and :117). Neither is in terraform/main.tf, which holds a resource group, three networks, two security groups and one DNS zone. Write "the resources the narrow fixes attach to".
- `projects/hospital-feed-etl-pipeline/README.md:38` | FALSE | "If a write fails, the page is undone and read again." | Undone, yes. Read again only after the simulated crash: src/hl7etl/pipeline.py:59 catches `CrashAfterWrites` and nothing else. With a `sqlite3.OperationalError` on the third insert, the page was rolled back and the whole run stopped with that error. The limit that follows says the crash is simulated, but not that a real failed write ends the run.
- `projects/poc-scoping-desk/README.md:34` | FALSE | "Four designs with a verdict, the reasons and a score, and a slider per criterion" | A design that is ruled out shows "-" in place of a score (src/pocdesk/static/index.html:47). In the radar sample of Try it step 2 that is two of the four. Write that the designs still in the running get a score.

## Findings: VAGUE (not counted above)

- `projects/ad-supplier-feed-desk/README.md:86` | VAGUE | "Known gap: a file with a header and no rows makes the load fail with an error instead of being held." | True, but it reads as the only such gap. A cut-off row does the same (src/feeddesk/warehouse.py:123).
- `projects/agent-governance-roadmap-desk/README.md:83` | VAGUE | "weights run from 0 to 10" | That is the limit of the API (src/agrd/api.py:20). The sliders on the page run from 0 to 1 (src/agrd/static/index.html, `buildW`), so a reader looks for a 10 that is not there.
- `projects/engineering-deployment-kit/README.md:12` | VAGUE | "delivers the package" | The first three lines do not say what the package is. A reader who is not an engineer has to guess.
- `projects/engineering-deployment-kit/README.md:40` | VAGUE | "a line that is missing is not reported" | True, but for some lines it is worse: without the racks, design margin or document number line the run fails with a KeyError (src/deploy_kit/engine.py:18 and :19, src/deploy_kit/pipeline.py:51). Only a missing redundancy line gets a stand-in value.
- `projects/engineering-deployment-kit/README.md:80` | VAGUE | "racks times power per rack, plus the customer's margin" | Cooling adds a further 10% (src/deploy_kit/engine.py:21). Without it a reader gets 21 cooling units for the first customer, not the 23 in Try it step 1.
- `projects/release-audit-evidence/README.md`, Pydantic badge | VAGUE | "Pydantic" | The standard allows badges only for what the manifest names. pyproject.toml lists fastapi and uvicorn. Pydantic is imported in src/release_evidence/app.py:9 but not listed.

## Pictures, all ten

`docs/main.webp` and `docs/after.webp` are linked in each README and exist neither on the branch nor on main, so both pictures are broken in all ten. Each docs/claims.md says so ("pending"). Their captions could not be compared with a picture. Not counted as false lines.

## What was run

- Run it block: worked for all ten as written on Python 3.11 or newer, each page answered 200. The apps were started on port 8080, also the one whose block uses 8031.
- Tests: all pass. 9, 19, 10, 15, 11, 12, 12, 15, 9 and 6, in the order of the table.
- Try it: all steps of all ten, with the names as written. Each number in the steps was on the screen. The live pages are byte for byte the same HTML as on the branch.
- docs/claims.md: read against the code. Repeated by running: the plans at 3, 4 and 6 weeks, the ask that moves up, the eight Azure fixes, both command-line gates named in the Azure and model READMEs, the score 8 and 3, and the samples of the scoping desk. The other claims were checked by reading, not by running them again.
- Not run: Terraform and the GitLab pipelines. The READMEs do not say that they were.
- Shared live data: changed by the steps, then reset. On the agent governance desk the counts and the audit record were empty before, and were emptied again.

## What the check could have caught

- hospital, "read again": no. It needs the code path. A hint could list sentences with "if a write fails" or "if it fails" in bold claims and ask for a claims line that names the error raised.
- ad supplier, "other faults are held": partly. "Other" followed by a plural works like "all". Add "other <plural>" and "the rest" to the absolute words for limits as well, since limits are not checked for absolute words today.
- azure, "the resources the fixes attach to": yes. Compare each `azurerm_x.y` named in the code with the resources declared in the .tf files.
- poc, "a score": no. It needs the screen.
- release audit, Pydantic badge: yes. The check accepts an import line as proof, the standard asks for the manifest.

Minutes spent: 10.
