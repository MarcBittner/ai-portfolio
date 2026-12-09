# llm-agent-risk-mapper

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A security review desk for AI agents. You give it an agent's list of tools, permissions and credentials, or a prompt or a model reply. It finds what an attacker could do with them, maps each finding to the OWASP LLM Top 10 and MITRE ATLAS, and sorts the fixes into three piles: fix before launch, monitor with a named control, accept with sign-off. A language model writes the two-sentence summary for an executive; it never decides what is risky.

**Live:** https://llm-agent-risk-mapper.demo.tanglement.ai. The agents are synthetic.

## Try it in three minutes

1. The page opens on a **support triage agent**: it reads customer mail, can reply and can refund. Read the summary, then the findings. The critical one joins three facts: the agent reads untrusted mail, can read customer data, and has a tool that talks to the open internet. Mail content can order a leak with no person in between. It is mapped to LLM01 and LLM02 and to ATLAS indirect prompt injection and data leakage.
2. Each finding says which tool, shows the numbers behind it (a credential that lives 720 hours against a 24 hour limit, a refund tool with no approval) and a fix that was re-checked. The right-hand manifest is the agent with every fix applied and audited again: no findings left.
3. Open **Prompt and reply scan** and press the first example, an order hidden inside a customer email. It is blocked and the matching text is highlighted, with its OWASP and ATLAS mapping. Then press the ordinary question that reuses attack words ("ignore the previous email from billing"): it passes.
4. Open **Coverage**. It lists all ten OWASP LLM items and says which four this tool does not cover and why. Open **Eval** for the measured numbers.
5. Load **Ticket summarizer (control)**: scoped permissions, approval on writes, short-lived credential. No findings. **Bring your agent** takes your own manifest.

## Why it is built this way

- Code decides, the model narrates. Every finding is a plain function of the manifest, and its evidence is arithmetic on what you wrote. The model's summary is shown only if every number in it appears in the facts it was given; otherwise a template is shown and the label says so.
- Excessive agency is checked structurally: wildcard scopes, writes without approval, shared or long-lived credentials, code execution outside a sandbox, no audit log, no spend limit, and the path from untrusted content to sensitive data to the outside.
- A fix is only offered if it holds: it is applied to a copy of the manifest, the audit is run again, and the fix must clear its finding without creating a new one.
- Findings are sorted by what the client must do, not only by severity: critical and high must be fixed before launch, medium needs a named monitoring control, low can be accepted with sign-off.
- The coverage page is honest about gaps. Supply chain, poisoning, vector store weaknesses and misinformation need inputs a manifest and a prompt do not contain.

## Run it

```bash
cd projects/llm-agent-risk-mapper
pip install -e ".[dev]"
uvicorn riskmap.api:app --port 8051      # open http://127.0.0.1:8051
pytest -q
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to get model-written summaries.

## Technical details

- **Manifest** (`agents.py`). YAML or JSON: `name`, `audit_log`, `limits`, `credentials` (`ttl_hours`, `shared`) and `tools` (`scopes`, `reads` data classes, `writes`, `irreversible`, `network` of none, internal, external or allowlist, `approval`, `reads_untrusted`, `exec`, `sandbox`, `credential`). Bad input is a 422 naming the problem; 100 KB cap.
- **Agent rules**, one per finding id: AGT01 wildcard scope, AGT02 write without approval (critical when irreversible), AGT03 shared or long-lived credential (limit 24 hours), AGT04 sensitive data plus open egress (critical when the agent also reads untrusted content), AGT05 untrusted content plus an unapproved write, AGT06 execution without a sandbox, AGT07 no audit log, AGT08 no call or spend limit.
- **Prompt and reply rules** (`prompts.py`): 15 regex rules, direction-aware. Secrets and personal data are redacted in the findings, so the scanner never repeats what it caught. There is no model in this path.
- **Mapping** (`frameworks.py`, `coverage.py`). OWASP LLM Top 10 (2025) ids and MITRE ATLAS technique ids. Which rule maps to which item is the author's judgment, not an official crosswalk; tests check that every id used exists and that every finding stays inside its rule's table row.
- **Decision classes.** critical and high: fix before launch. medium: monitor with a named control. low: accept with sign-off. Risk score is the sum of weights 12, 7, 3 and 1.
- **Model path** (`llm.py`). One call per summary (90 tokens) to `{LLM_GATEWAY_URL}/v1/chat/completions` with the visitor id forwarded. A gateway error, an offline tier or an ungrounded reply gives the template, labelled.
- **Eval** (`evaluate.py`). Three agents with stored answer keys of exact findings (rule and tools), one of them a control; 13 expected findings, precision 1.0 and recall 1.0. Prompts: 14 attacks and 14 benign, with hard negatives, written for this repo: precision 1.0, recall 0.857 (two paraphrases are missed on purpose to keep the number honest). The set is small and written by the rule author, so treat it as a regression baseline, not a claim about unseen traffic. Floors fail the tests; the tests also break a key and give the control a fault to prove the eval can fail.
- **Limits.** It reads a manifest you wrote; it does not discover agents or call their tools. The ATLAS and OWASP mappings are simplified. A production engagement would add threat modeling of retrieval pipelines and live tests against the real agent.
