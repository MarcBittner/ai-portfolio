# Claims checked for the README

- "Press Reset sample data. Six accounts appear, soonest renewal first. Harbor Point Clinics is marked stale." | src/journeycta/api.py:80 | run on the live address
- "It is held because its health score is 8 days old." | src/journeycta/sources.py:58 | run on the live address: held, 8 days
- "The Gainsight CTA is sent and the Salesforce Task is not. Press Retry and the Task is sent." | src/journeycta/api.py:140 | run on the live address
- "Rules choose the action." | src/journeycta/agent.py:85 | read investigate(); the model is called after the type is set
- "A model only rewords the summary." | src/journeycta/llm.py:31 | pytest test_bad_model_text_falls_back_to_template
- "A reply that is an empty string, is over 600 characters once trimmed, holds an @ sign or has a run of digits not in the facts is replaced by the template." | src/journeycta/llm.py:12 | read problem(); pytest passes an address, a new number and an empty string
- "The limit: a wrong name passes, and so does a number written in words, moved to the wrong fact or joined from known numbers by punctuation." | src/journeycta/llm.py:17 | read problem(): it compares the set of digit runs
- "An old health score stops the run." | src/journeycta/agent.py:61 | pytest test_stale_data_holds_the_agent_until_resync
- "The limit: the age of the other sources is not checked." | src/journeycta/agent.py:61 | read investigate(): the age test is on the scorecard alone
- "Unmatched records are set aside." | src/journeycta/pipeline.py:77 | pytest test_unmatched_records_are_quarantined_and_resync_adds_nothing
- "A person approves before sending." | src/journeycta/api.py:131 | read the routes: approve() is the one that writes deliveries
- "A retry sends the targets that are still missing for that CTA." | src/journeycta/api.py:140 | pytest test_retry_after_partial_failure_sends_each_target_once
- "Reading: past a fresh scorecard, the agent reads the onboarding plan for accounts in onboarding, and training records when seat use is under half or renewal is within 90 days." | src/journeycta/agent.py:71 | read investigate(); pytest test_planner_reads_only_what_it_needs
- "State: shared by everyone on the page. Reset sample data or a restart clears it." | src/journeycta/api.py:14 | read: one state dictionary for the app

## Not run

- The Try it steps were run with a headless browser on the live address, where summaries were labelled as written by a model.
- pytest was run on a copy of the folder with Python 3.13: 13 passed.
- The model path was not run against a model locally: no gateway here.
- The Dockerfile was not built: no Docker daemon here.

## Pictures

pending

## Unsure

None.
