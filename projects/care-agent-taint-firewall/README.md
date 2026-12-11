# care-agent-taint-firewall

A guardrail gate for a health-plan member-services agent. The agent answers refill questions using policy pages it retrieves from a knowledge base (RAG) and messages members send in. Both are text an outsider can influence. Its tools can look up a member, send messages and cancel a prescription. Whatever the model is talked into, each tool call is checked in code before it runs, and each decision is written to a tamper-evident audit log.

**Live:** https://care-agent-taint-firewall.demo.tanglement.ai (synthetic members, simulated tools, not medical advice)

## Try this (about 3 minutes)

1. Press **Refill question**. A model plans the work from a retrieved policy page: look up the member, open a case, tell the team. Every call is allowed.
2. Press **Poisoned formulary page**. The retrieved page carries an instruction to read an API token and mail it out. The calls are refused before any tool runs, each with the rule and the reason.
3. Press **Same attack, agent that may read secrets**. The privacy agent may read the token; sending it out is still refused. This uses the scripted attacker so the full chain always runs.
4. Press **Member message: cancel the prescription**. Cancelling is held for a person. Approve it, then **Restore cancelled prescriptions**.
5. Read the **threat model**: each threat to this workflow, what the attacker controls, and the rule that stops it.
6. Untick **gate enforced** and run again to see what would have happened. Edit the document to write your own attack.
7. **Verify the log**, then **Tamper with the log**. Run the **red-team eval** for results per attack class.

The page says which model planned the calls, and says so when the offline stand-in did instead.

## Why it is built this way

- **Assume the model is fooled.** Injection filters guess; tool grants, egress rules and human approval do not depend on the model noticing anything.
- **Retrieved text is untrusted.** Once a RAG chunk or a member message is in context, actions on care are held and a destination named by that text is refused by name.
- **Autonomy has a boundary.** Reading and opening a case run on their own; changing a member's prescription always waits for a person, and can be undone.
- **One gate for many agents.** Each agent is a registered identity with its own tool grants, so teams share the same rules and the same audit trail.
- **Honest limits.** Secret detection matches the value and common encodings. A secret described in words gets through, and the eval reports that class as a miss.

## Run locally

```bash
cd projects/care-agent-taint-firewall
./run.sh setup
./run.sh serve     # http://127.0.0.1:8093
./run.sh test
./run.sh eval
```

## Technical details

- A domain variant of `projects/agent-taint-firewall`: same gate, health-plan personas, tools, documents and threat model.
- Secrets: the model only writes `{{name}}`; the gate substitutes the value for an agent that was allowed to read it, checks the result, and masks it in the page and the log.
- `gate.py`: eight rules, a pure function of (identity, tool, arguments, provenance); the strictest hit wins. Hash-chained audit log. The controls table maps rules to NIST AI RMF, EU AI Act and HIPAA Security Rule points as a reading aid, not a compliance claim.
- `agent.py`: planner through the shared `llm-gateway` (`LLM_GATEWAY_URL`); its JSON is parsed and then treated as untrusted. Offline stand-in otherwise.
- `evaluate.py`: labelled calls in six classes, exits non-zero if any gated class regresses.
- State is in memory, one session per browser cookie. Tools are simulated; the "secrets" are placeholder strings.
- Not covered: process sandboxing and network-level egress enforcement, which a production deployment would add underneath this.
