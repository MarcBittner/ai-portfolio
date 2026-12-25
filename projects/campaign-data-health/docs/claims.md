# Claims in the README

- "Code gives the verdict, and the model is not asked." | src/campaign_health/checks.py:123 | read verdict(): no model call; ran all seven cases with no gateway and got verdicts
- "Data tests run as SQL, and a move must pass both a statistical score and a 25% size limit." | src/campaign_health/checks.py:13 | read anomalies(): z above 4 and ratio more than 0.25 from 1
- "A note's digits are checked against the facts." | src/campaign_health/ai.py:62 | stand-in gateway draft "Spend was 999999 today." was replaced by the template
- "The check does not read units or meaning, so wrong sentences can get through and are labelled as checked." | src/campaign_health/ai.py:62 | "a million dollars" and "All feeds are fine and the report is correct." were shown with the checked label
- "A client note is not sent the held figures." | src/campaign_health/ai.py:39 | read the request sent to the stand-in gateway for the units case: no figures in the facts
- "The Ask box is different: it returns totals that include failed data, with a warning." | src/campaign_health/ai.py:141 | asked for spend on the units case: total returned with the failed-test warning
- "The model does not pick the client." | src/campaign_health/ai.py:106 | stand-in query with "client": "juniper" under northwind: the key was dropped
- "There is no sign-in, so a visitor can select any client, and without a model, "revenue of juniper" with another client selected returns the selected client's total." | src/campaign_health/web.py:52 | "revenue of juniper" under northwind returned northwind's total
- "With the tests passing, an unconfirmed move is marked "Not sure"." | src/campaign_health/checks.py:113 | case 6 gave "Not sure: an analyst should look before this is published"
- "No analyst queue exists: the page only says so." | src/campaign_health/web.py:59 | read web.py: only the verdict text and a graph state
- "Load, test and publish steps with their states" | src/campaign_health/web.py:59 | read _graph()
- "Press **Social spend more than doubles**." | src/campaign_health/data.py:25 | local page
- "A badly shaped model reply can cause a server error." | src/campaign_health/ai.py:54 | stand-in reply with null content gave HTTP 500 on note and ask
- "Data: three clients, four feeds and 56 days each, from a seeded generator, with at most one planted problem on the last day." | src/campaign_health/data.py:20 | read rows_for(); the healthy case plants none
- "Evaluation: seven cases, three clients and eight seeds." | src/campaign_health/evaluate.py:11 | ./run.sh eval: 24 runs per case
- "It passes when each case reaches 95% on verdict and blamed feed." | src/campaign_health/evaluate.py:12 | ./run.sh eval: PASS
- "Decisions are held in memory, at most the last 500, with that address." | src/campaign_health/web.py:129 | read decide()

## Not run

- There is no live demo: campaign-data-health.demo.tanglement.ai and the -demo.tanglement.dev form both answer 404. The README says so. Try it was done against a local server.
- The Run it commands were run in a copy of the project folder outside the repository, with the server on other ports.
- `docker build`: the README prints no Docker command.

## Pictures

Pending: docs/main.webp and docs/after.webp are added later by a script, which has no live address to use for this project.

## Unsure

Nothing.
