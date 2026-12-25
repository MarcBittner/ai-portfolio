# Claims

## Sentences

- "Code decides, the model explains." | src/gcp_foundation/advise.py:118 | read advise.py, sim.py and planreview.py, none calls llm.py; findings appear with LLM_GATEWAY_URL unset
- "Model figures are checked." | src/gcp_foundation/explain.py:39 | "Drops 9999 connections." rejected; "Drops 1,420 of 9e9 links." accepted
- "A blocked change is refused." | src/gcp_foundation/api.py:112 | approve of the blocked delete gave 422, apply without approval 409; an approval of iam:narrow:2 was applied a second time over a changed list
- "Plans are judged by four rules." | src/gcp_foundation/planreview.py:28 | a source_ranges list over three lines passed; the text "hello" passed
- "It answers without a model." | src/gcp_foundation/llm.py:48 | gateway body "not json" gave status 500; null content gave the computed text
- "Four controls, pass or fail, with a JSON download" | src/gcp_foundation/sim.py:99 | pressed 5. Evidence and eval on the live page, four rows
- "Open the Terraform finding: Open this smaller change gives waves of 8, 4 and 1, and the last resource is approved as it is." | src/gcp_foundation/advise.py:118 | applied each wave on the live page: 8, 4, 1, 1

## Not run

- `export LLM_GATEWAY_URL` with a real gateway: none here. The live page showed both a rejected reply and a small-model reply.

## Pictures

pending

## Unsure

none
