# Claims checked

- "It reads "Release blocked", because precision is 0.88 against a floor of 0.9." | src/huntflow/evaluate.py:6 | live page, evidence check unticked
- "Model tool calls are checked before they run." | src/huntflow/flow.py:139 | read check_call() and propose_calls(); tests/test_flow.py
- "A model brief gets a verdict." | src/huntflow/llm.py:58 | live page showed Refused for an allowlisted domain; brief_problem() run on a made-up host
- "A clause that denies a thing is set aside." | src/huntflow/flow.py:117 | ran analyse() on "No ransomware encrypts files here." and on "We ruled out ransomware that encrypts files."
- "Critical hosts wait for a person." | src/huntflow/flow.py:191 | live page, DC-01 waited for Approve
- "Settings are gated on labelled examples." | src/huntflow/evaluate.py:31 | live page, both settings
- "there are 12 examples" | src/huntflow/data.py:1 | len(data.LABELLED) gave 12
- "for the latest 200 runs" | src/huntflow/api.py:57 | read run()
- "up to 1,200 characters" | src/huntflow/llm.py:73 | read brief()

## Not run
- None of the Try it steps. The run block ran in a copy, with port 8715.

## Pictures
- pending

## Unsure
- None.
