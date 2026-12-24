# plant-firewall-conduit-check

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://plant-firewall-conduit-check-demo.tanglement.dev

![main screen](docs/screenshot.png)

A plant keeps its office network apart from the equipment that runs the process. One hurried firewall rule can join them, or a rule can be added that looks right and does nothing. This demo reads a proposed change in the firewall's own command language before anyone applies it. It says which traffic the change would let through, whether the job on the ticket can still be done, and whether anything the plant relies on would stop. The plant, addresses and ticket are invented.

## Try it

1. Press **Reset sample data**, then **Check change**. The result reads **BLOCKED**. It names one packet, `10.10.50.23 → 10.20.0.11 tcp/502`, accepted by policy 8, and lists the four skid devices it reaches, the safety PLC among them. The zone table shows **VIOLATION** from Enterprise IT to Fueling cell.
2. Press **Quick fix: move below the deny**. The result reads **NOT READY**. Policy 8 never matches a packet because policy 5 above it takes the traffic first, so the ticket need is **NOT met**.
3. Press **Fix through the jump host**. The result reads **PASS**. The ticket is met through the jump host and all four required flows still work.
4. Press **Apply to sample firewall**. **Running policies** now has policy 8 `INTEGRATOR-TO-JUMP`, and a rollback script appears (`delete 8`).
5. Under **Policy lookup**, press **Look up** with **Source IP** `10.10.50.23`, **Destination IP** `10.20.0.40`, **Protocol** `tcp`, **Port** `502`. It reads **DENY by policy 5 DENY-IT-TO-OT**.

You can also edit the text in **Proposed change** and press **Check change** again.

## Why it is built this way

- **It computes all traffic, not sample packets.** Each policy is a block of source addresses, destination addresses and services. Subtracting the blocks above it gives exactly what that policy decides under first match. A port nobody thought to test cannot slip through.
- **Anything it cannot model is refused.** A negated address, a user group or a routing command returns an error with the line number. Skipping such a line could turn a wrong verdict into a confident one.
- **Safe is not enough to pass.** A change must also meet its ticket, keep the required flows and add no rule that never matches. Otherwise the quickest way to clear a warning is a rule that does nothing.
- **Apply checks again on the server.** It refuses a change that does not pass, and one checked against a config that has changed since.

## Technical details

**Stack.** Python 3.11, FastAPI, one page of plain HTML and JavaScript. No database.

**Parts** in `src/conduitcheck/`: `fortios.py` reads and writes the FortiOS CLI subset, `analyze.py` does the traffic arithmetic and policy lookup, `review.py` gives the verdict, `sample.py` holds the invented plant, `app.py` is the web service.

**Tests** cover first match and shadowing, a direct IT to OT rule, a widened address group, too many services on a conduit, a broken required flow, refused settings, the rollback script restoring the config, and apply being refused when blocked or out of date.

**Not included.** It does not connect to a firewall. It reads address objects and groups, custom services and groups, and policies, on five fixed interfaces. It does not model routing, NAT, IPsec, SD-WAN, HA, VDOMs, IPv6, FQDN objects or security profiles. Zones, conduits, required flows and the ticket are fixed in code. The sample state is shared by all visitors and held in memory.

**Run it.**

```sh
docker build -t plant-firewall-conduit-check . && docker run -p 8080:8080 plant-firewall-conduit-check
```
