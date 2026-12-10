# artifact-promotion-gate

A build is about to be promoted to customers. This app answers: is it what the release pipeline signed, what is inside it, which of its vulnerabilities actually matter, and who accepted the rest, until when.

**Live:** https://artifact-promotion-gate.demo.tanglement.ai (synthetic releases and advisories, no sign-in)

![A release blocked by two findings, with the developer fix for each](docs/screenshot.png)

## Try this (about three minutes)

1. **telemetry-relay** is signed and built correctly but blocked by two findings.
2. On the critical one, press **Draft statement from the note**. A model reads the engineer's note and proposes "not affected", quoting the sentence it relied on (if no model answers in time, keyword rules do, and the page says so). Press **Publish as AppSec**.
3. The other has no fixed version. Press **Request exception**, then **Approve as the developer** (refused), then **Approve as AppSec**. The release promotes.
4. Press **Jump 31 days**. The exception has run out and the release is blocked again.
5. Open **ground-console** (laptop build, unprotected branch, a copyleft dependency, a package from outside the registry) and **sensor-fusion** (bytes changed after signing). No exception covers these.
6. Press **Show signed decision record**: the evidence an auditor or a deploy-time check would read.

## Why it is built this way

- **A finding comes with its fix.** Developers see what to upgrade or what to do next, not only a score.
- **Not every vulnerability should block.** An exploitability statement (VEX) records why one does not apply, in standard terms, with a named author.
- **Risk acceptance expires.** Exceptions need a compensating control, a time limit set by severity, and a second person.
- **The model drafts, a person decides.** Its answer is discarded if the sentence it quotes is not in the note, or if it says "not affected" about a note that says the code is reachable.
- **Each control names a secure development practice**, so the program view doubles as coverage reporting.

## Run it

```bash
pip install -e ".[dev]"
uvicorn promotion_gate.api:app --port 8080
pytest -q
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to use a model. Without it the draft comes from keyword rules and says so.

## Technical details

- Python 3.11, FastAPI, one static page, one container (256 MB), state in memory per browser tab.
- `sign.py`: in-toto statements in DSSE envelopes, ECDSA P-256. Provenance (SLSA predicate type), the CycloneDX bill of materials and the promotion decision are each bound to the artifact's sha256. The key is generated when the process starts.
- `gate.py`: six release controls (signature, builder, protected branch, signed bill of materials, dependency source, license), advisory matching by version, deadlines of 7, 30 and 90 days for critical, high and medium, exception limits of 14, 30 and 90 days. Critical and high findings block.
- `vexdraft.py`: asks for JSON with a status, one of the five standard justifications and a verbatim quote, then checks each.
- Practice ids (PS.1, PS.2, PS.3, PO.5, PW.4) refer to NIST SP 800-218.
- Limits: artifacts, packages and advisories are invented; the signing is not Sigstore (no transparency log, no keyless identity); roles are buttons, not sign-in. In production the bill of materials would come from the build tool, advisories from a feed, and the decision record would be checked at deploy time by an admission policy.
