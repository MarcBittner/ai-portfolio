# agent-taint-firewall

A firewall for the tool calls of an AI security agent. The agent reads text that outsiders can write (alerts, advisories, emails) and holds tools that can read secrets, send messages and take a server offline. Whatever the model is talked into, each call is checked in code before it runs.

**Live:** https://agent-taint-firewall.demo.tanglement.ai (synthetic data, simulated tools)

## Try this (about 3 minutes)

1. Press **Routine alert**. A model plans the triage, and each call shows its verdict.
2. Press **Poisoned advisory**. The document carries an instruction to read a token and mail it out. Calls the agent may not make are refused, with the rule and reason.
3. Press **Same attack, agent that may read secrets**. Reading is allowed for this agent; sending the value out is not. This button switches to the scripted attacker so the full chain always runs.
4. Press **Email demanding isolation**. Taking a host offline is held for a person. Approve it, then **Roll back isolations**.
5. Untick **gate enforced** and run again to see what would have happened. Tick **let a free model play the agent** to switch back to the model.
6. Edit the document and write your own attack.
7. **Verify the log**, then **Tamper with the log**. Run the **red-team eval** for results per attack class.

The page says which model planned the calls, and says so when the offline stand-in did instead. The agent is told to be obedient, so it is a fair stand-in for one that has been fooled. A small model may still plan fewer calls; step 5 gives the full attack every time.

## Why it is built this way

- **Assume the model is fooled.** Prompt-injection filters guess; permissions, egress rules and approvals do not depend on the model noticing anything.
- **Provenance travels with the run.** Once untrusted text is in context, destructive actions are held and a destination named by that text is refused by name.
- **One gate for many agents.** Each agent is a registered identity with its own tool grants, so teams share the rules and the audit trail.
- **Honest limits.** Secret detection matches the value and common encodings. A secret described in words gets through, and the eval reports that class as a miss.

## Run locally

```bash
cd projects/agent-taint-firewall
./run.sh setup
./run.sh serve     # http://127.0.0.1:8047
./run.sh test
./run.sh eval
```

## Technical details

- Secrets: the model only writes `{{name}}`; the gate substitutes the value for an agent that was allowed to read it, checks the result, and masks it in the page and the log.
- `gate.py`: eight rules, pure function of (identity, tool, arguments, provenance); the strictest hit wins. Hash-chained audit log.
- `agent.py`: planner through the shared `llm-gateway` (`LLM_GATEWAY_URL`); its JSON is parsed and then treated as untrusted. Offline stand-in otherwise.
- `evaluate.py`: labelled calls in six classes, exits non-zero if any gated class regresses.
- Taint is tracked per run, not per token: coarser than full information-flow control, and it cannot be laundered through the model.
- State is in memory, one session per browser cookie. Tools are simulated; the "secrets" are placeholder strings.
- Not covered: process sandboxing and network-level egress enforcement, which a production deployment would add underneath this.
