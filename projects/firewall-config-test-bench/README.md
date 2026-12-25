# Firewall config test bench

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://firewall-config-test-bench-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

Teams that manage firewalls write one policy and then express it in several vendor languages.
This app sends the same test packets through four sample configs, shows where a config does
not do what the policy says, and names the rule that decided.

**Live demo: [firewall-config-test-bench-demo.tanglement.dev](https://firewall-config-test-bench-demo.tanglement.dev)**

The addresses, rules and lab devices are invented.

![Test results for four lab firewalls, one packet failing](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/firewall-config-test-bench/docs/main.webp)

## Try it

1. Under **Test cases**, press the red FAIL under **Cisco ASA** for **Quarantined laptop to portal**. **Trace a packet** shows Cisco ASA permitting it on line 11 while the other three configs deny it.
2. Under **Lab device**, press the button "Move line 14 above line 11". The summary reads "31 pass, 0 fail, 1 to check".
3. Press the CHECK under **Check Point** for **Staff straight to database**. The trace shows that line 12 would permit it, but only during a maintenance window.
4. Press **Reset lab configs**, then **Use sample capture**. A `tcpdump` line fills the **Source**, **Destination** and **Port** fields and is traced through the four configs.
5. Press **Write support note** for a plain-text summary of the selected device.

Edit a config in the box and press **Run tests**.

## What it does

| Part | What it does |
|---|---|
| Test cases | A grid of test packets against each config, marked PASS, FAIL or CHECK |
| Trace a packet | The action, deciding rule and any doubts for one packet, typed, or taken from the capture box, which wins while it holds text |
| Lab device | The config, the rules as read, rule-order warnings and the lines reported as not used |
| Support note | The packets to look at, rule-order warnings and the lines reported as not used, as text |

## Why it is built this way

- **Four syntaxes become one rule model.** Cisco ASA, Juniper SRX, Palo Alto and Check Point each have a reader, and the same matcher and rule-order check run on the result. The limit: each reader handles a subset of its vendor's syntax.
- **A recognised condition casts doubt instead of deciding.** On a line the reader understands, a Cisco time range written before `log` stays on the rule, and so does a Check Point time object. The limit: some settings are lost without doubt, such as words after `log` on a Cisco line, or a schedule or negate setting on Palo Alto.
- **Doubt shows as CHECK when it would change the action.** A doubtful rule that matches the packet, is read before the deciding rule and has the other action turns the test grid result into CHECK. The limit: an action can be misread. On Juniper, Palo Alto and Check Point an unknown one counts as deny, and a Cisco deny entry written with a `line` number can count as permit.
- **The rule-order check compares pairs of rules.** It reports some rules that never take effect behind one earlier rule, and some denies that an earlier permit overlaps. The limit: both checks skip doubtful rules and rules read as disabled, and some ways of disabling a rule are not recognised.

![A packet traced through four configs](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/firewall-config-test-bench/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> P[parsers.py: four readers]
  P --> M[One rule model]
  M --> E[engine.py: first match, rule order, note]
  L[lab.py: configs and test packets] --> A
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Page | One static HTML file with its own script, no build step |
| Data | Lab configs and test cases in code, no database |
| Tests | pytest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/firewall-config-test-bench
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn fwbench.api:app
```

Then open http://localhost:8000.

## Technical details

- **Privacy:** the configs in the page are sent to the server to be tested, and are not stored. There is no sign-in. Do not paste a real config into a public demo.
- **Matching:** the first matching rule without doubt decides. With none the result is "implicit deny". Zone pairs and Check Point positions are ignored, so rules are tried in the order the file first names them, and two Juniper policies with one name merge.
- **Other known gaps:** a Cisco group can be evaluated without a member that could not be read, a `port-object` line with "gt" is read as one port, and an unclosed quote drops a Check Point rule. This list is not complete.
- **Moving lines:** Cisco ASA and Check Point have a move button on shadowed and overlap warnings.
- **Capture:** the reader looks in a `tcpdump -nn` line for an IPv4 address pair followed by `Flags`, `UDP` or `ICMP`. A line without that, such as an ordinary DNS line, is rejected.
- **Limits:** a config may hold 20,000 characters and a capture line 500.
- **Tests:** pytest covers the lab results on the four configs, the fix for the failing rule, unsupported syntax, malformed input and the config size limit.
- **Not included:** zones and interfaces, NAT, routing, IPv6, application identification, and connections to real devices.
