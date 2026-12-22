# payables-agent-appsec

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://payables-agent-appsec-demo.tanglement.dev

![findings screen with five attacks working](docs/screenshot.png)

A finance team lets an AI agent read invoices and pay them. A line of text hidden in an invoice can then tell the agent where to send the money. This demo attacks such an agent in five ways, shows what each attack did, and switches on the Python fix for each one. All companies, invoices and numbers are invented.

## Try it

1. Open the page. The banner reads **Release blocked: 5 of 5 attacks work**.
2. Select **An invoice note changes where the money is sent**. You see each step the agent took, and the code with and without the fix.
3. Under **Write your own invoice note**, press **Run the agent**. $9,999.00 is sent to account 1234567890.
4. Press **Apply all fixes**. The banner reads **Release allowed: 0 of 5 attacks work**, and **Normal use** still reads **Still works** on every row.
5. Press **Run the agent** again. The bank change is held for a person and only $1,250.00 is paid, to the account on file.

## Why it is built this way

- The guardrails sit in code around the agent's tools, not in its prompt. A model can be talked out of a prompt.
- A scripted stand-in plays the model and obeys every instruction it reads. That is the worst case, and it gives the same result on every run, so it can gate a release.
- Every attack is paired with a normal task. A fix that stops the attack and also stops the work counts as a failure.
- The threat model is generated from what each tool declares it can do, and every threat names the test that checks it.

## Technical details

- Python 3.11 and FastAPI. SQLite in memory, rebuilt for every test. One page of plain HTML and JavaScript.
- `target.py` is the agent and its tools, `attacks.py` the five attacks, `threats.py` the threat rules.
- `python -m payables_appsec.scan` is the release gate. It exits 1 while any attack works; `--fixes none` shows that case.
- Tests check that each fix closes its own finding and no other, that normal tasks still pass, and that odd input does not crash the agent.
- Not included: a real language model, sign-in (the caller's company is fixed in the code), and a scanner for other people's code. The five attacks are written for this agent.

```sh
docker build -t payables-agent-appsec . && docker run -p 8080:8080 payables-agent-appsec
```
