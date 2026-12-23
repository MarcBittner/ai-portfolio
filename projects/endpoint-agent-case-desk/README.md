# endpoint-agent-case-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://endpoint-agent-case-desk-demo.tanglement.dev

![case queue beside a diagnosed case](docs/screenshot.png)

A support specialist at a remote monitoring software company gets cases from IT providers: a server shows offline, an upgrade breaks, a machine crawls. This desk reads the device's log lines, names the likely cause with the lines that show it, lists what to check and fix, and points out when several providers have hit the same fault. All partners, cases and logs are invented.

## Try it

1. Press **Reset sample data**. The queue shows nine cases, urgent first, and a banner says the same fault hit three partners.
2. Click case **C-1041**, then **Run diagnosis**. You see that security software quarantined the monitoring agent, the log line that shows it, two read-only commands and the fix steps.
3. Press **Draft partner reply**. An email appears that asks the partner to approve the fix. Nothing is sent.
4. Type what you did in **Result and how you checked it**, press **Resolve case**, then **Write knowledge article**. The article appears under the case and under *Knowledge base drafts*.
5. Click case **C-1042**, press **Run diagnosis**, then **Escalate to development**. A defect report lists all three partners and their log lines.

## Why it is built this way

- Causes come from fixed rules that quote their evidence. A case that matches nothing says so and lists what to collect, instead of guessing.
- Commands shown are read-only. Every change waits for the partner's approval.
- A case cannot close without a named cause and a written check, so knowledge articles only record fixes that were confirmed.
- A language model writes the partner email and code checks it: the device is named, approval is asked for, no fix is claimed, no commands. A draft that fails, or a model that is down, gives the standard template, and the screen says which one you are reading.

## Technical details

- Python 3.11 and FastAPI (`/docs`), one HTML page with plain JavaScript. State is in memory, shared by visitors and cleared on restart.
- Six fault rules and one fallback for a stopped service, matched line by line with regular expressions. The log format is a simplified one made for this demo.
- A fault seen at three or more partners is shown as a trend.
- Tests (pytest, run in CI): every sample case's diagnosis and evidence lines, trend and defect report, the escalation and closing rules, the email checks and the API.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the template is used.
- Not included: sign-in, a real agent or security console connection, sending email. The listed commands are not run by this app.

```sh
docker build -t endpoint-agent-case-desk . && docker run -p 8080:8080 endpoint-agent-case-desk
```
