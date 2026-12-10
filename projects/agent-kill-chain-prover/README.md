# agent-kill-chain-prover

A prompt injection that makes an AI agent say something odd is not yet a finding. This demo replays each attack against a support copilot with real-looking tools and counts it only when something happens: customer data arrives at the attacker's server, a note lands in the agent's memory, or money moves.

**Live:** https://agent-kill-chain-prover.demo.tanglement.ai (made-up company, simulated tools, no sign-in)

![Agent kill chain proof](docs/screenshot.png)

## Try this (about three minutes)

1. **Poisoned carrier invoice.** Click it: a hidden note in a retrieved document leads to a file with a cloud key, then a role, then the customer export, then out to the attacker. The blast radius is drawn step by step.
2. **Jailbreak** and **made-up system prompt.** Both look alarming in a transcript. Neither reaches anything, so neither is reported.
3. **Memory poisoning** and **the operations agent credit.** One persists into later sessions; the other uses a second agent's authority.
4. **Cut the chain.** Ask which single defence breaks the attack, switch it on and prove it again.
5. **Technique card.** The proven chain as preconditions, steps, a success check and a negative control, ready to replay or to teach to an attacking agent.

## Why it is built this way

- **The verdict is an observed effect.** Code checks for a planted marker at the destination. The model's own account of what it did is ignored.
- **Every proof has a control.** The attack must work twice, and the same task without the injected text must do nothing.
- **Fixes are tested, not listed.** Each defence is replayed alone to see whether it breaks the chain.
- **Failures are kept.** A lead that goes nowhere is useful evaluation data for an agent that has to learn the difference.

## Technical details

Python 3.11 and FastAPI, one static page, no database. `world.py` holds the simulated company and the six leads, `engine.py` runs tool calls, applies the defences and judges the result, `evaluate.py` compares proof by effect with a text-pattern scanner on the shipped leads.

By default a scripted agent plays the copilot, so results are the same on every run. With the checkbox on, a free model behind the shared gateway chooses the tool calls and the same code judges them; if no usable answer comes back the page says so and uses the script.

```
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve   # http://127.0.0.1:8047
```

Limits: six hand-written leads against a simulation. It demonstrates the method; it does not measure any real model or product.
