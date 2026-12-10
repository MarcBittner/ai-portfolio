# signing-key-lease-broker

How do you let production services sign things without handing them the key? This broker gives a service a lease that lasts a few minutes, signs on its behalf, writes every use to a log that shows tampering, and rehearses a compromised host in one click.

The setup is a small API platform with bare-metal transaction senders, a public RPC node, a webhook worker and a build runner. All of it is invented.

![signing-key-lease-broker](docs/screenshot.png)

**Live:** https://signing-key-lease-broker.demo.tanglement.ai

## Try this (about two minutes)

1. **A transaction sender asks to sign.** It asks for an hour, gets five minutes, and signs. The key never leaves the broker.
2. **The public RPC node asks for the same key.** Refused: that key is not reachable from the public network segment.
3. **Release key.** The build runner has to wait for a second person. Its own owner cannot approve it.
4. **Run the revoke drill.** One host is treated as compromised: it is quarantined, its leases are cut, the key is rotated and a clean host takes over. Five checks prove it, including that an unrelated service kept working. Then ask for the note for leadership.
5. **Edit the log.** One entry is changed to blame another service. Verification names the entry.

## Why it is built this way

- **Short leases instead of stored secrets.** A stolen lease is worth minutes, and revoking it does not require finding every copy of a key.
- **A drill is only useful if it checks itself.** Each step is followed by a real attempt that should fail or succeed.
- **Rotate everything the host could reach**, and say which earlier signatures still need review. Revoking does not undo what was already signed.
- **Code decides, the model words.** The leadership note is rejected if it drops the host name, adds a number or claims more than the drill tested.

What it does not do: use an HSM or KMS, run real blockchain signatures (it signs with HMAC), authenticate workloads, or persist anything.

## Technical details

Python 3.11, FastAPI, one static page, state in memory per browser tab.

| File | What it does |
|---|---|
| `policy.json` | Services, keys, network segments, lease caps and approvers. |
| `broker.py` | Decision function, leases, signing, hash-chained log, revoke drill. |
| `brief.py` | Leadership note and the checks on the model's draft. |
| `evaluate.py` | Hand-labelled decisions: every service against every key, lease caps, quarantine, drills. |

The log is a SHA-256 chain verified against a head hash held apart from the entries, so edits, rewrites and a cut-off tail all fail. In a real system that head would live in write-once storage.

```bash
./run.sh setup && ./run.sh serve     # http://127.0.0.1:8072
./run.sh test && ./run.sh lint && ./run.sh eval
```

Set `LLM_GATEWAY_URL` to let a model word the note; without it the page says the note was written by code.
