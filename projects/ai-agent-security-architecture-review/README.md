# ai-agent-security-architecture-review

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://ai-agent-security-architecture-review-demo.tanglement.dev

![security review of a member-advocate AI assistant, decision Blocked](docs/screenshot.png)

A health plan wants an AI agent that answers members' questions, reads their claims and sends messages. A security architect has to say what could go wrong, what the design must do about it, and whether it can ship. This demo runs that review: choose the controls, run the attacks, read the decision. All members, claims and documents are invented.

## Try it

1. Open the page. The proposed design has only **LLM firewall on member messages** and **Identifier redaction on output**. The decision reads **Blocked**, with 2 of 7 requirements met.
2. Press **Apply all controls**. The decision changes to **Approve**, 7 of 7 met.
3. Untick **LLM firewall on member messages**. The decision reads **Approve with conditions**: another layer still stops the attack, but the requirement is not met.
4. Press **Apply all controls** again, then **Send to the assistant**. The prepared message is reworded so the firewall misses it. **What happened** shows the tool gateway refusing the other member's claims and the outside email.
5. Press **Export security requirements**. A Markdown document lists each policy statement, technical requirement, owner, test and result.

## Why it is built this way

- The model in the harness obeys every instruction it reads. That is the worst case under prompt injection, so a control passes only if it holds without the model's help.
- Every requirement is tested by running its attack through the agent code. A box ticked in a design document proves nothing.
- Authorization and send approval sit in the tool gateway, outside the model. A pattern firewall can be reworded around; a case check cannot.
- Code makes the release decision, so the same design always gets the same answer.

## Technical details

- Python 3.11 and FastAPI (`/docs` lists the API). One HTML page with plain JavaScript. The server keeps no state.
- `agent.py` is the assistant and its seven controls, `catalog.py` the policies, requirements and threats, `review.py` the attacks and the decision.
- Threats are labelled with OWASP Top 10 for LLM Applications (2025), MITRE ATLAS and NIST AI RMF references.
- Tests (pytest, run in CI): each attack succeeds with no controls, each control alone stops its own attack, the decision rules, and the API.
- Not included: a real language model, a real MCP server, sign-in. The scripted planner stands in for the model, and the pattern firewall is deliberately simple.

```sh
docker build -t ai-agent-security-architecture-review . && docker run -p 8080:8080 ai-agent-security-architecture-review
```
