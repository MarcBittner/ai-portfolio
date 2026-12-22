# firewall-config-test-bench

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://firewall-config-test-bench-demo.tanglement.dev

![test results for four firewalls, one failing](docs/screenshot.png)

Software that manages firewalls has to understand what each vendor's device will really do with traffic. This bench reads the rules of four lab firewalls (Cisco ASA, Juniper SRX, Palo Alto PAN-OS and Check Point), sends the same test packets through each, and shows where a device would not do what the policy says. It names the config line that decided, and it says so when it cannot be sure. All addresses, rules and devices are invented.

## Try it

1. In **Test cases**, press the red **FAIL** under **Cisco ASA** for *Quarantined laptop to portal*. **Trace a packet** shows that Cisco ASA permits it on line 11 while the other three devices deny it.
2. In **Lab device**, press **Move line 14 above line 11**. The summary changes to **31 pass, 0 fail, 1 to check**.
3. Press **CHECK** under **Check Point** for *Staff straight to database*. The trace shows a rule on line 12 that applies only during a maintenance window, so the bench will not call it a pass.
4. Press **Reset lab configs**, then **Use sample capture**. The `tcpdump` line is read into the **Source**, **Destination** and **Port** fields and traced through all four devices.
5. Press **Write support note** to get a plain-text summary of what the selected device got wrong and which lines were not used.

You can also edit any config in the box and press **Run tests**.

## Why it is built this way

- All four syntaxes become one rule model, so one set of test packets and one rule-order check works for every vendor, and adding a vendor means writing one reader.
- A condition the reader cannot evaluate (a time window, an application match, an unknown keyword or object) stays on the rule. It is never dropped, because dropping it would give a confident wrong answer.
- A rule in doubt cannot decide a packet. It turns a result into CHECK only when it would change the answer.
- The rule-order check reports rules that never match, and specific deny rules that an earlier permit partly undoes.

## Technical details

- Python 3.11 and FastAPI, with a single HTML page. No database: configs stay in your browser and nothing is stored.
- Readers: `src/fwbench/parsers.py`. Matching, rule order and packet capture reading: `src/fwbench/engine.py`. Lab configs and test cases: `src/fwbench/lab.py`.
- Tests (pytest, run in CI) cover the expected result of every case on every device, the fix for the failing rule, unsupported syntax, malformed input and input limits.
- Each reader handles a subset of its vendor's syntax: address and service objects, groups, and ordered permit and deny rules.
- Not included: zones and interfaces, NAT, routing, IPv6, application identification, and connections to real devices. All rules of a device are treated as one ordered list for one direction.

```sh
docker build -t fwbench . && docker run -p 8080:8080 fwbench
```
