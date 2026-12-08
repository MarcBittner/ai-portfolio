# flow-abuse-detection-platform

A network abuse detection desk for a cloud provider. It reads **sampled flow records** (NetFlow-style: who talked to whom, on which port, how many packets) and finds five kinds of abuse: outbound scanning, botnet command and control, outbound spam, proxy farming, and DDoS against a tenant. Each finding comes with evidence, a score, and a response ladder from "notify the tenant" up to Flowspec filters, scrubbing diversion, null routing and suspension. Narrow, reversible filters can be pre-approved by policy; everything that can hurt a customer waits for a person. Tenants can appeal, and a restored tenant gets a ready-to-send delisting packet.

**Live:** https://flow-abuse-detection-platform.demo.tanglement.ai. The network is synthetic: 44 tenant hosts, 12 egress points, one hour of fictional traffic, sampled 1 in 100.

## Try this (about 3 minutes)

1. Press **1. Open the botnet C2 case**. A tenant VM contacts one address on a fixed rhythm and that address is on the threat feed. The page shows the measured period, the traffic chart, the flow records behind the finding (click a chip) and the case brief.
2. Press **2. Respond**. The policy auto-approves two narrow actions (notify the tenant, discard that VM's traffic to the feed-listed address) and leaves suspension waiting. Use **Try to run without approval**: it is refused and logged. Approve it and it runs in the simulator. The audit log is hash-chained.
3. Press **3. DDoS victim: try to null-route it**. A SYN flood hits a host that serves other tenants (shared DNS). The guard refuses the null route and says why; Flowspec and scrubbing diversion are still offered. Open the other DDoS case (an NTP-reflection flood) to see the Flowspec rule built for the exact source port and the edges it is installed on.
4. Press **4. Registry off: a legit mailer is flagged**. A verified newsletter sender looks like spam on volume and fan-out. With the tenant registry on, the page lists it under "held back by the registry"; with it off, it is a case.
5. Press **5. Appeal it**. The appeal rubric restores it and prepares a delisting packet. Open a real spam case and press **Tenant appeals**: denied, with a list of what would change the decision.
6. Press **6. Show the eval**: precision and recall per class, the lookalike hosts that must not be flagged, a threshold sweep (false positives against false negatives), and what sampling costs.
7. Change **Sampling** to 1 in 1000 or 1 in 4000 and watch the slow scanner and the quiet botnet disappear from the queue. That is the honest limit of flow telemetry.
8. Optional: tick the model box. A free hosted model words the case brief and appeal reply; the page names the model, says when a small fallback model answered, and falls back to the rules text if the model names the wrong host or invents a number.

## Why it is built this way

- **Flow data is sampled, so every number is an estimate.** Detectors scale by the sampling rate and the page shows how recall falls at 1 in 1000 and 1 in 4000.
- **Lookalikes are first-class.** A recursive DNS resolver, a web crawler, a bulk backup ingest, a verified mailer, a registered VPN, a monitoring agent with a fixed rhythm and an authorised scanner all resemble abuse. The eval tracks each one, with the registry on and off.
- **Code decides, the model words.** Scores, rules and Flowspec text come from tested code. A model only phrases the brief and the appeal reply, and its text is kept only if it names the right host and uses no number the code did not produce.
- **A policy, not a pile of alerts.** Thresholds, the response ladder, escalation level and the appeal rule are one table (`/api/policy`).
- **Blast radius is checked.** Null routing is refused for a host that serves other tenants.
- **Works offline.** No key is needed; the model switch is optional.

## Run locally

```bash
cd projects/flow-abuse-detection-platform
./run.sh setup
./run.sh serve     # http://127.0.0.1:8098
./run.sh test
./run.sh eval
```

## Technical details

- Python 3.11, FastAPI, pydantic; one static page (inline SVG, no build step, no database). State is in memory; the container is read-only apart from `/tmp`. `GET /health`, serves on `$PORT`.
- `generate.py`: a seeded estate of 44 tenant hosts: web servers, API clients, game servers, idle VMs and the lookalikes above, plus scanners (one fast, one slow), three botnet hosts (beacon periods 17 s, 25 s and 90 s, the 90 s one with a feed-listed controller), two spam senders, a proxy farm, an NTP-reflection victim and a SYN-flood victim on shared infrastructure. Records are sampled per packet (`Poisson(true packets / N)`), as an exporter does; addresses are documentation or benchmark ranges. Truth labels stay server-side.
- `detect.py`: one detector per class.
  - scan: SYN-only probes per minute (sampled packets x N), distinct-target ratio.
  - C2: repeat connections to one destination, with a Rayleigh phase-concentration test over candidate periods (needs n x R^2 of at least 14 to count as a rhythm), plus a threat-feed hit that stands on its own.
  - spam: estimated SMTP sessions per minute (about 10 packets each), distinct-MX ratio, complaint feed.
  - proxy: fan-in on a non-standard port, fan-out of connections the host initiates, inbound/outbound byte symmetry.
  - DDoS: per-minute estimated bits per second from amplification source ports (19, 53, 123, 161, 389, 1900, 11211) or SYN-only packets per second; time-to-detect is the end of the first minute over 500 Mbps or 100 kpps.
  - Registry enrichment (verified sender, registered VPN or scanner, known SaaS destination) multiplies the score by 0.2 to 0.3; the raw score stays visible.
- `policy.py`: flag threshold 0.4, ladder per class, pre-approval rules (rate limit at 0.8, SMTP block at 0.7, C2 discard on a feed hit), suspension at 0.9, escalation level, RTBH guard. Flowspec rules and the blackhole route (community 65535:666) are generated as text; nothing talks to a router.
- `actions.py`: propose, decide, execute; `NotApproved` and guard refusals are logged; audit entries are chained with SHA-256 and verified on read; state is per browser session.
- `cases.py`: queue, case detail, evidence resolution (`f:<n>` flow records, `i:` intel), model-worded brief and appeal reply with the validator, appeal rubric, delisting packet.
- `evaluate.py`: 4 estates x 44 hosts at 1 in 100. Gate: precision at least 0.9, recall at least 0.75, every class recall at least 0.5, zero lookalike hosts flagged with the registry on, every human-approved action refused without approval, the shared-infrastructure guard fires, every evidence id resolves. Result at the default threshold: precision 1.0, recall 0.975 (39 of 40 abusive hosts); without the registry, precision 0.71 (16 false positives, all lookalikes). The flag threshold was chosen from the sweep on the same generator, and the estates are authored alongside the detectors, so this is a regression guard, not a benchmark on real traffic. Sampling sweep: recall 0.975, 0.675 and 0.6 at 1 in 100, 1000 and 4000.
- `llm.py`: client for the shared gateway (`LLM_GATEWAY_URL`); the visitor id is forwarded, a `fallback` or `offline` tier is labelled, and a 429 falls back to the rules text.
- Limits: no real collector (NetFlow, IPFIX, sFlow or Kafka and ClickHouse in the loop), no BGP, RPKI or DNS data, no learned model; the statistical detectors are hand-set. Time-to-detect assumes one-minute aggregation.
