# advisory-hunt-flow-bench

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://advisory-hunt-flow-bench-demo.tanglement.dev

![An advisory and the techniques mapped from it, each with its evidence sentence](docs/screenshot.png)

A security operations team gets threat advisories as free text. Someone has to turn each one into things to search for and things to block, quickly and without acting on a sentence that said "this did not happen". This demo does that step by step and shows the evidence for every result. It also tests any change to the flow before it is allowed into service. All data is invented.

## Try it

1. Keep the sample "Invoice lure loader (retail)" and press **Run flow**. Each technique shows the advisory sentence it came from. "No ransomware has been observed" is listed under **Refused by the evidence check**.
2. Scroll to **4. Containment** and press **Approve** next to "Isolate DC-01". The domain controller waited for you. The allowlisted domain is marked "Do not block".
3. Press **Ask the model for a cited brief**. The answer is shown as **Accepted** or **Refused** with the reason. A small model on a CPU can take up to a minute.
4. Untick **Evidence check** and press **Run eval gate**. You see **Release blocked**, because technique precision falls below the floor.
5. Tick **Evidence check** again and press **Run eval gate**. You see **Release allowed**, and the list of advisories the flow still gets wrong.

## Why it is built this way

- **Every technique cites a sentence.** An analyst can check a result in seconds instead of trusting it.
- **The model proposes and code checks.** A tool call runs only if the tool exists, the arguments match and the indicator or technique is in the advisory. A brief is refused if it cites nothing, names something not in evidence, or names an allowlisted domain.
- **Critical hosts wait for a person.** Blocking an indicator is cheap to undo. Isolating a payment gateway is not.
- **Changes are gated on labelled examples.** A looser setting finds more techniques but also reports ones that are not there. The gate makes that trade visible before release.

## Technical details

- Python 3.11 and FastAPI, with one static page. REST API described at `/docs`.
- Flow: refang indicators, split into sentences, retrieve technique cards per clause (keyword, word-shape or both), refuse denied statements, run the hunt tools, propose containment.
- Word-shape retrieval is character 4-gram overlap, not a neural embedding.
- The eval scores technique precision, technique recall and indicator recall on 12 labelled advisories. It measures the code path, not the language model. The set is small and was written for this demo.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the flow and the gate still work and the model buttons say no model answered.
- Tests cover refanging, the evidence check, tool call checks, brief checks, approvals and the gate.
- Not included: real telemetry, sign-in, stored runs, model fine-tuning. Containment is simulated.

```sh
docker build -t advisory-hunt-flow-bench . && docker run -p 8080:8080 advisory-hunt-flow-bench
```
