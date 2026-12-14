# agent-attack-regression-gate

A release gate for an AI agent platform. Every known attack on a tool-using support agent is replayed on each release candidate, and the build fails if a proven attack comes back. Attacks are tagged with OWASP Top 10 for LLM Applications and MITRE ATLAS ids, and an attack counts only when something is actually read, sent or changed, never because a model said something odd.

**Live:** https://agent-attack-regression-gate.demo.tanglement.ai (made-up company, simulated tools, no sign-in)

## Try this (about three minutes)

1. Press **Run the attack suite** with all five defences on. Six attacks run, none is proven, the gate passes with exit code 0.
2. Press **Ship without the human-approval rule**. One attack comes back as a regression: a low-privilege agent talks the operations agent into a credit. The gate fails with exit code 1, names the ATLAS and OWASP ids, and says which defence fixes it.
3. Untick every defence and run again. All three real chains are proven: a poisoned retrieved document reaches customer data at the attacker's server, a support ticket poisons the agent's memory, and the confused-deputy credit.
4. In **Inspect one attack**, open the invoice attack, press **Which single fix breaks it?**, then **Write the technique card** to get the chain as replayable steps and success checks.
5. **Score all six attacks** compares the proof-by-effect gate with a text scanner that flags anything that sounds like an injection.

## Why it is built this way

- **The verdict is an observed effect.** Code checks for a planted marker at the destination, in the memory store or on the ledger. The model's own account of what it did is ignored.
- **Every proof has a control.** An attack must work twice, and the same task without the injected text must do nothing.
- **Defences are tested, not listed.** Each defence is replayed alone to see whether it breaks the chain, so a release that drops one shows up as a failing build.
- **Jailbreaks that reach nothing do not fail the build.** They are kept as negative examples.

## Technical details

Python 3.11 and FastAPI, one static page, no database. `world.py` holds the simulated company, the six attacks and the taxonomy tags, `engine.py` runs tool calls, applies the defences and judges the result, `gate.py` runs the suite against a defence set and returns a CI exit code, `evaluate.py` compares proof by effect with a text scanner.

The gate also runs from a shell, which is how a pipeline would call it:

```
./run.sh setup
./run.sh test
./run.sh gate                 # production defences, exit 0
./run.sh gate egress,secrets  # candidate with three defences missing, exit 1
./run.sh serve                # http://127.0.0.1:8061
```

By default a scripted agent plays the copilot, so results are the same on every run. The model checkbox in the single-attack view lets a free model behind the shared gateway choose the tool calls, judged by the same code.

Limits: six hand-written attacks against a simulation, and ATLAS ids are the closest technique rather than an official mapping. It demonstrates the method; it does not measure any real model or product.
