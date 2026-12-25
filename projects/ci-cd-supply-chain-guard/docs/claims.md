# Claims

Paths are relative to this project. "probe" is a short script run on a copy of the project; "live" is the live address driven with Chromium.

## Claims

- "The findings come from fixed checks, not a model." | src/supplychain/checks.py:262 | read agent.py and checks.py, no model call; live Run scan gave 12 findings
- "Twelve checks choose each finding and its severity." | src/supplychain/checks.py:262 | probe listed 12 findings with severities; CHECKS has 12 entries
- "A shasum -c line clears a download in that workflow, even if it checks another file." | src/supplychain/checks.py:68 | probe changed the checked file name in tools-bootstrap.yml; still cleared
- "Quoted evidence is looked up a second time." | src/supplychain/agent.py:94 | live trace showed a verify line for each finding
- "Each finding is labelled verified or unverified." | src/supplychain/agent.py:76 | probe made the lookup return nothing; 12 findings listed, all unverified
- "Limit: the lookup reads the same loaded data, so it confirms the quote, not the conclusion." | src/supplychain/estate.py:31 | read: resolve goes through the cached readers
- "The scan's tool calls pass one gate." | src/supplychain/guard.py:34 | live Guard buttons; tests cover wrong_scope and unknown_tool
- "It refuses write tools, scopes outside its list and calls over the budget." | src/supplychain/guard.py:37 | live: read_only, out_of_scope, budget stop at 5, run ended killed at 4 of 40 calls
- "Limit: it covers tool calls, not the code that reads sample files to quote them." | src/supplychain/estate.py:81 | read: json_evidence and resolve do not call the guard
- "Model text is checked before it is shown." | src/supplychain/assistant.py:66 | tests with a stubbed model; probe of the citation and digit check
- "On Ask, an answer with no bracketed id is dropped." | src/supplychain/assistant.py:66 | probe: no id rejected, a valid id accepted
- "A digit run absent from the facts sent also drops it." | src/supplychain/assistant.py:67 | probe: a new year was rejected
- "Explanations are filtered for listed words such as \"critical\" or \"approve\"." | src/supplychain/narrate.py:19 | pytest test_model_text_that_states_a_level_is_discarded
- "Limit: other spellings pass these checks, and truth is not tested." | src/supplychain/assistant.py:66 | second reader: "[img-01]" and "_critical_" were shown
- "Opening the Eval tab sends it the CI-01 finding text." | src/supplychain/evaluate.py:128 | read: evaluate.run calls narrate.explain on the first finding
- "Approval rules are code." | src/supplychain/changes.py:72 | live Fleet change refusals and approvals
- "An approval under the proposer's or an agent's name is refused." | src/supplychain/changes.py:80 | live: self_approval, agent_cannot_approve
- "Policy denies the secure boot downgrade." | src/supplychain/changes.py:20 | live: CHG-103 refused with policy_forbidden
- "Limit: with no sign-in, a visitor can act as any approver or tick what-if." | src/supplychain/api.py:166 | live: approved CHG-101 under both roles with the box ticked and no sign-in
- "\"Do you encrypt customer data at rest?\" returns control statuses that do not answer it." | src/supplychain/assistant.py:44 | probe: retrieved CC6.6 and C1.1, not abstained
- "It reads \"3 passing, 6 failing, 2 not assessed\"." | src/supplychain/evidence_pack.py:28 | live Evidence pack gave these counts
- "A trace shows checks and tool calls, ending with 12 findings." | src/supplychain/agent.py:84 | live Run scan
- "The scan reports those and none of the three look-alikes; a keyword search finds 5." | src/supplychain/evaluate.py:11 | python -m supplychain.evaluate: precision 1.0, recall 1.0, naive true_found 5
- "After a full scan, two controls show as not assessed." | src/supplychain/evidence_pack.py:28 | live Evidence pack after a full scan

## Not run

- `cd projects/ci-cd-supply-chain-guard`: run on a copy of the folder in a scratch directory, so no build files were left here.
- Docker image: not built.

## Pictures

Pending. main.webp: Findings tab with CI-01 open after a scan. after.webp: Fleet change, CHG-101 after a refused approval.

## Unsure

None.
